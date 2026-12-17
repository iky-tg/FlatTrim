"""Onglet Tableau de bord : TreeView hiérarchique des flatpaks."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib  # noqa: E402

from flattrim import flatpak  # noqa: E402
from flattrim.i18n import tr  # noqa: E402


class Dashboard(Gtk.Box):
    """Widget racine du tableau de bord."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_margin_top(10)
        self.set_margin_bottom(10)
        self.set_margin_start(10)
        self.set_margin_end(10)

        # En-tête : totaux + bouton refresh
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        self.total_label = Gtk.Label(label="Total : —")
        self.save_label = Gtk.Label(label=tr("dash_recoverable", size="—", count=0))
        refresh_btn = Gtk.Button(label=tr("dash_refresh"))
        refresh_btn.connect("clicked", lambda _b: self.refresh_async())
        header.pack_start(self.total_label, False, False, 0)
        header.pack_start(self.save_label, False, False, 0)
        header.pack_end(refresh_btn, False, False, 0)
        self.pack_start(header, False, False, 0)

        # TreeStore : name, version, arch, size, fg_color, fg_set
        self.store = Gtk.TreeStore(str, str, str, str, str, bool)
        self.view = Gtk.TreeView(model=self.store)

        # Colonne "Nom" simple, sans couleur conditionnelle
        renderer_name = Gtk.CellRendererText()
        col_name = Gtk.TreeViewColumn("Runtime / Application", renderer_name, text=0)
        col_name.set_expand(True)
        self.view.append_column(col_name)

        for title, idx in ((tr("dash_version"), 1), (tr("dash_arch"), 2), (tr("dash_size"), 3)):
            renderer = Gtk.CellRendererText()
            col = Gtk.TreeViewColumn(title, renderer, text=idx)
            self.view.append_column(col)

        scrolled = Gtk.ScrolledWindow()
        scrolled.add(self.view)
        self.pack_start(scrolled, True, True, 0)

    def refresh_async(self) -> None:
        """Lance le chargement en arrière-plan (thread) puis met à jour l'UI."""
        import threading
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self) -> None:
        try:
            usage = flatpak.find_orphans(keep_dev_tools=True)
            GLib.idle_add(self._render, usage)
        except Exception as e:  # noqa: BLE001
            GLib.idle_add(self.total_label.set_text, tr("dash_error", error=str(e)))

    def _render(self, u: flatpak.Usage) -> bool:
        self.store.clear()
        self.total_label.set_text(tr("dash_total", size=flatpak.human_size(u.total_bytes)))
        self.save_label.set_text(tr("dash_recoverable", size=flatpak.human_size(u.orphan_bytes), count=len(u.orphans)))

        orphan_refs = {o.ref for o in u.orphans}

        # Section runtimes
        rt_root = self.store.append(None)
        self.store.set(rt_root, 0, tr("dash_runtimes"))
        for rt in u.runtimes:
            it = self.store.append(rt_root)
            name = rt.id
            fg, fg_set = "", False
            if rt.ref in orphan_refs:
                name = tr("dash_orphan_suffix", name=name)
                fg, fg_set = "", False
            self.store.set(
                it,
                0, name, 1, rt.branch, 2, rt.arch, 3, flatpak.human_size(rt.size),
                4, fg, 5, fg_set,
            )

        # Section apps
        app_root = self.store.append(None)
        self.store.set(app_root, 0, tr("dash_apps"))
        for app in u.apps:
            it = self.store.append(app_root)
            self.store.set(
                it,
                0, app.id, 1, app.branch, 2, app.arch, 3, flatpak.human_size(app.size),
                4, "", 5, False,
            )

        self.view.expand_all()
        return False  # ne pas re-appeler idle_add
