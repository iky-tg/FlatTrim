"""Timers systemd user : mise à jour automatique et vérification quotidienne."""
from __future__ import annotations

import subprocess
from datetime import datetime
from pathlib import Path

from flattrim import config, launcher


SERVICE_NAME = "flattrim-update.service"
TIMER_NAME = "flattrim-update.timer"
NOTIFY_SERVICE_NAME = "flattrim-notify.service"
NOTIFY_TIMER_NAME = "flattrim-notify.timer"

# Chemin D-Bus de TIMER_NAME : systemd y remplace « - » et « . » par leur code
_TIMER_PATH = "/org/freedesktop/systemd1/unit/flattrim_2dupdate_2etimer"
_NEVER = 2**64 - 1  # date que donne systemd quand il n'y en a pas

# Attend une route par défaut (IPv4, ou IPv6 hors « lo »), puis le temps que le
# DNS suive. Le systemd de l'utilisateur n'a pas de network-online.target, et
# sans réseau flatpak rend 0 : l'échéance serait perdue.
_WAIT_NETWORK = (
    "until grep -qsE '^([^[:space:]]+[[:space:]]+0{8}[[:space:]]|0{32} 00 .*[^o]$)'"
    " /proc/net/route /proc/net/ipv6_route; do sleep 10; done; sleep 5")


def _systemd_user_dir() -> Path:
    """Retourne ~/.config/systemd/user."""
    return Path.home() / ".config" / "systemd" / "user"


def _schedule_to_oncalendar(schedule: str, hour: int) -> str:
    """Traduit une fréquence en syntaxe OnCalendar systemd."""
    if schedule == "daily":
        return f"*-*-* {hour:02d}:00:00"
    if schedule == "monthly":
        return f"*-*-01 {hour:02d}:00:00"
    return f"Mon *-*-* {hour:02d}:00:00"


def _service_content(cfg: config.Config) -> str:
    """Appelle flatpak directement, ou par FlatTrim si le résultat est à notifier."""
    condition, command, extra = "", "/usr/bin/flatpak update -y --noninteractive", ""
    if cfg.notifications.update_result:
        argv = launcher.command()
        condition = f"ConditionPathExists={argv[-1].replace('%', '%%')}\n"
        command = " ".join(_quote(a) for a in [*argv, "--update"])
        # La fenêtre ouverte par un clic doit survivre au service
        extra = "KillMode=process\n"
    return f"""[Unit]
Description=FlatTrim flatpak auto-update
{condition}
[Service]
Type=oneshot
ExecStartPre=/bin/sh -c {_quote(_WAIT_NETWORK)}
ExecStart={command}
{extra}"""


def _timer_content(cfg: config.Config) -> str:
    oncalendar = _schedule_to_oncalendar(cfg.auto_update.schedule, cfg.auto_update.hour)
    return f"""[Unit]
Description=FlatTrim flatpak update timer

[Timer]
OnCalendar={oncalendar}
Persistent=true
Unit={SERVICE_NAME}

[Install]
WantedBy=timers.target
"""


def _quote(arg: str) -> str:
    """Protège un argument de ExecStart (espaces, % et $ sont spéciaux)."""
    for char, escaped in (("\\", "\\\\"), ('"', '\\"'), ("%", "%%"), ("$", "$$")):
        arg = arg.replace(char, escaped)
    return f'"{arg}"'


def _notify_service_content() -> str:
    # Attente : laisser la session finir de s'ouvrir.
    # KillMode : la fenêtre ouverte par un clic doit survivre au service.
    command = launcher.command()
    return f"""[Unit]
Description=FlatTrim daily check
ConditionPathExists={command[-1].replace("%", "%%")}

[Service]
Type=oneshot
ExecStartPre=/usr/bin/sleep 120
ExecStart={" ".join(_quote(a) for a in [*command, "--check"])}
KillMode=process
"""


def _notify_timer_content() -> str:
    return f"""[Unit]
Description=FlatTrim daily check timer

[Timer]
OnCalendar=daily
Persistent=true
Unit={NOTIFY_SERVICE_NAME}

[Install]
WantedBy=timers.target
"""


def _systemctl(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["systemctl", "--user", *args],
                          check=check, capture_output=True, text=True)


def _install(service: str, service_text: str, timer: str, timer_text: str) -> None:
    user_dir = _systemd_user_dir()
    user_dir.mkdir(parents=True, exist_ok=True)
    (user_dir / service).write_text(service_text, encoding="utf-8")
    (user_dir / timer).write_text(timer_text, encoding="utf-8")
    _systemctl("daemon-reload")
    _systemctl("enable", "--now", timer)


def _remove(service: str, timer: str) -> None:
    _systemctl("disable", "--now", timer, check=False)
    for name in (timer, service):
        (_systemd_user_dir() / name).unlink(missing_ok=True)
    _systemctl("daemon-reload")


def install(cfg: config.Config) -> None:
    """Écrit les fichiers de la mise à jour automatique et active son timer."""
    _install(SERVICE_NAME, _service_content(cfg), TIMER_NAME, _timer_content(cfg))


def refresh(cfg: config.Config) -> None:
    """Met à niveau le service écrit par une version précédente de FlatTrim."""
    path = _systemd_user_dir() / SERVICE_NAME
    text = _service_content(cfg)
    if (cfg.auto_update.enabled and path.exists()
            and path.read_text(encoding="utf-8") != text):
        path.write_text(text, encoding="utf-8")
        _systemctl("daemon-reload")


def remove() -> None:
    """Désactive la mise à jour automatique et supprime ses fichiers."""
    _remove(SERVICE_NAME, TIMER_NAME)


def install_notify() -> None:
    """Active la vérification quotidienne (notifications, historique)."""
    _install(NOTIFY_SERVICE_NAME, _notify_service_content(),
             NOTIFY_TIMER_NAME, _notify_timer_content())


def remove_notify() -> None:
    """Désactive la vérification quotidienne."""
    _remove(NOTIFY_SERVICE_NAME, NOTIFY_TIMER_NAME)


def is_active() -> bool:
    """Vrai si le timer de mise à jour est actif."""
    return _systemctl("is-active", TIMER_NAME, check=False).stdout.strip() == "active"


def is_waiting_for_network() -> bool:
    """Vrai si une mise à jour est lancée mais attend encore le réseau."""
    return _systemctl("show", SERVICE_NAME, "--property=SubState", "--value",
                      check=False).stdout.strip() == "start-pre"


def next_run() -> datetime | None:
    """Date de la prochaine mise à jour programmée, à l'heure locale.

    None si systemd n'en a pas : timer actif, c'est que la mise à jour tourne."""
    out = subprocess.run(
        ["busctl", "--user", "get-property", "org.freedesktop.systemd1", _TIMER_PATH,
         "org.freedesktop.systemd1.Timer", "NextElapseUSecRealtime"],
        check=True, capture_output=True, text=True).stdout
    usec = int(out.split()[1])  # « t 1799031600000000 »
    return None if usec in (0, _NEVER) else datetime.fromtimestamp(usec / 1_000_000)
