#!/usr/bin/env python3
"""Point d'entrée de FlatTrim."""
import argparse

from flattrim import config, i18n

# Initialiser la langue avant tout import de l'UI
_cfg = config.load()
_lang = _cfg.language
if _lang == "auto":
    i18n.set_language(i18n.detect_language_from_env())
else:
    i18n.set_language(_lang)


def main() -> int:
    parser = argparse.ArgumentParser(prog="flattrim")
    parser.add_argument("--check", action="store_true",
                        help="check in the background and send notifications")
    parser.add_argument("--update", action="store_true",
                        help="update everything in the background and notify the result")
    parser.add_argument("--tab", choices=("update", "pins", "history"),
                        help="open this tab")
    args = parser.parse_args()
    if args.check:  # sans GTK : lancé par le timer systemd
        from flattrim.notify import run_check
        return run_check()
    if args.update:  # idem
        from flattrim.notify import run_update
        return run_update()
    from flattrim.ui.app import run
    return run(args.tab)


if __name__ == "__main__":
    raise SystemExit(main())
