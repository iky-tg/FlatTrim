"""Exécution d'une mise à jour, avec son résultat : ce qui a changé et l'erreur.

Sans GTK : sert à l'onglet Mise à jour et à `run.py --update`."""
from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field

from flattrim import flatpak

# Dépôt injoignable : flatpak n'affiche que cet avertissement, puis « Nothing
# to do » avec un code retour 0.
_FETCH_WARNING = "remote fetch error as non-fatal"


@dataclass
class Result:
    updated: list[str] = field(default_factory=list)  # noms, applications d'abord
    installed: list[str] = field(default_factory=list)  # ajoutés au passage
    error: str = ""  # vide si tout a réussi


def command(refs: list[str] | None = None) -> list[str]:
    """Commande qui met à jour `refs`, ou tout."""
    return ["flatpak", "update", "-y", "--noninteractive", *(refs or [])]


def snapshot() -> dict[tuple[str, str], tuple[str, str]]:
    """Version installée de chaque ref : {(ref, installation): (commit, nom)}."""
    try:
        return flatpak.list_commits()
    except (flatpak.AuthCancelled, RuntimeError, OSError):
        return {}  # la mise à jour compte plus que la liste de ses résultats


def changes(before: dict, after: dict) -> tuple[list[str], list[str]]:
    """Noms de ce qui a changé de version et de ce qui a été ajouté entre deux
    relevés. Une mise à jour peut installer un runtime ou un pilote."""
    if not before:  # relevé raté : tout semblerait ajouté
        return [], []
    updated = [name for key, (commit, name) in after.items()
               if key in before and before[key][0] != commit]
    return updated, [name for key, (_commit, name) in after.items()
                     if key not in before]


def _error_of(code: int, lines: list[str]) -> str:
    """Dernière erreur affichée par flatpak, sans son préfixe."""
    if code == 0:
        return ""
    for line in reversed(lines):
        if line.lower().startswith("error: "):
            return line[len("error: "):]
    return lines[-1] if lines else f"code {code}"


def run(cmd: list[str], on_line: Callable[[str], None]) -> Result:
    """Lance `cmd` et passe chaque ligne affichée à `on_line`."""
    before = snapshot()
    lines: list[str] = []
    try:
        with subprocess.Popen(cmd, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, env=flatpak.ENV) as proc:
            assert proc.stdout is not None
            for line in proc.stdout:
                line = line.rstrip("\n")
                if line:
                    lines.append(line)
                    on_line(line)
        error = _error_of(proc.returncode, lines)
        if not error and any(_FETCH_WARNING in line for line in lines):
            # L'avertissement vient aussi d'une application retirée de son
            # dépôt : seule une vérification dit si un dépôt est injoignable.
            error = flatpak.list_updates()[1].removeprefix("error: ")
    except Exception as e:  # noqa: BLE001
        error = str(e) or type(e).__name__
    return Result(*changes(before, snapshot()), error)
