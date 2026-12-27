"""Détection de la distribution et helpers spécifiques (Mint, etc.)."""
from __future__ import annotations

import subprocess
from pathlib import Path


def _read_os_release() -> dict[str, str]:
    """Parse /etc/os-release et retourne un dict."""
    result = {}
    p = Path("/etc/os-release")
    if not p.exists():
        return result
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        result[k] = v.strip().strip('"')
    return result


def info() -> dict[str, str]:
    return _read_os_release()


def is_mint() -> bool:
    """Vrai si on est sur Linux Mint (basé sur ID ou ID_LIKE)."""
    d = _read_os_release()
    ids = (d.get("ID", "") + " " + d.get("ID_LIKE", "")).lower()
    return "linuxmint" in ids or "mint" in ids


def is_ubuntu() -> bool:
    d = _read_os_release()
    return d.get("ID", "").lower() == "ubuntu"


# --- Réglages mintupdate (flatpak) --------------------------------------------
_MINT_SCHEMA = "com.linuxmint.updates"
_MINT_KEY_SHOW = "show-flatpak-updates"
_MINT_KEY_AUTO = "auto-update-flatpaks"
_MINT_KEY_AUTO_SPICES = "auto-update-cinnamon-spices"


def _gsettings_get(key: str) -> bool | None:
    try:
        out = subprocess.run(
            ["gsettings", "get", _MINT_SCHEMA, key],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return out.lower() == "true"
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def _gsettings_set(key: str, value: bool) -> bool:
    try:
        subprocess.run(
            ["gsettings", "set", _MINT_SCHEMA, key,
             "true" if value else "false"],
            capture_output=True, text=True, check=True,
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


_MINT_LAUNCHER = Path("/usr/bin/mintupdate-launcher")
_MINT_SESSION_UPDATES = Path("/usr/lib/linuxmint/mintUpdate/session_automatic_upgrades.py")


def _runs_unused_purge(script: Path) -> bool:
    try:
        text = script.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    code = "\n".join(line for line in text.splitlines()
                     if not line.lstrip().startswith("#"))
    return "flatpak" in code and "--unused" in code


def mint_purge_schedule() -> str:
    """Quand mintupdate lance lui-même `flatpak uninstall --unused -y` :
    "login" à chaque ouverture de session, sans réglage pour l'éviter ;
    "daily" chaque jour, si ses mises à jour automatiques sont activées
    (mintupdate 7.1.6 et suivants) ; "" s'il ne le fait pas."""
    if _runs_unused_purge(_MINT_LAUNCHER):
        return "login"
    if _runs_unused_purge(_MINT_SESSION_UPDATES):
        return "daily"
    return ""


def mint_purge_active() -> str:
    """Comme `mint_purge_schedule`, mais "" si les réglages actuels empêchent
    cette purge."""
    schedule = mint_purge_schedule()
    if schedule == "daily" and not (_gsettings_get(_MINT_KEY_AUTO)
                                    or _gsettings_get(_MINT_KEY_AUTO_SPICES)):
        return ""
    return schedule


def mint_flatpak_updates_enabled() -> bool | None:
    """Vrai si mintupdate affiche les MAJ flatpak.
    None si non-Mint ou clé indisponible."""
    if not is_mint():
        return None
    return _gsettings_get(_MINT_KEY_SHOW)


def set_mint_flatpak_updates(enabled: bool) -> bool:
    """Active/désactive à la fois l'affichage et l'auto-update flatpak
    dans mintupdate. Retourne True si les deux écritures ont réussi."""
    if not is_mint():
        return False
    ok_show = _gsettings_set(_MINT_KEY_SHOW, enabled)
    ok_auto = _gsettings_set(_MINT_KEY_AUTO, enabled)
    return ok_show and ok_auto
