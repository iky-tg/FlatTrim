"""Helpers réutilisables pour l'UI GTK3 de FlatTrim."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from flattrim.i18n import tr  # noqa: E402


def make_log_view(min_height: int = 100):
    """Construit un cadre 'Journal' avec titre et boutons Copier/Vider
    sur la même ligne, puis la zone de texte en dessous.

    Retourne un tuple (frame, text_view, text_buffer).
    """
    # Cadre sans label par défaut (on met un header custom)
    frame = Gtk.Frame()

    # En-tête : titre à gauche, boutons à droite, sur une seule ligne
    header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    header.set_margin_top(4)
    header.set_margin_bottom(4)
    header.set_margin_start(6)
    header.set_margin_end(6)

    title = Gtk.Label()
    title.set_markup(f"<b>{tr('log_title')}</b>")
    title.set_xalign(0)
    header.pack_start(title, True, True, 0)

    copy_btn = Gtk.Button(label=tr("log_copy"))
    clear_btn = Gtk.Button(label=tr("log_clear"))
    header.pack_end(clear_btn, False, False, 0)
    header.pack_end(copy_btn, False, False, 0)

    # Zone de texte
    text_view = Gtk.TextView()
    text_view.set_editable(False)
    text_view.set_monospace(True)
    text_buffer = text_view.get_buffer()

    scrolled = Gtk.ScrolledWindow()
    scrolled.set_min_content_height(min_height)
    scrolled.add(text_view)

    # VBox qui contient l'en-tête ET la zone de texte
    vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    vbox.set_margin_top(4)
    vbox.set_margin_bottom(6)
    vbox.set_margin_start(6)
    vbox.set_margin_end(6)
    vbox.pack_start(header, False, False, 0)
    vbox.pack_start(scrolled, True, True, 0)

    frame.add(vbox)

    # Handlers
    def _on_copy(_b):
        start, end = text_buffer.get_bounds()
        text = text_buffer.get_text(start, end, True)
        clipboard = Gtk.Clipboard.get_default(Gtk.Widget.get_display(text_view))
        clipboard.set_text(text, -1)

    def _on_clear(_b):
        text_buffer.set_text("")

    copy_btn.connect("clicked", _on_copy)
    clear_btn.connect("clicked", _on_clear)

    return frame, text_view, text_buffer
