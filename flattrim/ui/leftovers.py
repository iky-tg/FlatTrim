"""Onglet Données : dossiers laissés par des applications désinstallées."""
from __future__ import annotations

import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

from flattrim import flatpak, leftovers  # noqa: E402
from flattrim.i18n import tr  # noqa: E402
from flattrim.ui.widgets import SearchEntry, filter_listbox  # noqa: E402

_MAX_NAMES = 10  # dans la demande de confirmation


class LeftoversPanel(Gtk.Box):
    """Liste des dossiers oubliés. Rien n'est coché d'avance."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_margin_top(10)
        self.set_margin_bottom(10)
        self.set_margin_start(10)
        self.set_margin_end(10)

        self._items: list[leftovers.Leftover] = []
        self._checks: list[Gtk.CheckButton] = []
        self._busy = False

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        title = Gtk.Label()
        title.set_markup(f"<b>{tr('data_title')}</b>")
        title.set_xalign(0)
        self.refresh_btn = Gtk.Button(label=tr("dash_refresh"))
        self.refresh_btn.connect("clicked", lambda _b: self.refresh_async())
        header.pack_start(title, True, True, 0)
        header.pack_end(self.refresh_btn, False, False, 0)
        self.pack_start(header, False, False, 0)

        explanation = Gtk.Label()
        explanation.set_markup(
            f"<small><i>{GLib.markup_escape_text(tr('data_explanation'))}</i></small>")
        explanation.set_xalign(0)
        explanation.set_line_wrap(True)
        self.pack_start(explanation, False, False, 0)

        self.search = SearchEntry(self._on_search_changed)
        self.pack_start(self.search, False, False, 0)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        filter_listbox(self.listbox, self.search)
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.add(self.listbox)
        self.pack_start(scrolled, True, True, 0)

        self.status_label = Gtk.Label()
        self.status_label.set_xalign(0)
        self.status_label.set_line_wrap(True)
        self.status_label.set_selectable(True)
        self.pack_start(self.status_label, False, False, 0)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.total_label = Gtk.Label()
        self.trash_btn = Gtk.Button(label=tr("data_trash"))
        self.trash_btn.get_style_context().add_class("destructive-action")
        self.trash_btn.connect("clicked", self._on_trash_clicked)
        footer.pack_start(self.total_label, True, True, 0)
        footer.pack_end(self.trash_btn, False, False, 0)
        self.pack_start(footer, False, False, 0)
        self._show_message(tr("data_searching"))

    # ------------------------------------------------------------------ liste

    def refresh_async(self) -> None:
        if self._busy:
            return
        self._set_busy(True)
        threading.Thread(target=self._worker_refresh, daemon=True).start()

    def _worker_refresh(self) -> None:
        try:
            items, error = leftovers.find(), ""
        except Exception as e:  # noqa: BLE001
            items, error = [], str(e) or type(e).__name__
        GLib.idle_add(self._render, items, error)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.refresh_btn.set_sensitive(not busy)
        self._update_total()

    def _clear(self) -> None:
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        self._items, self._checks = [], []

    def _show_message(self, text: str) -> None:
        """Remplace la liste par un message."""
        self._clear()
        row = Gtk.ListBoxRow()
        label = Gtk.Label(label=text)
        label.set_line_wrap(True)
        label.set_margin_top(12)
        label.set_margin_bottom(12)
        row.add(label)
        self.listbox.add(row)
        self.listbox.show_all()
        self._update_total()

    def _render(self, items: list[leftovers.Leftover], error: str = "") -> bool:
        checked = {i.id for i, c in zip(self._items, self._checks) if c.get_active()}
        if error:
            self._show_message(tr("data_error", error=error))
        elif not items:
            self._show_message(tr("data_none"))
        else:
            self._clear()
            for item in items:
                self._add_row(item, item.id in checked)
            self.listbox.show_all()
        self._set_busy(False)
        return False

    def _add_row(self, item: leftovers.Leftover, active: bool) -> None:
        check = Gtk.CheckButton()
        check.set_active(active)
        check.connect("toggled", lambda _c: self._update_total())

        name = Gtk.Label()
        name.set_markup(f"<tt>{GLib.markup_escape_text(item.id)}</tt>  —  "
                        f"{GLib.markup_escape_text(flatpak.human_size(item.size))}")
        name.set_xalign(0)
        name.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        date_format = tr("data_date")
        details = []
        if item.modified:
            details.append(tr("data_modified", date=item.modified.strftime(date_format)))
        if item.removed:
            details.append(tr("data_removed", date=item.removed.strftime(date_format)))
        info = Gtk.Label()
        info.set_markup(f"<small>{GLib.markup_escape_text(' — '.join(details))}</small>")
        info.set_xalign(0)
        info.get_style_context().add_class("dim-label")
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        texts.pack_start(name, False, False, 0)
        texts.pack_start(info, False, False, 0)

        open_btn = Gtk.Button(label=tr("data_open"))
        open_btn.set_valign(Gtk.Align.CENTER)
        open_btn.connect("clicked", lambda _b: self._open(item))

        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hbox.set_border_width(3)
        hbox.pack_start(check, False, False, 0)
        hbox.pack_start(texts, True, True, 0)
        hbox.pack_end(open_btn, False, False, 0)
        row = Gtk.ListBoxRow()
        row.search_name = item.id
        row.add(hbox)
        self.listbox.add(row)
        self._items.append(item)
        self._checks.append(check)

    def _open(self, item: leftovers.Leftover) -> None:
        try:
            Gtk.show_uri_on_window(self.get_toplevel(), item.path.as_uri(),
                                   Gtk.get_current_event_time())
        except GLib.Error as e:
            self.status_label.set_text(tr("cfg_flash_error", error=e.message))

    # -------------------------------------------------------------- sélection

    def _on_search_changed(self) -> None:
        self.listbox.invalidate_filter()
        self._update_total()

    def _selected(self) -> list[leftovers.Leftover]:
        """Lignes cochées et visibles : ne jamais toucher à une ligne masquée."""
        return [i for i, c in zip(self._items, self._checks)
                if c.get_active() and self.search.matches(i.id)]

    def _update_total(self) -> None:
        shown = [i for i in self._items if self.search.matches(i.id)]
        selected = self._selected()
        self.total_label.set_text(tr(
            "data_selection", count=len(selected), total=len(shown),
            size=flatpak.human_size(sum(i.size for i in selected)),
            total_size=flatpak.human_size(sum(i.size for i in shown))))
        self.trash_btn.set_sensitive(bool(selected) and not self._busy)

    # -------------------------------------------------------------- corbeille

    def _confirm(self, items: list[leftovers.Leftover]) -> bool:
        dialog = Gtk.MessageDialog(
            transient_for=self.get_toplevel(),
            modal=True,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.NONE,
            text=tr("data_confirm_title", count=len(items),
                    size=flatpak.human_size(sum(i.size for i in items))),
        )
        names = [f"• {i.id}" for i in items[:_MAX_NAMES]]
        if len(items) > _MAX_NAMES:
            names.append(tr("data_confirm_more", count=len(items) - _MAX_NAMES))
        dialog.format_secondary_text("\n".join(names) + "\n\n" + tr("data_confirm_text"))
        dialog.add_button(tr("data_cancel"), Gtk.ResponseType.CANCEL)
        dialog.add_button(tr("data_trash"), Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        response = dialog.run()
        dialog.destroy()
        return response == Gtk.ResponseType.OK

    def _on_trash_clicked(self, _btn: Gtk.Button) -> None:
        items = self._selected()
        if self._busy or not items or not self._confirm(items):
            return
        self._set_busy(True)
        threading.Thread(target=self._worker_trash, args=(items,), daemon=True).start()

    def _worker_trash(self, items: list[leftovers.Leftover]) -> None:
        lines = []
        try:
            results = leftovers.trash(items)
            done = sum(error is None for _item, error in results)
            if done:
                lines.append(tr("data_trashed", count=done))
            for item, error in results:
                if isinstance(error, leftovers.StillInstalled):
                    lines.append(tr("data_skipped", name=item.id))
                elif error is not None:
                    lines.append(tr("data_trash_failed", name=item.id, error=str(error)))
        except Exception as e:  # noqa: BLE001
            lines.append(tr("cfg_flash_error", error=str(e)))
        GLib.idle_add(self._trash_finished, "\n".join(lines))

    def _trash_finished(self, message: str) -> bool:
        self.status_label.set_text(message)
        self._set_busy(False)
        self.refresh_async()
        return False
