"""Notifications : runtimes épinglés inutilisés, mises à jour disponibles, et
résultat d'une mise à jour.

`run.py --check`, lancé chaque jour par un timer systemd user, ne signale que
ce qui est nouveau depuis la dernière notification. `run.py --update` fait la
mise à jour automatique et signale son résultat."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Gio, GLib

from flattrim import config, flatpak, history, launcher, updater
from flattrim.i18n import tr

_MAX_NAMES = 4
_RETRIES, _RETRY_DELAY = 3, 600  # réseau absent, par exemple au démarrage
_SERVER_TIMEOUT = 120  # bureau pas encore prêt, à l'ouverture de session
_MAX_ERROR = 200  # caractères
_CLICK_TIMEOUT = 6 * 3600  # au-delà, le clic n'est plus attendu


@dataclass
class Message:
    title: str
    body: str
    tab: str = ""  # onglet ouvert par un clic : "pins" | "update" | "history"
    urgent: bool = False  # échec : reste affiché plus longtemps


# ------------------------------------------------------------- déjà signalé

def _state_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state")
    return Path(base) / "flattrim" / "notified.json"


def _load_state() -> dict[str, list[str]]:
    try:
        raw = json.loads(_state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if isinstance(v, list)}


def save_state(state: dict[str, list[str]]) -> None:
    p = _state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, indent=1), encoding="utf-8")


# ------------------------------------------------------------- vérification

def _names(names: list[str]) -> str:
    text = ", ".join(names[:_MAX_NAMES])
    if len(names) > _MAX_NAMES:
        text = tr("pins_used_by_more", apps=text, count=len(names) - _MAX_NAMES)
    return text


def _check_pins() -> tuple[list[str], Message]:
    pins = flatpak.list_unused_pins()
    size = flatpak.human_size(sum(r.size for r in pins))
    return [f"{r.installation}:{r.ref}" for r in pins], Message(
        tr("notify_pins_title", count=len(pins)),
        tr("notify_pins_body", names=_names([r.id for r in pins]), size=size),
        "pins")


def _check_updates(retries: int) -> tuple[list[str], Message]:
    updates, error = flatpak.list_updates()
    while error and not updates and retries > 0:
        time.sleep(_RETRY_DELAY)
        retries -= 1
        updates, error = flatpak.list_updates()
    if error and not updates:
        raise RuntimeError(error)
    names = [ref.removeprefix("app/").removeprefix("runtime/").split("/")[0]
             for ref, _old, _new in updates]
    return [f"{ref} {new}" for ref, _old, new in updates], Message(
        tr("notify_updates_title", count=len(updates)), _names(names), "update")


def check(cfg: config.Config, everything: bool = False
          ) -> tuple[list[Message], dict[str, list[str]], list[str]]:
    """Retourne (messages à afficher, état à enregistrer une fois affichés,
    erreurs). `everything` : redire aussi ce qui a déjà été signalé."""
    old, state = _load_state(), {}
    messages, errors = [], []
    checks = []
    if cfg.notifications.unused_pins:
        checks.append(("pins", _check_pins))
    if cfg.notifications.updates:
        checks.append(("updates",
                       lambda: _check_updates(0 if everything else _RETRIES)))
    for kind, run in checks:
        known = old.get(kind, [])
        try:
            found, message = run()
        except Exception as e:  # noqa: BLE001
            errors.append(str(e) or type(e).__name__)
            state[kind] = known
            continue
        state[kind] = found
        if found and (everything or set(found) - set(known)):
            messages.append(message)
    return messages, state, errors


def update_message(result: updater.Result) -> Message | None:
    """Résultat d'une mise à jour. None s'il n'y avait rien à faire."""
    lines = [tr(key, names=_names(names)) for key, names in (
        ("notify_update_updated", result.updated),
        ("notify_update_installed", result.installed)) if names]
    if not result.error:
        return Message(tr("notify_update_done_title"), "\n".join(lines),
                       "history") if lines else None
    error = result.error
    if len(error) > _MAX_ERROR:
        error = error[:_MAX_ERROR] + "…"
    title = "notify_update_partial_title" if lines else "notify_update_failed_title"
    return Message(tr(title), "\n".join([*lines, error]), "update", urgent=True)


# ---------------------------------------------------------------- affichage

_NAME = "org.freedesktop.Notifications"
_PATH = "/org/freedesktop/Notifications"


class Notifier:
    """Affiche des notifications et ouvre FlatTrim quand on clique dessus.

    Le clic n'est reçu que si la boucle GLib de ce processus tourne."""

    def __init__(self, on_empty=None) -> None:
        self._on_empty = on_empty  # appelé quand il ne reste rien à attendre
        self._tabs: dict[int, str] = {}
        self._bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self._bus.signal_subscribe(
            _NAME, _NAME, None, _PATH, None, Gio.DBusSignalFlags.NONE,
            self._on_signal)

    def wait_for_server(self) -> None:
        """Attend que le bureau sache afficher des notifications."""
        deadline = time.monotonic() + _SERVER_TIMEOUT
        while time.monotonic() < deadline:
            reply = self._bus.call_sync(
                "org.freedesktop.DBus", "/org/freedesktop/DBus",
                "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", (_NAME,)),
                GLib.VariantType("(b)"), Gio.DBusCallFlags.NONE, 10000, None)
            if reply.unpack()[0]:
                return
            time.sleep(2)

    def send(self, message: Message) -> None:
        actions = []
        if message.tab:
            # "default" : clic sur la notification elle-même
            actions = ["default", tr("notify_open"), "open", tr("notify_open")]
        hints = {"desktop-entry": GLib.Variant("s", "flattrim")}
        if message.urgent:
            # La durée demandée est ignorée par Cinnamon ; une notification
            # critique y reste 10 s, puis dans la liste jusqu'à être lue.
            hints["urgency"] = GLib.Variant("y", 2)
        reply = self._bus.call_sync(
            _NAME, _PATH, _NAME, "Notify",
            GLib.Variant("(susssasa{sv}i)", (
                "FlatTrim", 0, str(launcher.ICON_PATH), message.title,
                message.body, actions, hints, -1)),
            GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, 10000, None)
        if message.tab:
            self._tabs[reply.unpack()[0]] = message.tab

    def _on_signal(self, _bus, _sender, _path, _iface, signal, params) -> None:
        if signal not in ("ActionInvoked", "NotificationClosed"):
            return
        number = params.unpack()[0]
        tab = self._tabs.pop(number, None)
        if tab is None:  # notification d'une autre application
            return
        if signal == "ActionInvoked":
            open_tab(tab)
            # Certains bureaux la laissent affichée après le clic
            self._bus.call_sync(
                _NAME, _PATH, _NAME, "CloseNotification",
                GLib.Variant("(u)", (number,)), None,
                Gio.DBusCallFlags.NONE, 10000, None)
        if not self._tabs and self._on_empty is not None:
            self._on_empty()


def open_tab(tab: str) -> None:
    """Ouvre FlatTrim, ou la fenêtre déjà ouverte, sur un onglet."""
    subprocess.Popen([*launcher.command(), "--tab", tab], start_new_session=True)


def _show(messages: list[Message], on_shown=lambda: None) -> None:
    """Affiche les messages et reste en vie tant qu'on peut cliquer."""
    loop = GLib.MainLoop()
    notifier = Notifier(on_empty=loop.quit)
    notifier.wait_for_server()
    for message in messages:
        notifier.send(message)
    on_shown()
    GLib.timeout_add_seconds(_CLICK_TIMEOUT, loop.quit)
    loop.run()


def run_update() -> int:
    """Mise à jour automatique : tout mettre à jour, puis signaler le résultat."""
    before = updater.snapshot()
    for attempt in range(_RETRIES + 1):
        if attempt:
            time.sleep(_RETRY_DELAY)
        # La sortie va dans le journal systemd
        result = updater.run(updater.command(), lambda line: print(line, flush=True))
        if not result.error:
            break
        print(f"flattrim --update: {result.error}", file=sys.stderr, flush=True)
    # Un essai raté a pu mettre à jour une partie
    result.updated, result.installed = updater.changes(before, updater.snapshot())
    message = update_message(result)
    if message is not None:
        _show([message])
    return 1 if result.error else 0


def run_check() -> int:
    """Vérification en arrière-plan. Reste en vie tant qu'on peut cliquer."""
    cfg = config.load()
    history_errors = []
    if cfg.history.daily:  # d'abord : la suite peut attendre le réseau
        try:
            history.sync()
        except Exception as e:  # noqa: BLE001
            history_errors.append(str(e) or type(e).__name__)
    messages, state, errors = check(cfg)
    errors = history_errors + errors
    for error in errors:
        print(f"flattrim --check: {error}", file=sys.stderr)
    if messages:
        _show(messages, on_shown=lambda: save_state(state))
    else:
        save_state(state)
    return 1 if errors else 0
