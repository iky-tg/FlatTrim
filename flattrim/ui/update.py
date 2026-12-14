"""Onglet Mise à jour : vérification, sélection, mise à jour ciblée ou globale."""
from __future__ import annotations

import subprocess
import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from flattrim import flatpak  # noqa: E402


# CSS inline pour le badge rond (pas de fichier style.css dans le projet)
_BADGE_CSS = b"""
.update-badge {
    background-color: #e95420;
    color: white;
    border-radius: 9999px;
    min-width: 22px;
    min-height: 22px;
    padding: 0;
    font-weight: bold;
    font-size: 0.85em;
}
"""


class UpdatePanel(Gtk.Box):
    """Panneau de mise à jour des flatpaks avec sélection."""

    def __init__(self, on_count_changed=None) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._on_count_changed = on_count_changed
        self.set_margin_top(10)
        self.set_margin_bottom(10)
        self.set_margin_start(10)
        self.set_margin_end(10)

        self._updates: list[tuple[str, str, str]] = []  # (ref, v_local, v_remote)
        self._checks: list[Gtk.CheckButton] = []

        # En-tête
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)

        # Badge rond (nombre de MAJ dispo) — créé avant le titre pour être à gauche
        self.badge = Gtk.Label(label="")
        self.badge.get_style_context().add_class("update-badge")
        self.badge.set_valign(Gtk.Align.CENTER)
        self.badge.set_no_show_all(True)  # caché par défaut, show() explicite
        provider = Gtk.CssProvider()
        provider.load_from_data(_BADGE_CSS)
        self.badge.get_style_context().add_provider(
            provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        header.pack_start(self.badge, False, False, 0)

        title = Gtk.Label()
        title.set_markup("<b>Mise à jour des flatpaks</b>")
        title.set_xalign(0)
        header.pack_start(title, True, True, 0)

        self.check_btn = Gtk.Button(label="Vérifier les mises à jour")
        self.check_btn.connect("clicked", self._on_check_clicked)
        header.pack_end(self.check_btn, False, False, 0)

        self.update_all_btn = Gtk.Button(label="Tout mettre à jour")
        self.update_all_btn.get_style_context().add_class("suggested-action")
        self.update_all_btn.connect("clicked", self._on_update_all_clicked)
        header.pack_end(self.update_all_btn, False, False, 0)

        self.status_label = Gtk.Label(label="Prêt")
        self.status_label.set_xalign(0)
        header.pack_start(self.status_label, False, False, 0)

        self.pack_start(header, False, False, 0)

        # Liste des mises à jour disponibles
        self.frame_updates = Gtk.Frame(label="Mises à jour disponibles")
        box_updates = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box_updates.set_margin_top(6)
        box_updates.set_margin_bottom(6)
        box_updates.set_margin_start(6)
        box_updates.set_margin_end(6)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.add(self.listbox)
        box_updates.pack_start(scrolled, True, True, 0)

        # Barre de sélection
        sel_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.select_all_btn = Gtk.Button(label="Tout cocher")
        self.select_all_btn.connect("clicked", lambda _b: self._set_all(True))
        self.select_none_btn = Gtk.Button(label="Tout décocher")
        self.select_none_btn.connect("clicked", lambda _b: self._set_all(False))
        self.update_selected_btn = Gtk.Button(label="Mettre à jour la sélection")
        self.update_selected_btn.get_style_context().add_class("suggested-action")
        self.update_selected_btn.connect("clicked", self._on_update_selected_clicked)
        self.update_selected_btn.set_sensitive(False)
        sel_bar.pack_start(self.select_all_btn, False, False, 0)
        sel_bar.pack_start(self.select_none_btn, False, False, 0)
        sel_bar.pack_end(self.update_selected_btn, False, False, 0)
        box_updates.pack_start(sel_bar, False, False, 0)

        self.frame_updates.add(box_updates)
        self.pack_start(self.frame_updates, False, False, 0)

        # Journal
        log_frame = Gtk.Frame(label="Journal")
        self.log_view = Gtk.TextView()
        self.log_view.set_editable(False)
        self.log_view.set_monospace(True)
        self.log_buf = self.log_view.get_buffer()
        scrolled_log = Gtk.ScrolledWindow()
        scrolled_log.add(self.log_view)
        log_frame.add(scrolled_log)
        self.pack_start(log_frame, True, True, 0)

    # ------------------------------------------------------------------ public

    def refresh_async(self) -> None:
        """Appelé par app.py (ne fait rien ici, la vraie méthode est ci-dessous)."""
        pass

    def refresh_update_count(self) -> None:
        """Lance le comptage des MAJ en arrière-plan et met à jour le badge.
        Ne bloque jamais l'UI. Peut être appelé à volonté (ex : switch-page)."""
        self.badge.set_text("…")
        self.badge.show()
        threading.Thread(target=self._worker_count_updates, daemon=True).start()

    # --------------------------------------------------------------- internes

    def _worker_count_updates(self) -> None:
        try:
            count = flatpak.count_available_updates()
        except Exception as e:  # noqa: BLE001
            GLib.idle_add(self._log, f"Erreur comptage MAJ : {e}")
            count = 0
        GLib.idle_add(self._apply_badge, count)

    def _apply_badge(self, count: int) -> bool:
        if count <= 0:
            self.badge.hide()
        else:
            self.badge.set_text(str(count))
            self.badge.show()
        if self._on_count_changed is not None:
            try:
                self._on_count_changed(count)
            except Exception:  # noqa: BLE001
                pass
        return False  # GLib.idle_add : une seule exécution

    def _on_check_clicked(self, _btn: Gtk.Button | None) -> None:
        self.check_btn.set_sensitive(False)
        self.status_label.set_text("Vérification…")
        self._log("→ flatpak remote-ls --updates")
        threading.Thread(target=self._worker_check, daemon=True).start()

    def _worker_check(self) -> None:
        try:
            # Versions disponibles dans le dépôt
            proc = subprocess.run(
                ["flatpak", "remote-ls", "--updates", "--columns=ref,version"],
                capture_output=True, text=True,
                env={"LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"},
            )
            remote = {}
            for line in proc.stdout.splitlines():
                line = line.strip()
                if not line or line.startswith("Ref"):
                    continue
                parts = line.split("\t")
                if len(parts) >= 2:
                    remote[parts[0]] = parts[1]

            # Versions installées localement
            proc2 = subprocess.run(
                ["flatpak", "list", "--columns=ref,version"],
                capture_output=True, text=True,
                env={"LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"},
            )
            local = {}
            for line in proc2.stdout.splitlines():
                line = line.strip()
                if not line or line.startswith("Ref"):
                    continue
                parts = line.split("\t")
                if len(parts) >= 2:
                    ref = parts[0]
                    if ref.startswith("app/"):
                        ref = ref[4:]
                    elif ref.startswith("runtime/"):
                        ref = ref[8:]
                    local[ref] = parts[1]

            updates = []
            for ref, v_remote in remote.items():
                key = ref[4:] if ref.startswith("app/") else (ref[8:] if ref.startswith("runtime/") else ref)
                updates.append((ref, local.get(key, "?"), v_remote))
            GLib.idle_add(self._render_updates, updates)
            # Mettre à jour aussi le badge (cohérence avec la liste)
            GLib.idle_add(self._apply_badge, len(updates))
        except Exception as e:  # noqa: BLE001
            GLib.idle_add(self._log, f"Erreur : {e}")
            GLib.idle_add(self.check_btn.set_sensitive, True)

    def _render_updates(self, updates: list[tuple[str, str, str]]) -> bool:
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        self._checks.clear()
        self._updates = updates

        if not updates:
            row = Gtk.ListBoxRow()
            lbl = Gtk.Label(label="Aucune mise à jour disponible.")
            lbl.set_margin_top(12)
            lbl.set_margin_bottom(12)
            row.add(lbl)
            self.listbox.add(row)
            self.status_label.set_text("À jour")
        else:
            for ref, v_local, v_remote in updates:
                row = Gtk.ListBoxRow()
                hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                check = Gtk.CheckButton()
                check.set_active(True)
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
            self.status_label.set_text(f"{len(updates)} mise(s) à jour disponible(s)")

        self.listbox.show_all()
        self.check_btn.set_sensitive(True)
        self._update_selection_state()
        return False

    def _update_selection_state(self) -> None:
        count = sum(1 for c in self._checks if c.get_active())
        self.update_selected_btn.set_sensitive(count > 0)

    def _set_all(self, active: bool) -> None:
        for c in self._checks:
            c.set_active(active)

    def _selected_refs(self) -> list[str]:
        return [
            self._updates[i][0]
            for i, c in enumerate(self._checks)
            if c.get_active()
        ]

    def _on_update_selected_clicked(self, _btn: Gtk.Button) -> None:
        refs = self._selected_refs()
        if not refs:
            return
        self._log("")
        self._log(f"→ flatpak update -y {' '.join(refs)}")
        self._run_update(["flatpak", "update", "-y", "--noninteractive", *refs])

    def _on_update_all_clicked(self, _btn: Gtk.Button) -> None:
        self._log("")
        self._log("→ flatpak update -y --noninteractive")
        self._run_update(["flatpak", "update", "-y", "--noninteractive"])

    def _run_update(self, cmd: list[str]) -> None:
        self.check_btn.set_sensitive(False)
        self.update_all_btn.set_sensitive(False)
        self.update_selected_btn.set_sensitive(False)
        self.status_label.set_text("Mise à jour en cours…")
        threading.Thread(target=self._worker_run_update, args=(cmd,), daemon=True).start()

    def _worker_run_update(self, cmd: list[str]) -> None:
        proc = subprocess.Popen(
            cmd,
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
        rc = proc.wait()
        if rc == 0:
            GLib.idle_add(self._log, "✓ Mise à jour terminée.")
            GLib.idle_add(self.status_label.set_text, "À jour")
        else:
            GLib.idle_add(self._log, f"✗ Échec (code {rc})")
            GLib.idle_add(self.status_label.set_text, f"Erreur (code {rc})")
        GLib.idle_add(self.check_btn.set_sensitive, True)
        GLib.idle_add(self.update_all_btn.set_sensitive, True)
        GLib.idle_add(self._update_selection_state)
        GLib.idle_add(self._on_check_clicked, None)

    def _log(self, msg: str) -> None:
        end = self.log_buf.get_end_iter()
        self.log_buf.insert(end, msg + "\n")
        mark = self.log_buf.create_mark(None, self.log_buf.get_end_iter(), False)
        self.log_view.scroll_mark_onscreen(mark)
