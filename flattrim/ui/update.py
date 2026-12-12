"""Onglet Mise à jour : bouton « Tout mettre à jour » + log temps réel."""
from __future__ import annotations

import subprocess
import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402


class UpdatePanel(Gtk.Box):
    """Panneau de mise à jour des flatpaks."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_margin_top(10)
        self.set_margin_bottom(10)
        self.set_margin_start(10)
        self.set_margin_end(10)

        # En-tête
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        title = Gtk.Label()
        title.set_markup("<b>Mise à jour des flatpaks</b>")
        title.set_xalign(0)
        header.pack_start(title, True, True, 0)

        self.update_btn = Gtk.Button(label="Tout mettre à jour")
        self.update_btn.get_style_context().add_class("suggested-action")
        self.update_btn.connect("clicked", self._on_update_clicked)
        header.pack_end(self.update_btn, False, False, 0)

        self.status_label = Gtk.Label(label="Prêt")
        self.status_label.set_xalign(0)
        header.pack_start(self.status_label, False, False, 0)

        self.pack_start(header, False, False, 0)

        # Log
        log_frame = Gtk.Frame(label="Journal")
        self.log_view = Gtk.TextView()
        self.log_view.set_editable(False)
        self.log_view.set_monospace(True)
        self.log_buf = self.log_view.get_buffer()
        scrolled = Gtk.ScrolledWindow()
        scrolled.add(self.log_view)
        log_frame.add(scrolled)
        self.pack_start(log_frame, True, True, 0)

    def _on_update_clicked(self, _btn: Gtk.Button) -> None:
        self.update_btn.set_sensitive(False)
        self.status_label.set_text("Mise à jour en cours…")
        self.log_buf.set_text("")

        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self) -> None:
        GLib.idle_add(self._log, "→ flatpak update -y --noninteractive")
        proc = subprocess.Popen(
            ["flatpak", "update", "-y", "--noninteractive"],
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
        GLib.idle_add(self.update_btn.set_sensitive, True)

    def _log(self, msg: str) -> None:
        end = self.log_buf.get_end_iter()
        self.log_buf.insert(end, msg + "\n")
        mark = self.log_buf.create_mark(None, self.log_buf.get_end_iter(), False)
        self.log_view.scroll_mark_onscreen(mark)
