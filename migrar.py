from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from kit import config, container, run, ui, units

ROOT = Path(__file__).resolve().parent
NEW_ROOT = ROOT.with_name("astroverso-server")
APPS = sorted(item.name for item in (ROOT / "apps").iterdir() if (item / "app.py").is_file())
OLD = re.compile(rf"\bastroverso-({'|'.join(APPS)})(?=[-.:/\s\"']|$)")
FILE = re.compile(rf"^astroverso-({'|'.join(APPS)})(-[a-z0-9-]+)?\.(service|timer|path|container)$")
OLD_NETWORK = "astroverso"
OLD_BLANK = Path("/etc/systemd/system/astroverso-console-blank.service")
NEW_BLANK = Path("/etc/systemd/system") / f"{config.name('system', 'console-blank')}.service"
NEXTCLOUD_CONFIG = config.home() / "nextcloud" / "html" / "config" / "config.php"
N8N_DATABASE = config.home() / "n8n" / "data" / "database.sqlite"

REWRITE = """
import os, re, sys
path, pattern = sys.argv[1], sys.argv[2]
if os.path.exists(path):
    with open(path, "r+") as file:
        text = file.read()
        new = re.sub(pattern, r"astroverso-server-\\1", text)
        if new != text:
            file.seek(0)
            file.write(new)
            file.truncate()
            print("alterado")
"""

DATABASE = """
import os, sqlite3, sys
path = sys.argv[1]
if os.path.exists(path):
    owner = os.stat(path)
    connection = sqlite3.connect(path)
    total = 0
    for table in ("workflow_entity", "workflow_history"):
        total += connection.execute(
            f"UPDATE {table} SET nodes = replace(nodes, 'astroverso-n8n-', 'astroverso-server-n8n-') "
            "WHERE nodes LIKE '%astroverso-n8n-%'"
        ).rowcount
    connection.commit()
    connection.close()
    for suffix in ("-wal", "-shm"):
        if os.path.exists(path + suffix):
            os.chown(path + suffix, owner.st_uid, owner.st_gid)
    print(total)
"""


def renamed(name: str) -> str:
    return OLD.sub(r"astroverso-server-\1", name)


def rewrite(text: str) -> str:
    text = OLD.sub(r"astroverso-server-\1", text).replace(f"{ROOT}/", f"{NEW_ROOT}/")
    return text.replace(f"Network={OLD_NETWORK}.network", f"Network={container.NETWORK}.network")


def user(*args: str) -> None:
    run.succeeds(["systemctl", "--user", *args])


def found() -> tuple[list[Path], list[Path]]:
    unit_files = sorted(item for item in units.folder().iterdir() if FILE.match(item.name)) if units.folder().is_dir() else []
    quadlet_files = sorted(item for item in container.quadlets().iterdir() if FILE.match(item.name)) if container.quadlets().is_dir() else []
    return unit_files, quadlet_files


def is_enabled(name: str) -> bool:
    return run.output(["systemctl", "--user", "is-enabled", name])[1].strip() == "enabled"


def check() -> None:
    if os.geteuid() == 0:
        ui.fail("rode como o seu usuário, não como root")
    if ROOT.name != "astroverso":
        ui.fail(f"a pasta já não se chama astroverso: {ROOT}")
    if NEW_ROOT.exists():
        ui.fail(f"{NEW_ROOT} já existe")
    run.sudo_prepare("renomear o serviço da tela do console")


def stop(unit_files: list[Path], quadlet_files: list[Path]) -> list[str]:
    ui.step("parando as unidades antigas")
    enabled = [item.name for item in unit_files if is_enabled(item.name)]
    for item in unit_files:
        if item.suffix in (".timer", ".path"):
            user("stop", item.name)
    for item in unit_files:
        if item.suffix == ".service":
            user("stop", item.name)
    for item in quadlet_files:
        user("stop", container.unit(item.stem))
    user("stop", f"{OLD_NETWORK}-network.service")
    ui.ok(f"{len(unit_files) + len(quadlet_files)} unidades paradas")
    return enabled


def move_units(unit_files: list[Path], enabled: list[str]) -> list[str]:
    ui.step("renomeando as unidades do usuário")
    for name in enabled:
        user("disable", name)
    for item in unit_files:
        target = item.with_name(renamed(item.name))
        target.write_text(rewrite(item.read_text()))
        item.unlink()
        user("reset-failed", item.name)
        ui.ok(f"{item.name} → {target.name}")
    return [renamed(name) for name in enabled]


def move_quadlets(quadlet_files: list[Path]) -> list[tuple[str, bool]]:
    ui.step("renomeando os containers")
    started: list[tuple[str, bool]] = []
    for item in quadlet_files:
        text = rewrite(item.read_text())
        target = item.with_name(renamed(item.name))
        target.write_text(text)
        item.unlink()
        user("reset-failed", container.unit(item.stem))
        started.append((target.stem, "\nHealthCmd=" in text))
        ui.ok(f"{item.stem} → {target.stem}")
    network = container.quadlets() / f"{OLD_NETWORK}.network"
    if network.exists():
        (container.quadlets() / f"{container.NETWORK}.network").write_text(f"[Network]\nNetworkName={container.NETWORK}\n")
        network.unlink()
        user("reset-failed", f"{OLD_NETWORK}-network.service")
        if run.succeeds(["podman", "network", "exists", OLD_NETWORK]):
            run.succeeds(["podman", "network", "rm", OLD_NETWORK])
        ui.ok(f"rede {OLD_NETWORK} → {container.NETWORK}")
    return started


def move_images() -> None:
    ui.step("renomeando as imagens locais")
    for image in run.capture(["podman", "images", "--format", "{{.Repository}}:{{.Tag}}"]).splitlines():
        if not image.startswith("localhost/") or not OLD.match(image.removeprefix("localhost/")):
            continue
        target = "localhost/" + renamed(image.removeprefix("localhost/"))
        run.cmd(["podman", "tag", image, target], quiet=True)
        run.cmd(["podman", "untag", image], quiet=True)
        ui.ok(f"{image} → {target}")


def move_data() -> None:
    ui.step("trocando os nomes guardados nos dados dos apps")
    pattern = OLD.pattern
    if "alterado" in run.capture(["podman", "unshare", "python3", "-I", "-c", REWRITE, str(NEXTCLOUD_CONFIG), pattern]):
        ui.ok("Nextcloud: endereço do banco e do Valkey no config.php")
    total = run.capture(["podman", "unshare", "python3", "-I", "-c", DATABASE, str(N8N_DATABASE)])
    if total and total != "0":
        ui.ok(f"n8n: {total} rotinas e versões chamam os módulos pelo nome novo")


def move_blank() -> None:
    if not OLD_BLANK.exists():
        return
    ui.step("renomeando o serviço da tela do console")
    enabled = run.succeeds(["systemctl", "is-enabled", "-q", OLD_BLANK.name])
    run.cmd(["systemctl", "disable", OLD_BLANK.name], sudo=True, quiet=True)
    run.cmd(["mv", str(OLD_BLANK), str(NEW_BLANK)], sudo=True, quiet=True)
    run.cmd(["restorecon", str(NEW_BLANK)], sudo=True, quiet=True)
    run.cmd(["systemctl", "daemon-reload"], sudo=True, quiet=True)
    if enabled:
        run.cmd(["systemctl", "enable", NEW_BLANK.name], sudo=True, quiet=True)
    ui.ok(f"{OLD_BLANK.name} → {NEW_BLANK.name}")


def move_folder() -> None:
    ui.step(f"renomeando a pasta {ROOT} → {NEW_ROOT}")
    ROOT.rename(NEW_ROOT)
    link = Path.home() / ".local" / "bin" / "astroverso"
    if link.is_symlink():
        link.unlink()
        link.symlink_to(NEW_ROOT / "astroverso")
        ui.ok(f"comando astroverso aponta para {NEW_ROOT}")


def start(started: list[tuple[str, bool]], enabled: list[str]) -> None:
    ui.step("subindo tudo de novo")
    run.cmd(["systemctl", "--user", "daemon-reload"], quiet=True)
    for name, _ in started:
        user("start", container.unit(name))
    for name, health in started:
        container.wait(name, health, timeout=900)
        ui.ok(f"container {name} no ar")
    for name in enabled:
        run.cmd(["systemctl", "--user", "enable", "--now", name], quiet=True)
        ui.ok(f"unidade {name} ligada")


def move_contracts() -> None:
    ui.step("atualizando os endereços publicados (Caddy e caixa de e-mail)")
    for folder in ("routes", "mailboxes"):
        for item in sorted((config.home() / folder).glob("*.json")) if (config.home() / folder).is_dir() else []:
            text = item.read_text()
            new = OLD.sub(r"astroverso-server-\1", text)
            if new != text:
                item.write_text(new)
                ui.ok(f"{folder}/{item.name}")
    command = str(NEW_ROOT / "astroverso")
    names = {path.stem for path in container.quadlets().glob("*.container")}
    for app, action, needs in (("network", "reload", config.name("network", "caddy")),
                               ("nextcloud", "mailboxes", config.name("nextcloud")),
                               ("n8n", "connections", config.name("n8n"))):
        if needs in names:
            code, text = run.output([command, app, "action", action], timeout=600)
            (ui.ok if code == 0 else ui.warn)(f"{app}: {action} {'feito' if code == 0 else 'falhou: ' + text.strip()[-300:]}")


def main() -> None:
    ui.set_app("astroverso")
    ui.section("Migração para astroverso-server")
    check()
    unit_files, quadlet_files = found()
    ui.info(f"apps: {', '.join(APPS)}")
    ui.info(f"{len(unit_files)} unidades do usuário e {len(quadlet_files)} containers para renomear")
    if not ui.confirm("parar tudo, renomear e subir de novo?", default=True):
        sys.exit(1)
    enabled = stop(unit_files, quadlet_files)
    enabled = move_units(unit_files, enabled)
    started = move_quadlets(quadlet_files)
    move_images()
    move_data()
    move_blank()
    move_folder()
    start(started, enabled)
    move_contracts()
    ui.ok(f"migração concluída: agora o repositório fica em {NEW_ROOT}")


if __name__ == "__main__":
    main()
