"""Configuration FlatTrim : fichier YAML dans ~/.config/flattrim/flattrim.yaml."""
from __future__ import annotations

import os
from dataclasses import dataclass, field, asdict
from pathlib import Path

import yaml


@dataclass
class AutoUpdate:
    enabled: bool = False
    schedule: str = "weekly"   # daily | weekly | monthly
    hour: int = 3


@dataclass
class Purge:
    keep_dev_tools: bool = True


@dataclass
class Notifications:
    unused_pins: bool = False
    updates: bool = False
    update_result: bool = False  # à la fin d'une mise à jour


@dataclass
class History:
    daily: bool = False  # enregistrer aussi quand FlatTrim est fermé


@dataclass
class Config:
    auto_update: AutoUpdate = field(default_factory=AutoUpdate)
    purge: Purge = field(default_factory=Purge)
    notifications: Notifications = field(default_factory=Notifications)
    history: History = field(default_factory=History)
    language: str = "auto"   # "auto" | "fr" | "en"


def needs_daily_check(cfg: Config) -> bool:
    """Vrai si un réglage demande la vérification quotidienne."""
    return (cfg.notifications.unused_pins or cfg.notifications.updates
            or cfg.history.daily)


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
    return Path(base) / "flattrim"


def default_path() -> Path:
    return config_dir() / "flattrim.yaml"


def _section(d: dict, key: str) -> dict:
    value = d.get(key)
    return value if isinstance(value, dict) else {}


def _choice(value, allowed: tuple, default):
    """`value` si elle est permise, sinon `default` (True n'est pas 1)."""
    ok = any(type(value) is type(a) and value == a for a in allowed)
    return value if ok else default


def _from_dict(d: dict) -> Config:
    """Lit la config. Une valeur absente ou invalide prend son défaut."""
    au, pg, ref = _section(d, "auto_update"), _section(d, "purge"), Config()
    nt, hs = _section(d, "notifications"), _section(d, "history")
    booleans = (True, False)
    return Config(
        auto_update=AutoUpdate(
            enabled=_choice(au.get("enabled"), booleans, ref.auto_update.enabled),
            schedule=_choice(au.get("schedule"), ("daily", "weekly", "monthly"),
                             ref.auto_update.schedule),
            hour=_choice(au.get("hour"), tuple(range(24)), ref.auto_update.hour),
        ),
        purge=Purge(keep_dev_tools=_choice(
            pg.get("keep_dev_tools"), booleans, ref.purge.keep_dev_tools)),
        notifications=Notifications(
            unused_pins=_choice(nt.get("unused_pins"), booleans,
                                ref.notifications.unused_pins),
            updates=_choice(nt.get("updates"), booleans,
                            ref.notifications.updates),
            update_result=_choice(nt.get("update_result"), booleans,
                                  ref.notifications.update_result),
        ),
        history=History(daily=_choice(
            hs.get("daily"), booleans, ref.history.daily)),
        language=_choice(d.get("language"), ("auto", "fr", "en"), ref.language),
    )


def load(path: Path | None = None) -> Config:
    """Charge la config ; si absente, écrit les défauts et retourne.

    Un fichier illisible est mis de côté (.invalid) et remplacé par les
    défauts, pour que l'application démarre quand même."""
    p = path or default_path()
    if p.exists():
        try:
            raw = yaml.safe_load(p.read_text(encoding="utf-8"))
        except (yaml.YAMLError, UnicodeDecodeError):
            p.replace(p.with_name(p.name + ".invalid"))
        else:
            return _from_dict(raw if isinstance(raw, dict) else {})
    cfg = Config()
    save(cfg, p)
    return cfg


def save(cfg: Config, path: Path | None = None) -> None:
    """Écrit la config en YAML."""
    p = path or default_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        yaml.safe_dump(asdict(cfg), f, sort_keys=False, allow_unicode=True)
