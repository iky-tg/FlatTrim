"""Helpers réutilisables pour l'UI GTK3 de FlatTrim."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402


def make_log_view(min_height: int = 100):
    """Construit un cadre 'Journal' avec boutons Copier et Vider.

    Retourne un tuple (frame, text_view, text_buffer).
    """
    frame = Gtk.Frame(label="Journal")
    vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    vbox.set_margin_top(6)
    vbox.set_margin_bottom(6)
    vbox.set_margin_start(6)
    vbox.set_margin_end(6)

    # Barre de boutons
    btn_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    copy_btn = Gtk.Button(label="Copier")
    clear_btn = Gtk.Button(label="Vider")
    btn_bar.pack_end(clear_btn, False, False, 0)
    btn_bar.pack_end(copy_btn, False, False, 0)

    # Zone de texte
    text_view = Gtk.TextView()
    text_view.set_editable(False)
    text_view.set_monospace(True)
    text_buffer = text_view.get_buffer()

    scrolled = Gtk.ScrolledWindow()
    scrolled.set_min_content_height(min_height)
    scrolled.add(text_view)

    vbox.pack_start(btn_bar, False, False, 0)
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
