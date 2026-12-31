"""Données laissées dans ~/.var/app par des applications désinstallées.

`flatpak uninstall` garde les réglages et les fichiers de l'application, sauf
avec `--delete-data`. Ce module les repère ; rien n'est jamais effacé
directement, seulement mis à la corbeille."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from gi.repository import Gio, GLib

from flattrim import flatpak, history

# Un identifiant Flatpak a au moins trois parties. Le reste n'est pas à nous.
_APP_ID_RE = re.compile(r"[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+){2,}")


class StillInstalled(Exception):
    """L'application a été réinstallée depuis l'affichage de la liste."""


@dataclass
class Leftover:
    id: str
    path: Path
    size: int
    modified: datetime | None  # fichier le plus récent
    removed: datetime | None = None  # désinstallation, si l'historique la connaît


def data_dir() -> Path:
    return Path.home() / ".var" / "app"


def _installed_ids() -> set[str]:
    """Tout ce qui est installé, runtimes compris : `flatpak run` peut aussi
    en lancer un, qui a alors son propre dossier de données."""
    return {r.id for r in flatpak.list_all()}


def _measure(folder: Path) -> tuple[int, datetime | None]:
    """Place occupée sur le disque et date du fichier le plus récent.
    Les liens symboliques ne sont pas suivis ; l'illisible est ignoré."""
    size, newest = 0, 0.0
    seen: set[tuple[int, int]] = set()  # un fichier à plusieurs noms compte une fois
    for root, dirs, files in os.walk(folder):
        for name in ("", *files, *(d for d in dirs if os.path.islink(os.path.join(root, d)))):
            try:
                st = os.lstat(os.path.join(root, name) if name else root)
            except OSError:
                continue
            if (st.st_dev, st.st_ino) in seen:
                continue
            seen.add((st.st_dev, st.st_ino))
            size += st.st_blocks * 512
            if name:
                newest = max(newest, st.st_mtime)
    return size, datetime.fromtimestamp(newest) if newest else None


def find() -> list[Leftover]:
    """Dossiers sans application installée, du plus gros au plus petit.

    Lève une exception si flatpak ne répond pas : sans la liste des
    applications installées, toutes les données sembleraient oubliées."""
    installed = _installed_ids()
    try:
        entries = list(os.scandir(data_dir()))
    except FileNotFoundError:
        return []
    found = []
    for entry in entries:
        # Un lien symbolique vient d'une application renommée (flatpak le
        # laisse vers le nouveau nom) ou d'un choix de l'utilisateur.
        if (entry.name in installed or not _APP_ID_RE.fullmatch(entry.name)
                or not entry.is_dir(follow_symlinks=False)):
            continue
        found.append(Leftover(entry.name, Path(entry.path), *_measure(Path(entry.path))))
    if found:
        _add_removal_dates(found)
    return sorted(found, key=lambda item: (-item.size, item.id))


def _add_removal_dates(items: list[Leftover]) -> None:
    try:
        events, _error = history.refresh()
    except Exception:  # noqa: BLE001 — la date n'est qu'un complément
        return
    removed: dict[str, datetime] = {}
    for e in events:  # du plus récent au plus ancien
        if e.kind == "remove":
            removed.setdefault(e.ref.split("/")[0], e.when)
    for item in items:
        item.removed = removed.get(item.id)


def trash(items: list[Leftover]) -> list[tuple[Leftover, Exception | None]]:
    """Met les dossiers à la corbeille : [(dossier, erreur ou None)].

    Si la corbeille n'est pas disponible, le dossier reste en place."""
    installed = _installed_ids()  # la liste affichée peut dater
    results: list[tuple[Leftover, Exception | None]] = []
    for item in items:
        error: Exception | None = None
        if item.id in installed:
            error = StillInstalled()
        else:
            try:
                Gio.File.new_for_path(str(item.path)).trash(None)
            except GLib.Error as e:
                error = RuntimeError(e.message)
        results.append((item, error))
    return results
