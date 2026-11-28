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


def probe(host: str, share: str, user: str, password: str, domain: str = "") -> str:
    env = {"ASTROVERSO_HOST": host, "ASTROVERSO_SHARE": share, "ASTROVERSO_USER": user, "ASTROVERSO_SECRET": password,
           "ASTROVERSO_DOMAIN": domain}
    code, output = container.exec_output(nextcloud.NAME, ["php"], user="www-data", env=env, input=PROBE.read_text(), timeout=60)
    if code == 0 and output.strip().endswith("ok"):
        return ""
    errno = output.strip().rsplit(" ", 1)[-1] if output.strip() else ""
    return ERRORS.get(errno, f"falhou ({output.strip()[-200:] or code})")


def _machine(value: str) -> str:
    name = validate.name(value)
    if name in {disk.name for disk in drives.candidates()} | {name for name, _ in nextcloud.drives()}:
        raise ValueError(f"já existe um disco {name} em /{drives.FOLDER}: use outro nome")
    return name


def _required(value: str) -> str:
    if not value.strip():
        raise ValueError("não pode ficar vazio")
    return value.strip()


def _folder(value: str) -> str:
    value = value.strip()
    if not value or "/" in value or value in (".", ".."):
        raise ValueError("um nome de pasta, sem /")
    return value


def add() -> None:
    ui.note(
        f"Uma pasta compartilhada de outro computador da casa (ex.: os HDs de jogos de um PC com Windows) aparece no Nextcloud "
        f"de {nextcloud.admin()} em /{drives.FOLDER}/<computador>/<nome>, só para leitura. Os arquivos continuam no "
        "computador: com ele desligado, a pasta fica indisponível, e o Astroverso não faz backup dela."
    )
    ui.link("compartilhar a pasta no Windows", docs.link(DOCS / "windows.md"))
    machine = ui.ask("nome do computador (a pasta no Nextcloud)", validate=_machine)
    host = ui.ask("endereço do computador na rede (IP)", validate=validate.ipv4)
    share = ui.ask("nome do compartilhamento", validate=_folder)
    name = ui.ask("nome da pasta no Nextcloud", default=share, validate=_folder)
    if any(parts(item) == (machine, name) for item in listed()):
        ui.fail(f"já existe /{drives.FOLDER}/{machine}/{name}")
    user = ui.ask("usuário do compartilhamento", validate=_required)
    for attempt in range(3):
        password = ui.secret(f"senha de {user} em {machine}", confirm=False)
        problem = probe(host, share, user, password)
        if not problem:
            break
        ui.warn(f"{problem}")
        if problem.startswith(("o computador não", "o computador recusou a conexão", "não há caminho")):
            ui.fail("confira o computador e tente de novo")
    else:
        ui.fail("o computador não aceitou o usuário e a senha")
    mount = {
        "mount_point": f"/{drives.FOLDER}/{machine}/{name}", "storage": SMB, "authentication_type": "password::password",
        "configuration": {"host": host, "share": share, "root": "", "domain": "", "user": user, "password": password},
        "options": {"readonly": True, "enable_sharing": True, "filesystem_check_changes": 1, "previews": True},
        "applicable_users": [nextcloud.admin()], "applicable_groups": [],
    }
    nextcloud.occ("app:enable", "files_external")
    code, output = nextcloud.occ_output("files_external:import", "-", input=json.dumps([mount]))
    if code != 0 or not any(parts(item) == (machine, name) for item in listed()):
        ui.fail(f"o Nextcloud não cadastrou a pasta: {output.strip()[-200:]}")
    ui.ok(f"{share} de {machine} no Nextcloud de {nextcloud.admin()}, em /{drives.FOLDER}/{machine}/{name} (só leitura)")
    drives.scan(f"{machine}/{name}")


def drop() -> None:
    items = listed()
    if not items:
        ui.info("nenhuma pasta de outro computador no Nextcloud")
        return
    chosen = ui.checklist("Quais pastas tirar do Nextcloud?", [f"{machine}/{name}" for machine, name in map(parts, items)], cancel=True) or []
    for index in chosen:
        nextcloud.occ("files_external:delete", "--yes", str(items[index]["mount_id"]))
        ui.ok(f"/{drives.FOLDER}/{'/'.join(parts(items[index]))} saiu do Nextcloud (nada foi apagado no computador)")


def ready() -> bool:
    code, output = container.exec_output(nextcloud.NAME, ["php", "-m"])
    return code == 0 and "smbclient" in output.split()


def manage() -> None:
    if not nextcloud.installed():
        ui.fail("o Nextcloud precisa estar no ar")
    if not ready():
        ui.info("o Nextcloud ainda não lê pastas de outros computadores: montando a imagem com o smbclient e reiniciando (1 a 2 min)")
        nextcloud.start()
        nextcloud.wait_ready()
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
