"""Historique des opérations Flatpak, conservé plus longtemps que le journal.

`flatpak history` lit le journal système, qui efface ses vieilles entrées.
`sync()` recopie les opérations dans une base SQLite, d'où qu'elles viennent
(FlatTrim, mintupdate, terminal…)."""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from flattrim import flatpak

# Nom de l'opération dans `flatpak history` -> nom utilisé ici
_KINDS = {"deploy install": "install", "deploy update": "update",
          "uninstall": "remove"}
_lock = threading.Lock()  # plusieurs onglets synchronisent en même temps

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    time INTEGER NOT NULL,        -- secondes depuis 1970, UTC
    kind TEXT NOT NULL,           -- install | update | remove
    ref TEXT NOT NULL,            -- app/ID/arch/branche ou runtime/…
    installation TEXT NOT NULL,
    size INTEGER,                 -- octets libérés ; NULL si inconnu
    PRIMARY KEY (time, kind, ref, installation)
);
-- Dernière taille vue de chaque ref : flatpak ne la donne plus après coup
CREATE TABLE IF NOT EXISTS sizes (
    ref TEXT NOT NULL,
    installation TEXT NOT NULL,
    size INTEGER NOT NULL,
    PRIMARY KEY (ref, installation)
);
"""


@dataclass
class Event:
    when: datetime  # heure locale
    kind: str  # "install" | "update" | "remove"
    ref: str  # ID/arch/branche
    installation: str
    size: int | None = None  # place libérée par une suppression, si connue


def path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state")
    return Path(base) / "flattrim" / "history.db"


def _connect() -> sqlite3.Connection:
    """Ouvre la base. Un fichier abîmé est mis de côté (.invalid)."""
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    for last_try in (False, True):
        db = sqlite3.connect(p, timeout=30)
        try:
            db.executescript(_SCHEMA)
            return db
        except sqlite3.DatabaseError as e:
            db.close()
            # OperationalError : base verrouillée, disque plein… pas abîmée
            if last_try or isinstance(e, sqlite3.OperationalError):
                raise
            p.replace(p.with_name(p.name + ".invalid"))
    raise AssertionError("unreachable")


def sync(now: datetime | None = None) -> None:
    """Ajoute les opérations du journal système qui ne sont pas encore connues.
    `now` : heure UTC sans fuseau."""
    with _lock, closing(_connect()) as db, db:
        operations = [
            {"time": int((when - datetime(1970, 1, 1)).total_seconds()),
             "kind": _KINDS[change], "ref": ref, "installation": installation}
            for when, change, ref, installation in flatpak.list_history(now)
            if change in _KINDS and ref]
        # Avant de relever les tailles : une ref supprimée puis réinstallée
        # doit garder celle qu'elle avait.
        db.executemany(
            "INSERT OR IGNORE INTO events VALUES (:time, :kind, :ref,"
            " :installation, CASE :kind WHEN 'remove' THEN (SELECT size FROM"
            " sizes WHERE ref = :ref AND installation = :installation) END)",
            operations)
        db.executemany(
            "INSERT OR REPLACE INTO sizes VALUES (?, ?, ?)",
            [(f"{r.kind}/{r.ref}", r.installation, r.size)
             for r in flatpak.list_all()])


def load() -> list[Event]:
    """Opérations enregistrées, de la plus récente à la plus ancienne."""
    with _lock, closing(_connect()) as db:
        rows = db.execute("SELECT time, kind, ref, installation, size FROM events"
                          " ORDER BY time DESC, ref").fetchall()
    return [Event(datetime.fromtimestamp(time), kind,
                  ref.removeprefix("app/").removeprefix("runtime/"),
                  installation, size)
            for time, kind, ref, installation, size in rows]


def refresh() -> tuple[list[Event], str]:
    """Synchronise, puis retourne (opérations, erreur). Si le journal système
    est illisible, ce qui est déjà enregistré reste disponible."""
    error = ""
    try:
        sync()
    except Exception as e:  # noqa: BLE001
        error = str(e) or type(e).__name__
    return load(), error


def recent_removals(events: list[Event], days: int = 30, now: datetime | None = None
                    ) -> tuple[list[tuple[datetime, str]], datetime | None]:
    """Suppressions des `days` derniers jours, et date de la plus ancienne
    opération connue si l'historique ne remonte pas aussi loin."""
    limit = (now or datetime.now()) - timedelta(days=days)
    removals = [(e.when, e.ref) for e in events
                if e.kind == "remove" and e.when >= limit]
    oldest = events[-1].when if events else None
    return removals, oldest if oldest and oldest > limit else None
