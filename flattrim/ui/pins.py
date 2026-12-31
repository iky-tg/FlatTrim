"""Onglet Épinglages : protection des runtimes contre la purge et les MAJ."""
from __future__ import annotations

import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

from flattrim import flatpak, notes  # noqa: E402
from flattrim.ui.widgets import SearchEntry, filter_listbox, make_log_view, summarize_apps
from flattrim.i18n import tr

# Choix du menu : (protection, texte, action, message du journal)
_LEVELS = (
    ("", "pins_level_none", flatpak.unprotect, "pins_log_unpinned"),
    ("purge", "pins_level_purge", flatpak.allow_updates, "pins_log_purge"),
    ("full", "pins_level_full", flatpak.protect, "pins_log_full"),
)
# Rappel affiché sur la ligne d'un runtime protégé
_STATE_LABELS = {"purge": "pins_purge_only", "full": "pins_level_full",
                 "mask": "pins_mask_only"}


class PinsPanel(Gtk.Box):
    """Panneau dédié à l'épinglage des runtimes."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_margin_top(10)
        self.set_margin_bottom(10)
        self.set_margin_start(10)
        self.set_margin_end(10)

        # En-tête
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        title = Gtk.Label()
        title.set_markup(f"<b>{tr('pins_title')}</b>")
        title.set_xalign(0)
        self.refresh_btn = Gtk.Button(label=tr("pins_refresh"))
        self.refresh_btn.connect("clicked", lambda _b: self.refresh_async())
        header.pack_start(title, True, True, 0)
        header.pack_end(self.refresh_btn, False, False, 0)
        self.pack_start(header, False, False, 0)

        # Explication
        explanation = Gtk.Label()
        explanation.set_markup(
            f"<small><i>{tr('pins_explanation')}</i></small>"
        )
        explanation.set_xalign(0)
        explanation.set_line_wrap(True)
        self.pack_start(explanation, False, False, 0)

        # Résumé des runtimes épinglés qui semblent inutilisés (masqué sinon)
        self.unused_label = Gtk.Label()
        self.unused_label.set_xalign(0)
        self.unused_label.set_line_wrap(True)
        self.unused_label.set_no_show_all(True)
        self.pack_start(self.unused_label, False, False, 0)

        # (runtime, protection, étiquette « Utilisé par ») de chaque ligne
        self._usage_rows: list[tuple[flatpak.Ref, str, Gtk.Label]] = []

        self.note_popover: Gtk.Popover | None = None  # dernière saisie ouverte

        self.search = SearchEntry(lambda: self.listbox.invalidate_filter())
        self.pack_start(self.search, False, False, 0)

        # Liste des runtimes avec bouton de protection
        frame = Gtk.Frame(label=tr("pins_frame_title"))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_margin_top(6)
        box.set_margin_bottom(6)
        box.set_margin_start(6)
        box.set_margin_end(6)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        filter_listbox(self.listbox, self.search)
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.add(self.listbox)
        box.pack_start(scrolled, True, True, 0)

        frame.add(box)
        self.pack_start(frame, True, True, 0)

        # Journal compact
        log_frame, self.log_view, self.log_buf = make_log_view(min_height=100)
        self.pack_start(log_frame, False, False, 0)

    # ------------------------------------------------------------------ public

    def refresh_async(self) -> None:
        self.refresh_btn.set_sensitive(False)
        threading.Thread(target=self._worker_refresh, daemon=True).start()

    # --------------------------------------------------------------- internes

    def _worker_refresh(self) -> None:
        try:
            all_runtimes = flatpak.list_all()
            runtimes = [r for r in all_runtimes if r.kind == "runtime"]
            protection = flatpak.list_protection(runtimes)
            GLib.idle_add(self._render, protection, runtimes)
        except Exception as e:  # noqa: BLE001
            GLib.idle_add(self._log, tr("cfg_flash_error", error=str(e)))
            GLib.idle_add(self.refresh_btn.set_sensitive, True)
            return
        # Plus lent (flatpak est interrogé pour chaque application et chaque
        # runtime utilisé) : complète la liste déjà affichée.
        try:
            usage = flatpak.list_usage(runtimes)
        except Exception as e:  # noqa: BLE001
            GLib.idle_add(self._log, tr("cfg_flash_error", error=str(e)))
            usage = None
        GLib.idle_add(self._show_usage, usage)

    def _show_usage(self, usage: dict[str, list[str]] | None) -> bool:
        """Complète chaque ligne avec les applications qui utilisent le runtime.
        `usage` vaut None si la recherche a échoué."""
        unused: list[flatpak.Ref] = []
        for rt, state, lbl in self._usage_rows:
            if usage is None or rt.ref not in usage:
                lbl.set_text("")
                continue
            apps = usage[rt.ref]
            if apps:
                if len(apps) > 3:
                    lbl.set_tooltip_text("\n".join(apps))
                lbl.set_text(tr("pins_used_by", apps=summarize_apps(apps)))
            elif flatpak.is_dev_tool(rt):
                lbl.set_text(tr("pins_dev_tool"))
            elif flatpak.is_unused_pin(rt, state, apps):
                unused.append(rt)
                lbl.set_markup(
                    f"<b>{GLib.markup_escape_text(tr('pins_seems_unused'))}</b>")
            else:
                lbl.set_text(tr("pins_no_app"))
        if unused:
            size = flatpak.human_size(sum(rt.size for rt in unused))
            self.unused_label.set_text(
                tr("pins_unused_summary", count=len(unused), size=size))
        self.unused_label.set_visible(bool(unused))
        return False

    def _render(self, protection: dict[tuple[str, str], str], runtimes: list[flatpak.Ref]) -> bool:
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        self._usage_rows.clear()
        try:
            saved_notes = notes.load()
        except OSError as e:
            saved_notes = {}
            self._log(tr("cfg_flash_error", error=str(e)))

        if not runtimes:
            row = Gtk.ListBoxRow()
            lbl = Gtk.Label(label=tr("pins_no_runtimes"))
            row.add(lbl)
            self.listbox.add(row)
        else:
            for rt in runtimes:
                row = Gtk.ListBoxRow()
                row.search_name = rt.ref
                hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

                state = protection.get((rt.ref, rt.installation), "")
                is_pinned = state in ("purge", "full")
                button = self._make_level_button(rt, state, is_pinned)

                lbl = Gtk.Label()
                lbl.set_markup(f"<tt>{GLib.markup_escape_text(rt.ref)}</tt>")
                lbl.set_xalign(0)

                size_lbl = Gtk.Label()
                size_lbl.set_markup(
                    f"<small>{GLib.markup_escape_text(flatpak.human_size(rt.size))}</small>"
                )
                size_lbl.set_xalign(1)

                hbox.pack_start(button, False, False, 0)
                usage_lbl = Gtk.Label(label=tr("pins_usage_searching"))
                usage_lbl.set_xalign(0)
                usage_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                usage_lbl.get_style_context().add_class("dim-label")
                self._usage_rows.append((rt, state, usage_lbl))

                names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                names.pack_start(lbl, False, False, 0)
                names.pack_start(usage_lbl, False, False, 0)

                hbox.pack_start(names, True, True, 0)
                hbox.pack_end(size_lbl, False, False, 0)
                if is_pinned:
                    note_btn, note_lbl = self._make_note(
                        row, rt, saved_notes.get(notes.key(rt), ""))
                    names.pack_start(note_lbl, False, False, 0)
                    hbox.pack_end(note_btn, False, False, 0)
                if state:
                    note = Gtk.Label()
                    note.set_markup(
                        f"<small><i>{GLib.markup_escape_text(tr(_STATE_LABELS[state]))}</i></small>"
                    )
                    hbox.pack_end(note, False, False, 0)
                row.add(hbox)
                self.listbox.add(row)

        self.listbox.show_all()
        self.refresh_btn.set_sensitive(True)
        return False

    def _make_note(self, row: Gtk.ListBoxRow, rt: flatpak.Ref,
                   text: str) -> tuple[Gtk.Button, Gtk.Label]:
        """Bouton et étiquette de la note d'un runtime protégé."""
        button = Gtk.Button()
        button.set_valign(Gtk.Align.CENTER)
        label = Gtk.Label()
        label.set_xalign(0)
        label.set_line_wrap(True)
        label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        label.set_no_show_all(True)

        def show(note: str) -> None:
            label.set_text(f"📝 {note}")
            label.set_visible(bool(note))
            button.note = note
            button.set_label(tr("pins_note_edit" if note else "pins_note_add"))
            # La recherche porte aussi sur la note
            row.search_name = f"{rt.ref} {note}"
            row.changed()

        show(text)
        button.set_tooltip_text(tr("pins_note_tooltip"))
        button.connect("clicked", self._on_edit_note, rt, show)
        return button, label

    def _on_edit_note(self, button: Gtk.Button, rt: flatpak.Ref, show) -> None:
        """Ouvre la saisie de la note. Entrée enregistre, Échap abandonne."""
        popover = self.note_popover = Gtk.Popover(relative_to=button)
        entry = Gtk.Entry(text=button.note, width_chars=36, max_length=200)
        entry.set_placeholder_text(tr("pins_note_placeholder"))
        save_btn = Gtk.Button(label=tr("pins_note_save"))

        def on_save(_widget) -> None:
            try:
                show(notes.save(rt, entry.get_text()))
            except OSError as e:
                self._log(tr("cfg_flash_error", error=str(e)))
                return
            popover.popdown()

        entry.connect("activate", on_save)
        save_btn.connect("clicked", on_save)
        popover.connect("closed", lambda p: GLib.idle_add(p.destroy))
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6, border_width=8)
        box.pack_start(entry, True, True, 0)
        box.pack_start(save_btn, False, False, 0)
        box.show_all()
        popover.add(box)
        popover.popup()
        entry.grab_focus()

    def _make_level_button(self, rt: flatpak.Ref, state: str,
                           is_pinned: bool) -> Gtk.ToggleButton:
        """Bouton enfoncé si le runtime est épinglé, qui ouvre le menu des niveaux."""
        button = Gtk.ToggleButton(active=is_pinned)
        button.set_label(tr("pins_btn_pinned" if is_pinned else "pins_btn_pin"))
        button.set_tooltip_text(tr("pins_tooltip_level"))
        menu = Gtk.Menu()
        menu.attach_to_widget(button, None)
        for level, text, _action, _message in _LEVELS:
            item = Gtk.CheckMenuItem(label=tr(text), draw_as_radio=True,
                                     active=level == state)
            item.connect("activate", self._on_level_chosen, rt, state, level)
            menu.append(item)
        menu.show_all()

        def on_toggled(_button) -> None:
            # Le clic n'a encore rien changé : seul le menu le fera.
            button.handler_block(handler)
            button.set_active(is_pinned)
            button.handler_unblock(handler)
            menu.popup_at_widget(button, Gdk.Gravity.SOUTH_WEST,
                                 Gdk.Gravity.NORTH_WEST, None)

        handler = button.connect("toggled", on_toggled)
        button.menu = menu
        return button

    def _on_level_chosen(self, _item: Gtk.CheckMenuItem, rt: flatpak.Ref,
                         state: str, level: str) -> None:
        if level == state:
            return
        action, message = next(entry[2:] for entry in _LEVELS if entry[0] == level)
        try:
            action(rt)
            self._log(tr(message, ref=rt.ref))
        except flatpak.AuthCancelled:
            self._log(tr("pins_log_cancel"))
        except Exception as e:  # noqa: BLE001
            self._log(tr("cfg_flash_error", error=str(e)))
        # Même après une erreur : une partie du changement a pu être faite.
        self.refresh_async()

    def _log(self, msg: str) -> None:
        end = self.log_buf.get_end_iter()
        self.log_buf.insert(end, msg + "\n")
        mark = self.log_buf.create_mark(None, self.log_buf.get_end_iter(), False)
        self.log_view.scroll_mark_onscreen(mark)
