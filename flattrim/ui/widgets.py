"""Helpers réutilisables pour l'UI GTK3 de FlatTrim."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from flattrim.i18n import tr  # noqa: E402


class SearchEntry(Gtk.SearchEntry):
    """Champ qui filtre une liste par nom. Échap l'efface."""

    def __init__(self, on_changed) -> None:
        super().__init__()
        self.set_placeholder_text(tr("search_placeholder"))
        # « changed » et non « search-changed », qui attend un peu : la liste
        # affichée et la sélection doivent toujours correspondre au texte.
        self.connect("changed", lambda _e: on_changed())
        self.connect("stop-search", lambda _e: self.set_text(""))

    def matches(self, name: str) -> bool:
        """Vrai si `name` contient tous les mots saisis, sans tenir compte de la casse."""
        name = name.casefold()
        return all(word in name for word in self.get_text().casefold().split())


def summarize_apps(apps: list[str]) -> str:
    """Les trois premiers noms, puis le nombre des autres."""
    text = ", ".join(apps[:3])
    if len(apps) > 3:
        text = tr("pins_used_by_more", apps=text, count=len(apps) - 3)
    return text


def make_no_match_label() -> Gtk.Label:
    """Message affiché quand le filtre masque toutes les lignes."""
    label = Gtk.Label(label=tr("search_no_match"))
    label.set_margin_top(12)
    label.set_margin_bottom(12)
    label.get_style_context().add_class("dim-label")
    label.show()
    return label


def filter_listbox(listbox: Gtk.ListBox, search: SearchEntry) -> None:
    """Filtre les lignes d'après leur `search_name`. Une ligne qui n'en a pas
    (message « rien à afficher ») reste visible."""
    listbox.set_filter_func(
        lambda row: not hasattr(row, "search_name") or search.matches(row.search_name))
    listbox.set_placeholder(make_no_match_label())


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
