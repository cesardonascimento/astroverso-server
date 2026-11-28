from __future__ import annotations

import json
from pathlib import Path

from kit import container, docs, ui, validate

from . import drives, nextcloud

SMB = "\\OCA\\Files_External\\Lib\\Storage\\SMB"
PROBE = Path(__file__).with_name("smb.php")
DOCS = Path(__file__).with_name("docs")
ERRORS = {
    "13": "o computador recusou o usuário ou a senha",
    "2": "o computador não tem esse compartilhamento",
    "110": "o computador não respondeu (desligado, outro IP ou firewall do Windows)",
    "111": "o computador recusou a conexão (compartilhamento de arquivos desligado?)",
    "113": "não há caminho até o computador (IP errado?)",
}


def listed() -> list[dict]:
    return [item for item in drives.mounts() if item.get("storage") == SMB]


def parts(item: dict) -> tuple[str, str]:
    machine, _, name = str(item["mount_point"]).removeprefix(f"/{drives.FOLDER}/").partition("/")
    return machine, name


def probe(host: str, user: str, password: str, share: str = "") -> tuple[str, list[str]]:
    env = {"ASTROVERSO_HOST": host, "ASTROVERSO_SHARE": share, "ASTROVERSO_USER": user, "ASTROVERSO_SECRET": password}
    code, output = container.exec_output(nextcloud.NAME, ["php"], user="www-data", env=env, input=PROBE.read_text(), timeout=60)
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if code == 0 and "ok" in lines:
        return "", lines[lines.index("ok") + 1:]
    errno = lines[-1].rsplit(" ", 1)[-1] if lines else ""
    return ERRORS.get(errno, f"falhou ({output.strip()[-200:] or code})"), []


def _machine(value: str) -> str:
    name = validate.name(value)
    if name == drives.machine():
        raise ValueError(f"/{drives.FOLDER}/{name} é desta máquina (Discos no Nextcloud): use o nome do outro computador")
    return name


def _required(value: str) -> str:
    if not value.strip():
        raise ValueError("não pode ficar vazio")
    return value.strip()


def add() -> None:
    ui.note(
        f"Uma pasta compartilhada de outro computador da casa (ex.: os HDs de jogos de um PC com Windows) aparece no Nextcloud "
        f"de {nextcloud.admin()} em /{drives.FOLDER}/<computador>/<nome>, só para leitura. Os arquivos continuam no "
        "computador: com ele desligado, a pasta fica indisponível, e o Astroverso não faz backup dela."
    )
    ui.link("compartilhar a pasta no Windows", docs.link(DOCS / "windows.md"))
    machine = ui.ask("nome do computador (a pasta no Nextcloud)", validate=_machine)
    host = ui.ask("endereço do computador na rede (IP)", validate=validate.ipv4)
    user = ui.ask(f"usuário do Windows em {machine}", validate=_required)
    for attempt in range(3):
        password = ui.secret(f"senha de {user} em {machine}", confirm=False)
        problem, shares = probe(host, user, password)
        if not problem:
            break
        ui.warn(problem)
        if problem != ERRORS["13"]:
            ui.fail("confira o computador e tente de novo")
    else:
        ui.fail("o computador não aceitou o usuário e a senha")
    if not shares:
        ui.fail(f"{machine} não compartilha nenhuma pasta: compartilhe o HD no Windows (veja o guia acima) e tente de novo")
    present = {name for other, name in map(parts, listed()) if other == machine}
    options = [share for share in shares if share not in present]
    if not options:
        ui.info(f"todas as pastas compartilhadas de {machine} já estão no Nextcloud")
        return
    chosen = ui.checklist(f"Quais pastas compartilhadas de {machine}?", options, cancel=True, all_option=len(options) > 1) or []
    mounts = []
    for share in [options[index] for index in chosen]:
        problem, _ = probe(host, user, password, share)
        if problem:
            ui.warn(f"{share}: {problem} (confira a permissão de leitura de {user} nessa pasta): ficou de fora")
            continue
        mounts.append({
            "mount_point": f"/{drives.FOLDER}/{machine}/{share}", "storage": SMB, "authentication_type": "password::password",
            "configuration": {"host": host, "share": share, "root": "", "domain": "", "user": user, "password": password},
            "options": {"readonly": True, "enable_sharing": True, "filesystem_check_changes": 1, "previews": True},
            "applicable_users": [nextcloud.admin()], "applicable_groups": [],
        })
    if not mounts:
        return
    nextcloud.occ("app:enable", "files_external")
    code, output = nextcloud.occ_output("files_external:import", "-", input=json.dumps(mounts))
    done = {name for other, name in map(parts, listed()) if other == machine}
    for mount in mounts:
        share = mount["configuration"]["share"]
        if share not in done:
            ui.error(f"o Nextcloud não cadastrou {share}: {output.strip()[-200:]}")
            continue
        ui.ok(f"{share} de {machine} no Nextcloud de {nextcloud.admin()}, em {mount['mount_point']} (só leitura)")
        drives.scan(f"{machine}/{share}")


def drop() -> None:
    items = listed()
    if not items:
        ui.info("nenhuma pasta de outro computador no Nextcloud")
        return
    chosen = ui.checklist("Quais pastas tirar do Nextcloud?", [f"{machine}/{name}" for machine, name in map(parts, items)], cancel=True) or []
    for index in chosen:
        nextcloud.occ("files_external:delete", "--yes", str(items[index]["mount_id"]))
        ui.ok(f"/{drives.FOLDER}/{'/'.join(parts(items[index]))} saiu do Nextcloud (nada foi apagado no computador)")


def manage() -> None:
    if not nextcloud.installed():
        ui.fail("o Nextcloud precisa estar no ar")
    while True:
        items = listed()
        if items:
            ui.table([[f"/{drives.FOLDER}/{machine}/{name}", f"//{item['configuration'].get('host', '')}/{item['configuration'].get('share', '')}"]
                      for item, (machine, name) in zip(items, map(parts, items))], ["Pasta no Nextcloud", "Compartilhamento"])
        choice = ui.menu("Pastas de outros computadores", ["Adicionar", "Remover", "Voltar"])
        if choice == 0:
            add()
        elif choice == 1:
            drop()
        else:
            return
