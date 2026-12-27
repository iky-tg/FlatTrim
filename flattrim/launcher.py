"""Gestion des lanceurs (.desktop) pour FlatTrim."""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Chemin vers l'icône (à côté du module)
ICON_PATH = Path(__file__).parent / "data" / "flattrim.png"

# Lanceur du menu fourni par le paquet .deb
_PACKAGE_ROOT = Path("/usr/share/flattrim")
_PACKAGE_MENU = Path("/usr/share/applications/flattrim.desktop")


def is_packaged() -> bool:
    """Vrai si ce FlatTrim est celui du paquet, déjà présent dans le menu."""
    return Path(__file__).parent.parent == _PACKAGE_ROOT and _PACKAGE_MENU.exists()


def _desktop_content() -> str:
    """Retourne le contenu du fichier .desktop, avec les chemins absolus adaptés."""
    # On utilise sys.executable pour Python, et le chemin absolu de run.py pour l'exécutable.
    project_root = Path(__file__).parent.parent
    run_py = project_root / "run.py"
    # Si on est installé ailleurs, on peut se baser sur sys.argv[0]
    # Mais en dev, run.py est dans le dossier parent.
    command = "/usr/bin/flattrim" if is_packaged() else f"{sys.executable} {run_py}"
    icon = ICON_PATH if ICON_PATH.exists() else "utilities-terminal"
    
    return f"""[Desktop Entry]
Type=Application
Name=FlatTrim
Comment=Understand and protect your Flatpaks
Comment[fr]=Comprendre et protéger ses Flatpak
Exec={command}
Icon={icon}
Terminal=false
Categories=System;PackageManager;
StartupWMClass=io.github.iky_tg.FlatTrim
"""
def _desktop_path_menu() -> Path:
    return Path.home() / ".local" / "share" / "applications" / "flattrim.desktop"

def _desktop_path_bureau() -> Path:
    # Détection des dossiers de bureau (fr ou en)
    home = Path.home()
    for d in ("Bureau", "Desktop"):
        p = home / d
        if p.exists():
            return p / "flattrim.desktop"
    # fallback
    return home / "Desktop" / "flattrim.desktop"

def install_menu() -> Path:
    """Installe le lanceur dans le menu des applications. Retourne le chemin créé."""
    p = _desktop_path_menu()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_desktop_content(), encoding="utf-8")
    p.chmod(0o755)
    return p

def remove_menu() -> None:
    """Désinstalle le lanceur du menu."""
    p = _desktop_path_menu()
    if p.exists():
        p.unlink()

def install_desktop() -> Path:
    """Installe le lanceur sur le bureau. Retourne le chemin créé."""
    p = _desktop_path_bureau()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_desktop_content(), encoding="utf-8")
    # Rendre exécutable (requis pour GNOME/Nemo pour lancer en double-clic)
    p.chmod(0o755)
    return p

def remove_desktop() -> None:
    """Désinstalle le lanceur du bureau."""
    p = _desktop_path_bureau()
    if p.exists():
        p.unlink()

def is_menu_installed() -> bool:
    return is_packaged() or _desktop_path_menu().exists()

def is_desktop_installed() -> bool:
    return _desktop_path_bureau().exists()
