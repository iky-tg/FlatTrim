#!/usr/bin/env python3
"""Point d'entrée de FlatTrim."""
from flattrim import config, i18n

# Initialiser la langue avant tout import de l'UI
_cfg = config.load()
_lang = _cfg.language
if _lang == "auto":
    i18n.set_language(i18n.detect_language_from_env())
else:
    i18n.set_language(_lang)

from flattrim.ui.app import run  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(run())
