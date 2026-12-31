"""Onglet Aide : à quoi sert FlatTrim, onglet par onglet."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from flattrim import __version__, distro  # noqa: E402
from flattrim.i18n import tr  # noqa: E402

_URL = "https://github.com/iky-tg/FlatTrim"

# (clé du titre, clé du texte)
_SECTIONS = (
    ("help_words_title", "help_words"),
    ("help_space_title", "help_space"),
    ("help_search_title", "help_search"),
    ("tab_dashboard", "help_dashboard"),
    ("tab_update", "help_update"),
    ("tab_purge", "help_purge"),
    ("tab_data", "help_data"),
    ("tab_pins", "help_pins"),
    ("tab_history", "help_history"),
    ("tab_config", "help_config"),
)


class HelpPanel(Gtk.Box):
    """Texte d'aide statique, défilant."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)

        self._content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._content.set_border_width(16)

        self._add_markup(f"<big><b>FlatTrim {__version__}</b></big>\n{GLib.markup_escape_text(tr('help_intro'))}")
        for title, body in _SECTIONS:
            text = tr(body)
            if title == "tab_purge":
                schedule = distro.mint_purge_active()
                if schedule:
                    text += "\n• " + tr(f"purge_removals_mint_{schedule}")
            self._add_markup(f"<b>{GLib.markup_escape_text(tr(title))}</b>", margin_top=10)
            self._add_markup(GLib.markup_escape_text(text))
        self._add_markup(
            f'<small><a href="{_URL}">{_URL}</a> — {GLib.markup_escape_text(tr("help_license"))}</small>',
            margin_top=10)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.add(self._content)
        self.pack_start(scrolled, True, True, 0)

    def _add_markup(self, markup: str, margin_top: int = 0) -> None:
        label = Gtk.Label()
        label.set_markup(markup)
        label.set_xalign(0)
        label.set_line_wrap(True)
        label.set_max_width_chars(100)
        label.set_margin_top(margin_top)
        self._content.pack_start(label, False, False, 0)
