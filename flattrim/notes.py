"""Notes sur les runtimes protégés : pourquoi chacun a été épinglé.

Elles sont à part de flattrim.yaml, que l'onglet Configuration réécrit en entier.
"""
from __future__ import annotations

import os
from pathlib import Path

import yaml

from flattrim import config
from flattrim.flatpak import Ref


def default_path() -> Path:
    return config.config_dir() / "notes.yaml"


def key(rt: Ref) -> str:
    """Un même runtime peut être installé pour le système et l'utilisateur."""
    return f"{rt.installation}:{rt.ref}"


def load() -> dict[str, str]:
    """Notes enregistrées, par `key()`. Un fichier illisible est mis de côté."""
    p = default_path()
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (yaml.YAMLError, UnicodeDecodeError):
        p.replace(p.with_name(p.name + ".invalid"))
        return {}
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if isinstance(k, str) and isinstance(v, str)}


def save(rt: Ref, text: str) -> str:
    """Enregistre la note de `rt`, ou l'efface si elle est vide.
    Retourne le texte gardé."""
    text = " ".join(text.split())
    notes = load()
    if text:
        notes[key(rt)] = text
    else:
        notes.pop(key(rt), None)
    p = default_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    # Écrit à côté puis renomme : une écriture interrompue ne perd rien.
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(yaml.safe_dump(notes, allow_unicode=True), encoding="utf-8")
    os.replace(tmp, p)
    return text
