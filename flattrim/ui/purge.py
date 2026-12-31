"""Onglet Purge : orphelins détectés, sélection, suppression."""
from __future__ import annotations

import subprocess
import threading
from datetime import datetime

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from flattrim import config, distro, flatpak, history  # noqa: E402
from flattrim.i18n import tr  # noqa: E402
from flattrim.ui.widgets import SearchEntry, filter_listbox, make_log_view


class PurgePanel(Gtk.Box):
    """Panneau de purge sélective des orphelins."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_margin_top(10)
        self.set_margin_bottom(10)
        self.set_margin_start(10)
        self.set_margin_end(10)

        self._orphans: list[flatpak.Ref] = []
        self._checks: list[Gtk.CheckButton] = []
        self._purging = False  # une purge à la fois, même si le filtre change

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        title = Gtk.Label()
        title.set_markup(f"<b>{tr('purge_title')}</b>")
        title.set_xalign(0)
        self.refresh_btn = Gtk.Button(label=tr("dash_refresh"))
        self.refresh_btn.connect("clicked", lambda _b: self.refresh_async())
        header.pack_start(title, True, True, 0)
        header.pack_end(self.refresh_btn, False, False, 0)
        self.pack_start(header, False, False, 0)

        explanation = Gtk.Label()
        explanation.set_markup(
            f"<small><i>{tr('purge_explanation')}</i></small>"
        )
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

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.total_label = Gtk.Label(label=tr("purge_selection", count=0, size="—"))
        self.select_all_btn = Gtk.Button(label=tr("purge_select_all"))
        self.select_all_btn.connect("clicked", lambda _b: self._set_all(True))
        self.select_none_btn = Gtk.Button(label=tr("purge_select_none"))
        self.select_none_btn.connect("clicked", lambda _b: self._set_all(False))
        self.purge_btn = Gtk.Button(label=tr("purge_button"))
        self.purge_btn.get_style_context().add_class("destructive-action")
        self.purge_btn.connect("clicked", self._on_purge_clicked)
        footer.pack_start(self.total_label, True, True, 0)
        footer.pack_end(self.purge_btn, False, False, 0)
        footer.pack_end(self.select_none_btn, False, False, 0)
        footer.pack_end(self.select_all_btn, False, False, 0)
        self.pack_start(footer, False, False, 0)

        # Suppressions récentes, repliées par défaut
        self.removals_expander = Gtk.Expander(label=tr("purge_removals_title"))
        removals_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        removals_box.set_margin_top(6)
        self.removals_hint = Gtk.Label()
        self.removals_hint.set_xalign(0)
        self.removals_hint.set_line_wrap(True)
        self._update_removals_hint()
        removals_box.pack_start(self.removals_hint, False, False, 0)
        self.removals_label = Gtk.Label()
        self.removals_label.set_xalign(0)
        self.removals_label.set_yalign(0)
        self.removals_label.set_selectable(True)
        removals_scrolled = Gtk.ScrolledWindow()
        removals_scrolled.set_min_content_height(110)
        removals_scrolled.add(self.removals_label)
        removals_box.pack_start(removals_scrolled, True, True, 0)
        self.removals_expander.add(removals_box)
        self.pack_start(self.removals_expander, False, False, 0)

        log_frame, self.log_view, self.log_buf = make_log_view(min_height=100)
        self.pack_start(log_frame, False, False, 0)

    def refresh_async(self) -> None:
        self.refresh_btn.set_sensitive(False)
        threading.Thread(target=self._worker_refresh, daemon=True).start()

    def _worker_refresh(self) -> None:
        try:
            usage = flatpak.find_orphans(config.load().purge.keep_dev_tools)
            GLib.idle_add(self._render, usage)
        except Exception as e:  # noqa: BLE001
            GLib.idle_add(self._log, tr("cfg_flash_error", error=str(e)))
            GLib.idle_add(self.refresh_btn.set_sensitive, True)
        try:
            events, error = history.refresh()
        except Exception as e:  # noqa: BLE001
            events, error = [], str(e)
        removals, oldest = history.recent_removals(events)
        if error and not events:
            removals = None  # journal système illisible ou absent
        GLib.idle_add(self._show_removals, removals, oldest)

    def _update_removals_hint(self) -> None:
        hint = tr("purge_removals_hint")
        schedule = distro.mint_purge_active()
        if schedule:
            hint += " " + tr(f"purge_removals_mint_{schedule}") + " " + tr("purge_removals_pin")
        self.removals_hint.set_markup(f"<small><i>{GLib.markup_escape_text(hint)}</i></small>")

    def _show_removals(self, removals: list | None, oldest: datetime | None = None) -> bool:
        self._update_removals_hint()  # les réglages de Mint ont pu changer
        if removals is None:
            title, text = tr("purge_removals_title"), tr("purge_removals_unavailable")
        else:
            title = f"{tr('purge_removals_title')} ({len(removals)})"
            text = "\n".join(
                f"{when.strftime(tr('purge_removals_date'))}   {ref}"
                for when, ref in removals) or tr("purge_removals_none")
            if oldest is not None:
                text += "\n\n" + tr("purge_removals_since",
                                    date=oldest.strftime(tr("purge_removals_date")))
        self.removals_expander.set_label(title)
        self.removals_label.set_text(text)
        return False

    def _render(self, usage: flatpak.Usage) -> bool:
        # Garder le choix de l'utilisateur quand la liste est rechargée
        unchecked = {(o.ref, o.installation)
                     for o, c in zip(self._orphans, self._checks) if not c.get_active()}
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        self._checks.clear()
        self._orphans = list(usage.orphans)

        if not self._orphans:
            row = Gtk.ListBoxRow()
            lbl = Gtk.Label(label=tr("purge_no_orphans"))
            lbl.set_margin_top(12)
            lbl.set_margin_bottom(12)
            row.add(lbl)
            self.listbox.add(row)
        else:
            for orphan in self._orphans:
                row = Gtk.ListBoxRow()
                row.search_name = orphan.ref
                hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                check = Gtk.CheckButton()
                check.set_active((orphan.ref, orphan.installation) not in unchecked)
                check.connect("toggled", lambda _c: self._update_total())
                self._checks.append(check)

                lbl = Gtk.Label()
                lbl.set_markup(
                    f"<tt>{GLib.markup_escape_text(orphan.ref)}</tt>"
                    f"  —  {GLib.markup_escape_text(flatpak.human_size(orphan.size))}"
                )
                lbl.set_xalign(0)

                hbox.pack_start(check, False, False, 0)
                hbox.pack_start(lbl, True, True, 0)
                row.add(hbox)
                self.listbox.add(row)

        self.listbox.show_all()
        self.refresh_btn.set_sensitive(True)
        self._update_total()
        return False

    def _update_total(self) -> None:
        refs = self._selected_refs()
        total = sum(orphan.size for orphan in refs)
        self.total_label.set_text(
            tr("purge_selection", count=len(refs), size=flatpak.human_size(total))
        )
        self.purge_btn.set_sensitive(bool(refs) and not self._purging)

    def _on_search_changed(self) -> None:
        self.listbox.invalidate_filter()
        self._update_total()

    def _set_all(self, active: bool) -> None:
        for check, orphan in zip(self._checks, self._orphans):
            if self.search.matches(orphan.ref):
                check.set_active(active)

    def _selected_refs(self) -> list[flatpak.Ref]:
        """Lignes cochées et visibles : ne jamais supprimer une ligne masquée."""
        return [
            orphan
            for check, orphan in zip(self._checks, self._orphans)
            if check.get_active() and self.search.matches(orphan.ref)
        ]

    def _on_purge_clicked(self, _btn: Gtk.Button) -> None:
        refs = self._selected_refs()
        if not refs:
            return

        dialog = Gtk.MessageDialog(
            transient_for=self.get_toplevel(),
            modal=True,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text=tr("purge_confirm_title"),
        )
        dialog.format_secondary_text(tr("purge_confirm_text", count=len(refs)))
        response = dialog.run()
        dialog.destroy()
        if response != Gtk.ResponseType.OK:
            return

        self._purging = True
        self.purge_btn.set_sensitive(False)
        self.refresh_btn.set_sensitive(False)
        self._log("")
        self._log(tr("purge_log_start", count=len(refs)))
        threading.Thread(target=self._worker_purge, args=(refs,), daemon=True).start()

    def _worker_purge(self, refs: list[flatpak.Ref]) -> None:
        try:
            ok = self._purge(refs)
        except Exception as e:  # noqa: BLE001
            GLib.idle_add(self._log, tr("cfg_flash_error", error=str(e)))
            ok = False
        GLib.idle_add(self._log, tr("purge_log_done" if ok else "purge_log_failed"))
        GLib.idle_add(self._purge_finished)

    def _purge_finished(self) -> bool:
        self._purging = False
        self._update_total()
        self.refresh_async()
        return False

    def _purge(self, refs: list[flatpak.Ref]) -> bool:
        """Supprime uniquement `refs`. Retourne False si une commande échoue."""
        # La liste affichée peut dater : ne garder que ce qui est encore orphelin.
        current = flatpak.find_orphans(config.load().purge.keep_dev_tools).orphans
        still_unused = [r for r in refs if r in current]
        for r in refs:
            if r not in still_unused:
                GLib.idle_add(self._log, tr("purge_log_skipped", ref=r.ref))
        ok = True
        for cmd in flatpak.uninstall_commands(still_unused):
            GLib.idle_add(self._log, "→ " + " ".join(cmd))
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                env={"LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"},
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                line = line.rstrip("\n")
                if line:
                    GLib.idle_add(self._log, line)
            ok = proc.wait() == 0 and ok
        return ok

    def _log(self, msg: str) -> None:
        end = self.log_buf.get_end_iter()
        self.log_buf.insert(end, msg + "\n")
        mark = self.log_buf.create_mark(None, self.log_buf.get_end_iter(), False)
        self.log_view.scroll_mark_onscreen(mark)
