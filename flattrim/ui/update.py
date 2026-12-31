"""Onglet Mise à jour : vérification, sélection, mise à jour ciblée ou globale."""
from __future__ import annotations

import subprocess
import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from flattrim import config, flatpak, notify, updater  # noqa: E402
from flattrim.ui.widgets import SearchEntry, filter_listbox, make_log_view  # noqa: E402
from flattrim.i18n import tr  # noqa: E402


class UpdatePanel(Gtk.Box):
    """Panneau de mise à jour des flatpaks avec sélection."""

    def __init__(self, on_count_changed=None) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._on_count_changed = on_count_changed
        self.set_margin_top(10)
        self.set_margin_bottom(10)
        self.set_margin_start(10)
        self.set_margin_end(10)

        self._updates: list[tuple[str, str, str]] = []
        self._checks: list[Gtk.CheckButton] = []
        self._notifier: notify.Notifier | None = None
        self._busy = False  # vérification ou mise à jour en cours

        # En-tête
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        title = Gtk.Label()
        title.set_markup(f"<b>{tr('upd_title')}</b>")
        title.set_xalign(0)
        header.pack_start(title, True, True, 0)

        self.check_btn = Gtk.Button(label=tr("upd_check"))
        self.check_btn.connect("clicked", self._on_check_clicked)
        header.pack_end(self.check_btn, False, False, 0)

        self.refresh_meta_btn = Gtk.Button(label=tr("upd_refresh_meta"))
        self.refresh_meta_btn.connect("clicked", self._on_refresh_meta_clicked)
        header.pack_end(self.refresh_meta_btn, False, False, 0)

        self.update_all_btn = Gtk.Button(label=tr("upd_update_all"))
        self.update_all_btn.get_style_context().add_class("suggested-action")
        self.update_all_btn.connect("clicked", self._on_update_all_clicked)
        header.pack_end(self.update_all_btn, False, False, 0)

        self.status_label = Gtk.Label(label=tr("upd_status_ready"))
        self.status_label.set_xalign(0)
        header.pack_start(self.status_label, False, False, 0)

        self.pack_start(header, False, False, 0)

        self.search = SearchEntry(self._on_search_changed)
        self.pack_start(self.search, False, False, 0)

        # Liste des mises à jour disponibles (prend tout l'espace)
        self.frame_updates = Gtk.Frame(label=tr("upd_frame_title"))
        box_updates = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box_updates.set_margin_top(6)
        box_updates.set_margin_bottom(6)
        box_updates.set_margin_start(6)
        box_updates.set_margin_end(6)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        filter_listbox(self.listbox, self.search)
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.add(self.listbox)
        box_updates.pack_start(scrolled, True, True, 0)

        self.frame_updates.add(box_updates)
        self.pack_start(self.frame_updates, True, True, 0)

        # Barre de sélection (placée au-dessus du journal, comme dans Purge)
        sel_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.select_all_btn = Gtk.Button(label=tr("upd_select_all"))
        self.select_all_btn.connect("clicked", lambda _b: self._set_all(True))
        self.select_none_btn = Gtk.Button(label=tr("upd_select_none"))
        self.select_none_btn.connect("clicked", lambda _b: self._set_all(False))
        self.update_selected_btn = Gtk.Button(label=tr("upd_update_selected"))
        self.update_selected_btn.get_style_context().add_class("suggested-action")
        self.update_selected_btn.connect("clicked", self._on_update_selected_clicked)
        self.update_selected_btn.set_sensitive(False)
        sel_bar.pack_start(self.select_all_btn, False, False, 0)
        sel_bar.pack_start(self.select_none_btn, False, False, 0)
        sel_bar.pack_end(self.update_selected_btn, False, False, 0)
        self.pack_start(sel_bar, False, False, 0)

        # Journal (même hauteur que dans Purge)
        log_frame, self.log_view, self.log_buf = make_log_view(min_height=100)
        self.pack_start(log_frame, False, False, 0)

    # ------------------------------------------------------------------ public

    def refresh_async(self) -> None:
        """Lance la vérification au démarrage (appelé par app.py)."""
        self.refresh_update_count()

    def refresh_update_count(self) -> None:
        """Vérifie les MAJ et notifie app.py du nombre trouvé."""
        self._on_check_clicked(None)

    # --------------------------------------------------------------- internes

    def _set_busy(self, busy: bool) -> None:
        """Bloque les actions pendant une opération, pour n'en lancer qu'une."""
        self._busy = busy
        for btn in (self.check_btn, self.refresh_meta_btn, self.update_all_btn):
            btn.set_sensitive(not busy)
        self._update_selection_state()

    def _on_refresh_meta_clicked(self, _btn) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self.status_label.set_text(tr("upd_status_checking"))
        self._log(tr("upd_log_appstream"))
        threading.Thread(target=self._worker_refresh_meta, daemon=True).start()

    def _worker_refresh_meta(self) -> None:
        try:
            proc = subprocess.Popen(
                ["flatpak", "update", "--appstream"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                env=flatpak.ENV,
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                line = line.rstrip("\n")
                if line:
                    GLib.idle_add(self._log, line)
            proc.wait()
        except Exception as e:  # noqa: BLE001
            GLib.idle_add(self._log, tr("cfg_flash_error", error=str(e)))
        # Relancer la vérification des MAJ après le refresh
        GLib.idle_add(self._operation_finished)

    def _operation_finished(self) -> bool:
        """Libère les boutons, puis revérifie les mises à jour."""
        self._set_busy(False)
        self._on_check_clicked(None)
        return False

    def _on_check_clicked(self, _btn) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self.status_label.set_text(tr("upd_status_checking"))
        self._log(tr("upd_log_remote_ls"))
        threading.Thread(target=self._worker_check, daemon=True).start()

    def _worker_check(self) -> None:
        try:
            updates, error = flatpak.list_updates()
        except Exception as e:  # noqa: BLE001
            updates, error = [], str(e) or type(e).__name__
        if error:
            GLib.idle_add(self._log, tr("cfg_flash_error", error=error))
        if error and not updates:
            GLib.idle_add(self._check_failed)
        else:
            GLib.idle_add(self._render_updates, updates)

    def _check_failed(self) -> bool:
        """Vérification impossible : garder la liste, ne pas afficher « À jour »."""
        self.status_label.set_text(tr("upd_status_check_failed"))
        self._set_busy(False)
        return False

    def _render_updates(self, updates: list[tuple[str, str, str]]) -> bool:
        # Garder le choix de l'utilisateur quand la liste est rechargée
        unchecked = {u[0] for u, c in zip(self._updates, self._checks)
                     if not c.get_active()}
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        self._checks.clear()
        self._updates = updates

        if not updates:
            row = Gtk.ListBoxRow()
            lbl = Gtk.Label(label=tr("upd_no_updates"))
            lbl.set_margin_top(12)
            lbl.set_margin_bottom(12)
            row.add(lbl)
            self.listbox.add(row)
            self.status_label.set_text(tr("upd_status_up_to_date"))
        else:
            for ref, v_local, v_remote in updates:
                row = Gtk.ListBoxRow()
                row.search_name = ref
                hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                check = Gtk.CheckButton()
                check.set_active(ref not in unchecked)
                check.connect("toggled", lambda _c: self._update_selection_state())
                self._checks.append(check)

                lbl = Gtk.Label()
                lbl.set_markup(f"<tt>{GLib.markup_escape_text(ref)}</tt>")
                lbl.set_xalign(0)

                ver_lbl = Gtk.Label()
                ver_lbl.set_markup(
                    f"<small>{GLib.markup_escape_text(v_local)} → {GLib.markup_escape_text(v_remote)}</small>"
                )
                ver_lbl.set_xalign(1)

                hbox.pack_start(check, False, False, 0)
                hbox.pack_start(lbl, True, True, 0)
                hbox.pack_end(ver_lbl, False, False, 0)
                row.add(hbox)
                self.listbox.add(row)
            self.status_label.set_text(tr("upd_status_available", count=len(updates)))

        self.listbox.show_all()
        self._set_busy(False)
        if self._on_count_changed is not None:
            try:
                self._on_count_changed(len(updates))
            except Exception:  # noqa: BLE001
                pass
        return False

    def _on_search_changed(self) -> None:
        self.listbox.invalidate_filter()
        self._update_selection_state()

    def _update_selection_state(self) -> None:
        self.update_selected_btn.set_sensitive(
            bool(self._selected_refs()) and not self._busy)

    def _set_all(self, active: bool) -> None:
        for (ref, *_versions), check in zip(self._updates, self._checks):
            if self.search.matches(ref):
                check.set_active(active)

    def _selected_refs(self) -> list[str]:
        """Lignes cochées et visibles : ne pas toucher à une ligne masquée."""
        return [
            ref
            for (ref, *_versions), check in zip(self._updates, self._checks)
            if check.get_active() and self.search.matches(ref)
        ]

    def _on_update_selected_clicked(self, _btn: Gtk.Button) -> None:
        refs = self._selected_refs()
        if not refs:
            return
        self._log("")
        self._log(tr("upd_log_update_cmd", refs=" ".join(refs)))
        self._run_update(updater.command(refs))

    def _on_update_all_clicked(self, _btn: Gtk.Button) -> None:
        self._log("")
        self._log(tr("upd_log_update_all_cmd"))
        self._run_update(updater.command())

    def _run_update(self, cmd: list[str]) -> None:
        self._set_busy(True)
        self.status_label.set_text(tr("upd_status_updating"))
        threading.Thread(target=self._worker_run_update, args=(cmd,), daemon=True).start()

    def _worker_run_update(self, cmd: list[str]) -> None:
        result = updater.run(cmd, lambda line: GLib.idle_add(self._log, line))
        GLib.idle_add(self._update_finished, result)

    def _update_finished(self, result: updater.Result) -> bool:
        self._log(tr("upd_log_failed", error=result.error) if result.error
                  else tr("upd_log_done"))
        try:
            self._notify_result(result)
        except Exception as e:  # noqa: BLE001
            self._log(tr("cfg_flash_error", error=str(e)))
        return self._operation_finished()

    def _notify_result(self, result: updater.Result) -> None:
        """Prévient seulement si l'utilisateur est passé à une autre fenêtre."""
        window = self.get_toplevel()
        if isinstance(window, Gtk.Window) and window.is_active():
            return
        message = notify.update_message(result)
        if message is None or not config.load().notifications.update_result:
            return
        if self._notifier is None:  # gardé : il reçoit le clic
            self._notifier = notify.Notifier()
        self._notifier.send(message)

    def _log(self, msg: str) -> None:
        end = self.log_buf.get_end_iter()
        self.log_buf.insert(end, msg + "\n")
        mark = self.log_buf.create_mark(None, self.log_buf.get_end_iter(), False)
        self.log_view.scroll_mark_onscreen(mark)
