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
class Config:
    auto_update: AutoUpdate = field(default_factory=AutoUpdate)
    purge: Purge = field(default_factory=Purge)
    notifications: bool = True
    log_dir: str = ""
    language: str = "auto"   # "auto" | "fr" | "en"

    def __post_init__(self):
        if not self.log_dir:
            home = Path.home()
            self.log_dir = str(home / ".local" / "share" / "flattrim" / "logs")


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
    return Path(base) / "flattrim"


def default_path() -> Path:
    return config_dir() / "flattrim.yaml"


def _from_dict(d: dict | None) -> Config:
    d = d or {}
    au = d.get("auto_update", {}) or {}
    pg = d.get("purge", {}) or {}
    return Config(
        auto_update=AutoUpdate(
            enabled=bool(au.get("enabled", False)),
            schedule=str(au.get("schedule", "weekly")),
            hour=int(au.get("hour", 3)),
        ),
        purge=Purge(keep_dev_tools=bool(pg.get("keep_dev_tools", True))),
        notifications=bool(d.get("notifications", True)),
        log_dir=str(d.get("log_dir", "")) or Config().log_dir,
        language=str(d.get("language", "auto")),
    )


def load(path: Path | None = None) -> Config:
    """Charge la config ; si absente, écrit les défauts et retourne."""
    p = path or default_path()
    if not p.exists():
        cfg = Config()
        save(cfg, p)
        return cfg
    with p.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    return _from_dict(raw)


def save(cfg: Config, path: Path | None = None) -> None:
    """Écrit la config en YAML."""
    p = path or default_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        yaml.safe_dump(asdict(cfg), f, sort_keys=False, allow_unicode=True)
