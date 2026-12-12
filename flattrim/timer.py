"""Génération et activation du timer systemd user pour la MAJ auto de flatpak."""
from __future__ import annotations

import subprocess
from pathlib import Path

from flattrim import config


SERVICE_NAME = "flattrim-update.service"
TIMER_NAME = "flattrim-update.timer"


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


def _service_content() -> str:
    return """[Unit]
Description=FlatTrim flatpak auto-update
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/bin/flatpak update -y --noninteractive
"""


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


def install(cfg: config.Config) -> None:
    """Écrit les fichiers .service/.timer et active le timer via systemctl --user."""
    user_dir = _systemd_user_dir()
    user_dir.mkdir(parents=True, exist_ok=True)
    (user_dir / SERVICE_NAME).write_text(_service_content(), encoding="utf-8")
    (user_dir / TIMER_NAME).write_text(_timer_content(cfg), encoding="utf-8")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True, capture_output=True, text=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", TIMER_NAME], check=True, capture_output=True, text=True)


def remove() -> None:
    """Désactive le timer et supprime les fichiers."""
    user_dir = _systemd_user_dir()
    subprocess.run(["systemctl", "--user", "disable", "--now", TIMER_NAME], capture_output=True, text=True)
    for f in (TIMER_NAME, SERVICE_NAME):
        p = user_dir / f
        if p.exists():
            p.unlink()
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True, capture_output=True, text=True)


def is_active() -> bool:
    """Vrai si le timer est actif."""
    proc = subprocess.run(["systemctl", "--user", "is-active", TIMER_NAME], capture_output=True, text=True)
    return proc.stdout.strip() == "active"
