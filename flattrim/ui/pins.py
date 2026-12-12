"""Onglet Épinglages : protection des runtimes contre la purge et les MAJ."""
from __future__ import annotations

import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from flattrim import flatpak  # noqa: E402


class PinsPanel(Gtk.Box):
    """Panneau dédié à l'épinglage des runtimes."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_margin_top(10)
        self.set_margin_bottom(10)
        self.set_margin_start(10)
        self.set_margin_end(10)

        self._masked: list[str] = []

        # En-tête
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        title = Gtk.Label()
        title.set_markup("<b>Protection des runtimes</b>")
        title.set_xalign(0)
        self.refresh_btn = Gtk.Button(label="⟳ Rafraîchir")
        self.refresh_btn.connect("clicked", lambda _b: self.refresh_async())
        header.pack_start(title, True, True, 0)
        header.pack_end(self.refresh_btn, False, False, 0)
        self.pack_start(header, False, False, 0)

        # Explication
        explanation = Gtk.Label()
        explanation.set_markup(
            "<small><i>Un paquet protégé (🔒) ne sera jamais "
            "proposé à la purge et ne recevra plus de mises à jour automatiques. "
            "Utilisez ceci pour les paquets qui ne sont pas détectés comme "
            "utilisés par FlatTrim mais qui sont nécessaires à des applications "
            "installées hors Flatpak (par exemple via APT).</i></small>"
        )
        explanation.set_xalign(0)
        explanation.set_line_wrap(True)
        self.pack_start(explanation, False, False, 0)

        # Liste des runtimes avec bouton bascule
        frame = Gtk.Frame(label="Runtimes installés")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_margin_top(6)
        box.set_margin_bottom(6)
        box.set_margin_start(6)
        box.set_margin_end(6)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.add(self.listbox)
        box.pack_start(scrolled, True, True, 0)

        frame.add(box)
        self.pack_start(frame, True, True, 0)

        # Journal compact
        log_frame = Gtk.Frame(label="Journal")
        self.log_view = Gtk.TextView()
        self.log_view.set_editable(False)
        self.log_view.set_monospace(True)
        self.log_buf = self.log_view.get_buffer()
        log_scrolled = Gtk.ScrolledWindow()
        log_scrolled.set_min_content_height(80)
        log_scrolled.add(self.log_view)
        log_frame.add(log_scrolled)
        self.pack_start(log_frame, False, False, 0)

    # ------------------------------------------------------------------ public

    def refresh_async(self) -> None:
        self.refresh_btn.set_sensitive(False)
        threading.Thread(target=self._worker_refresh, daemon=True).start()

    # --------------------------------------------------------------- internes

    def _worker_refresh(self) -> None:
        try:
            masked = flatpak._list_masked_patterns()
            all_runtimes = flatpak.list_all()
            runtimes = [r for r in all_runtimes if r.kind == "runtime"]
            GLib.idle_add(self._render, masked, runtimes)
        except Exception as e:  # noqa: BLE001
            GLib.idle_add(self._log, f"Erreur : {e}")

    def _render(self, masked: list[str], runtimes: list[flatpak.Ref]) -> bool:
        self._masked = masked

        for child in self.listbox.get_children():
            self.listbox.remove(child)

        if not runtimes:
            row = Gtk.ListBoxRow()
            lbl = Gtk.Label(label="Aucun runtime installé.")
            row.add(lbl)
            self.listbox.add(row)
        else:
            for rt in runtimes:
                row = Gtk.ListBoxRow()
                hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

                is_pinned = flatpak.is_masked(rt.ref, masked)
                toggle = Gtk.ToggleButton()
                toggle.set_active(is_pinned)
                toggle.connect("toggled", self._on_toggle_pin, rt.ref, toggle)
                self._update_toggle_label(toggle, is_pinned)

                lbl = Gtk.Label()
                lbl.set_markup(f"<tt>{GLib.markup_escape_text(rt.ref)}</tt>")
                lbl.set_xalign(0)

                size_lbl = Gtk.Label()
                size_lbl.set_markup(
                    f"<small>{GLib.markup_escape_text(flatpak.human_size(rt.size))}</small>"
                )
                size_lbl.set_xalign(1)

                hbox.pack_start(toggle, False, False, 0)
                hbox.pack_start(lbl, True, True, 0)
                hbox.pack_end(size_lbl, False, False, 0)
                row.add(hbox)
                self.listbox.add(row)

        self.listbox.show_all()
        self.refresh_btn.set_sensitive(True)
        return False

    def _update_toggle_label(self, toggle: Gtk.ToggleButton, is_pinned: bool) -> None:
        if is_pinned:
            toggle.set_label("🔒 Épinglé")
            toggle.set_tooltip_text("Cliquer pour désépingler")
        else:
            toggle.set_label("📌 Épingler")
            toggle.set_tooltip_text("Cliquer pour épingler (protéger)")

    def _on_toggle_pin(self, toggle: Gtk.ToggleButton, ref: str, _t: Gtk.ToggleButton) -> None:
        want_pinned = toggle.get_active()
        try:
            if want_pinned:
                flatpak.mask(ref)
                self._log(f"🔒 Protégé : {ref}")
            else:
                flatpak.unmask(ref)
                self._log(f"🔓 Protection retirée : {ref}")
            self._update_toggle_label(toggle, want_pinned)
            self.refresh_async()
        except flatpak.AuthCancelled:
            # L'utilisateur a annulé : on remet le bouton dans son état initial
            self._log("Annulation.")
            # Désactiver le signal pour éviter la boucle
            toggle.handler_block_by_func(self._on_toggle_pin)
            toggle.set_active(not want_pinned)
            toggle.handler_unblock_by_func(self._on_toggle_pin)
        except Exception as e:  # noqa: BLE001
            self._log(f"Erreur : {e}")
            toggle.handler_block_by_func(self._on_toggle_pin)
            toggle.set_active(not want_pinned)
            toggle.handler_unblock_by_func(self._on_toggle_pin)

    def _log(self, msg: str) -> None:
        end = self.log_buf.get_end_iter()
        self.log_buf.insert(end, msg + "\n")
        mark = self.log_buf.create_mark(None, self.log_buf.get_end_iter(), False)
        self.log_view.scroll_mark_onscreen(mark)
