"""Redémarrage du gestionnaire de mises à jour de Linux Mint (mintupdate).

mintupdate ne lit le réglage des mises à jour Flatpak qu'à son démarrage.
"""
from __future__ import annotations

import os
import signal
import subprocess
import time
from pathlib import Path

from gi.repository import Gio, GLib

# Ne pas passer par mintupdate-launcher : il lance d'abord
# `flatpak uninstall --unused -y`.
_PROGRAM = Path("/usr/lib/linuxmint/mintUpdate/mintUpdate.py")
_PROC = Path("/proc")
_TIMEOUT_MS = 2000


class Busy(Exception):
    """mintupdate travaille : l'arrêter couperait une mise à jour."""


class NotRunning(Exception):
    """mintupdate n'est pas lancé : il lira le réglage au prochain démarrage."""


def _pids(title: str) -> list[int]:
    """Processus de l'utilisateur dont le titre (setproctitle) commence par
    le mot `title`."""
    pids = []
    for entry in _PROC.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            if entry.stat().st_uid != os.getuid():
                continue
            words = (entry / "cmdline").read_bytes().replace(b"\0", b" ").split()
        except OSError:
            continue  # processus terminé entre-temps
        if words and words[0] == title.encode():
            pids.append(int(entry.name))
    return pids


def _call(bus, name: str, path: str, iface: str, method: str, args=None):
    """Appel D-Bus qui ne démarre jamais le service demandé."""
    return bus.call_sync(name, path, iface, method, args, None,
                         Gio.DBusCallFlags.NO_AUTO_START, _TIMEOUT_MS, None).unpack()


def _holds_inhibitor() -> bool:
    """mintupdate bloque la mise en veille pendant qu'il cherche ou installe."""
    session = "org.gnome.SessionManager"
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        paths, = _call(bus, session, "/org/gnome/SessionManager", session, "GetInhibitors")
    except GLib.Error:
        return False  # autre bureau : restent les deux autres signaux
    for path in paths:
        try:
            app_id, = _call(bus, session, path, session + ".Inhibitor", "GetAppId")
        except GLib.Error:
            continue  # inhibiteur retiré entre-temps
        if app_id == "mintupdate":
            return True
    return False


def _apt_is_working() -> bool:
    """aptkit, le service système qui installe les paquets pour mintupdate."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        running, = _call(bus, "org.freedesktop.DBus", "/org/freedesktop/DBus",
                         "org.freedesktop.DBus", "NameHasOwner",
                         GLib.Variant("(s)", ("org.aptkit",)))
    except GLib.Error:
        return False
    if not running:
        return False
    try:
        current, queued = _call(bus, "org.aptkit", "/org/aptkit", "org.aptkit",
                                "GetActiveTransactions")
    except GLib.Error:
        return True  # actif mais muet : dans le doute, ne rien couper
    return bool(current or queued)


def is_busy() -> bool:
    return _holds_inhibitor() or _apt_is_working() or bool(_pids("flatpak-update-worker"))


def _wait_until(condition, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.1)
    return True


def restart() -> None:
    """Redémarre mintupdate dans la zone de notification. Bloquant (quelques
    secondes). Lève NotRunning, Busy ou RuntimeError."""
    old = _pids("mintUpdate")
    if not old:
        raise NotRunning()
    if is_busy():
        raise Busy()
    if not _PROGRAM.exists():
        raise RuntimeError(f"{_PROGRAM} introuvable")
    for pid in old:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    # Attendre la fin : les versions récentes n'acceptent qu'une instance.
    if not _wait_until(lambda: not set(old) & set(_pids("mintUpdate")), 5):
        raise RuntimeError("mintupdate ne s'arrête pas")
    subprocess.Popen([str(_PROGRAM)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    if not _wait_until(lambda: _pids("mintUpdate"), 15):
        raise RuntimeError("mintupdate ne redémarre pas")
