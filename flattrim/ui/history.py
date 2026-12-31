"""Onglet Historique : opérations Flatpak enregistrées, par n'importe quel outil."""
from __future__ import annotations

import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

from flattrim import flatpak, history  # noqa: E402
from flattrim.i18n import tr  # noqa: E402
from flattrim.ui.widgets import SearchEntry, make_no_match_label  # noqa: E402


class HistoryPanel(Gtk.Box):
    """Liste filtrable des installations, mises à jour et suppressions."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_margin_top(10)
        self.set_margin_bottom(10)
        self.set_margin_start(10)
        self.set_margin_end(10)

        self._events: list[history.Event] = []

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        title = Gtk.Label()
        title.set_markup(f"<b>{tr('hist_title')}</b>")
        title.set_xalign(0)
        self.refresh_btn = Gtk.Button(label=tr("dash_refresh"))
        self.refresh_btn.connect("clicked", lambda _b: self.refresh_async())
        header.pack_start(title, True, True, 0)
        header.pack_end(self.refresh_btn, False, False, 0)
        self.pack_start(header, False, False, 0)

        explanation = Gtk.Label()
        explanation.set_markup(
            f"<small><i>{GLib.markup_escape_text(tr('hist_explanation'))}</i></small>")
        explanation.set_xalign(0)
        explanation.set_line_wrap(True)
        self.pack_start(explanation, False, False, 0)

        filters = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.search = SearchEntry(self._fill)
        filters.pack_start(self.search, True, True, 0)
        self.combo_kind = Gtk.ComboBoxText()
        self.combo_kind.append("all", tr("hist_all"))
        for kind in ("remove", "update", "install"):
            self.combo_kind.append(kind, tr(f"hist_only_{kind}"))
        self.combo_kind.set_active_id("all")
        self.combo_kind.connect("changed", lambda _c: self._fill())
        filters.pack_end(self.combo_kind, False, False, 0)
        self.pack_start(filters, False, False, 0)

        # date, opération, ref, place libérée
        self.store = Gtk.ListStore(str, str, str, str)
        self.view = Gtk.TreeView(model=self.store)
        self.view.set_enable_search(False)  # le champ de recherche suffit
        for idx, key in enumerate(("hist_col_date", "hist_col_kind",
                                   "hist_col_ref", "hist_col_size")):
            renderer = Gtk.CellRendererText()
            col = Gtk.TreeViewColumn(tr(key), renderer, text=idx)
            if key == "hist_col_ref":
                renderer.set_property("ellipsize", Pango.EllipsizeMode.MIDDLE)
                col.set_expand(True)
            self.view.append_column(col)

        scrolled = Gtk.ScrolledWindow()
        scrolled.add(self.view)
        self.empty_label = make_no_match_label()
        self.empty_label.set_no_show_all(True)
        self.empty_label.hide()
        overlay = Gtk.Overlay()
        overlay.add(scrolled)
        overlay.add_overlay(self.empty_label)
        self.pack_start(overlay, True, True, 0)

        self.summary_label = Gtk.Label()
        self.summary_label.set_xalign(0)
        self.summary_label.set_line_wrap(True)
        self.pack_start(self.summary_label, False, False, 0)

        self.error_label = Gtk.Label()
        self.error_label.set_xalign(0)
        self.error_label.set_line_wrap(True)
        self.error_label.set_no_show_all(True)
        self.pack_start(self.error_label, False, False, 0)

    def refresh_async(self) -> None:
        if not self.refresh_btn.get_sensitive():
            return  # déjà en cours
        self.refresh_btn.set_sensitive(False)
        threading.Thread(target=self._worker_refresh, daemon=True).start()

    def _worker_refresh(self) -> None:
        try:
            events, error = history.refresh()
        except Exception as e:  # noqa: BLE001
            events, error = [], str(e) or type(e).__name__
        GLib.idle_add(self._render, events, error)

    def _render(self, events: list[history.Event], error: str = "") -> bool:
        self.refresh_btn.set_sensitive(True)
        self.error_label.set_text(tr("hist_error", error=error) if error else "")
        self.error_label.set_visible(bool(error))
        if events != self._events or not events:
            self._events = events
            self._fill()
        return False

    def _shown(self) -> list[history.Event]:
        kind = self.combo_kind.get_active_id()
        return [e for e in self._events
                if kind in ("all", e.kind) and self.search.matches(e.ref)]

    def _fill(self) -> None:
        shown = self._shown()
        date_format = tr("purge_removals_date")
        self.view.set_model(None)  # plus rapide pour une longue liste
        self.store.clear()
        for e in shown:
            size = "" if e.size is None else flatpak.human_size(e.size)
            self.store.append(
                [e.when.strftime(date_format), tr(f"hist_{e.kind}"), e.ref, size])
        self.view.set_model(self.store)

        parts = []
        if self._events:
            parts.append(tr("hist_summary", count=len(shown)))
            freed = sum(e.size or 0 for e in shown)
            if freed:
                parts.append(tr("hist_freed", size=flatpak.human_size(freed)))
            parts.append(tr("hist_since",
                            date=self._events[-1].when.strftime(date_format)))
        self.summary_label.set_text(" — ".join(parts))
        self.empty_label.set_text(
            tr("hist_no_match" if self._events else "hist_empty"))
        self.empty_label.set_visible(not shown)
