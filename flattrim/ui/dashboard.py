"""Onglet Tableau de bord : TreeView hiérarchique des flatpaks."""
from __future__ import annotations

import gi
import subprocess

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Pango  # noqa: E402

from flattrim import config, flatpak  # noqa: E402
from flattrim.i18n import tr  # noqa: E402
from flattrim.ui.widgets import (  # noqa: E402
    SearchEntry, make_no_match_label, summarize_apps)


_ORPHAN_COLOR = "#e01b24"  # lisible sur thème clair et sombre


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
        self.total_label = Gtk.Label(label=tr("dash_total", size="—"))
        self.save_label = Gtk.Label(label=tr("dash_recoverable", size="—", count=0))
        refresh_btn = Gtk.Button(label=tr("dash_refresh"))
        refresh_btn.connect("clicked", lambda _b: self.refresh_async())
        header.pack_start(self.total_label, False, False, 0)
        header.pack_start(self.save_label, False, False, 0)
        header.pack_end(refresh_btn, False, False, 0)
        self.pack_start(header, False, False, 0)

        self.search = SearchEntry(self._apply_filter)
        self.pack_start(self.search, False, False, 0)

        # TreeStore : name, version, arch, size, fg_color, fg_set, ref,
        # « utilisé par », infobulle (markup : toutes les applications)
        self.store = Gtk.TreeStore(str, str, str, str, str, bool, str, str, str)
        self.filtered = self.store.filter_new()
        self.filtered.set_visible_func(self._is_visible)
        self.view = Gtk.TreeView(model=self.filtered)
        self.view.connect("row-activated", self._on_row_activated)

        # Colonne "Nom" simple, en rouge pour les orphelins
        renderer_name = Gtk.CellRendererText()
        col_name = Gtk.TreeViewColumn(
            "Runtime / Application", renderer_name,
            text=0, foreground=4, foreground_set=5)
        col_name.set_expand(True)
        self.view.append_column(col_name)

        renderer_usage = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
        col_usage = Gtk.TreeViewColumn(tr("dash_used_by"), renderer_usage, text=7)
        col_usage.set_expand(True)
        col_usage.set_resizable(True)
        col_usage.set_min_width(180)
        self.view.append_column(col_usage)
        self.view.set_tooltip_column(8)

        for title, idx in ((tr("dash_version"), 1), (tr("dash_arch"), 2), (tr("dash_size"), 3)):
            renderer = Gtk.CellRendererText()
            col = Gtk.TreeViewColumn(title, renderer, text=idx)
            self.view.append_column(col)

        scrolled = Gtk.ScrolledWindow()
        scrolled.add(self.view)
        self.no_match = make_no_match_label()
        self.no_match.set_no_show_all(True)
        self.no_match.hide()
        overlay = Gtk.Overlay()
        overlay.add(scrolled)
        overlay.add_overlay(self.no_match)
        self.pack_start(overlay, True, True, 0)

    def _is_visible(self, model, iter_, _data) -> bool:
        """Une section reste visible tant qu'une de ses lignes l'est."""
        if not self.search.get_text().strip():
            return True
        ref = model.get_value(iter_, 6)
        if ref:
            return self.search.matches(ref)
        child = model.iter_children(iter_)
        while child is not None:
            if self.search.matches(model.get_value(child, 6) or ""):
                return True
            child = model.iter_next(child)
        return False

    def _apply_filter(self) -> None:
        self.filtered.refilter()
        self.view.expand_all()
        self.no_match.set_visible(len(self.store) > 0 and len(self.filtered) == 0)

    def refresh_async(self) -> None:
        """Lance le chargement en arrière-plan (thread) puis met à jour l'UI."""
        import threading
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self) -> None:
        try:
            usage = flatpak.find_orphans(config.load().purge.keep_dev_tools)
            GLib.idle_add(self._render, usage)
        except Exception as e:  # noqa: BLE001
            GLib.idle_add(self.total_label.set_text, tr("dash_error", error=str(e)))
            return
        # Plus lent (flatpak est interrogé pour chaque application et chaque
        # runtime utilisé) : complète la liste déjà affichée.
        try:
            apps = flatpak.list_usage(usage.runtimes)
            GLib.idle_add(self._show_usage, usage.runtimes, apps)
        except Exception as e:  # noqa: BLE001
            GLib.idle_add(self._show_usage, usage.runtimes, None, str(e))

    def _show_usage(self, runtimes: list[flatpak.Ref],
                    usage: dict[str, list[str]] | None, error: str = "") -> bool:
        """Remplit la colonne « Utilisé par ».
        `usage` vaut None si la recherche a échoué."""
        if not len(self.store):
            return False
        by_ref = {rt.ref: rt for rt in runtimes}
        for row in self.store[0].iterchildren():
            ref, tooltip = row[6], None
            if ref not in by_ref:  # liste rafraîchie entre-temps
                continue
            if usage is None:
                text, tooltip = tr("dash_used_by_unknown"), error
            elif usage[ref]:
                text, tooltip = summarize_apps(usage[ref]), "\n".join(usage[ref])
            elif flatpak.is_dev_tool(by_ref[ref]):
                text = tr("dash_used_by_dev_tool")
            else:
                text = tr("dash_used_by_none")
            row[7] = text
            row[8] = GLib.markup_escape_text(tooltip) if tooltip else None
        return False

    def _render(self, u: flatpak.Usage) -> bool:
        self.store.clear()
        self.total_label.set_text(tr("dash_total", size=flatpak.human_size(u.total_bytes)))
        self.save_label.set_text(tr("dash_recoverable", size=flatpak.human_size(u.orphan_bytes), count=len(u.orphans)))

        orphan_refs = {(o.ref, o.installation) for o in u.orphans}

        # Section runtimes
        rt_root = self.store.append(None)
        self.store.set(rt_root, 0, tr("dash_runtimes"))
        for rt in u.runtimes:
            it = self.store.append(rt_root)
            name = rt.id
            fg, fg_set = None, False
            if (rt.ref, rt.installation) in orphan_refs:
                name = tr("dash_orphan_suffix", name=name)
                fg, fg_set = _ORPHAN_COLOR, True
            self.store.set(
                it,
                0, name, 1, rt.branch, 2, rt.arch, 3, flatpak.human_size(rt.size),
                4, fg, 5, fg_set, 6, rt.ref,
                7, tr("dash_used_by_searching"),
            )

        # Section apps
        app_root = self.store.append(None)
        self.store.set(app_root, 0, tr("dash_apps"))
        for app in u.apps:
            it = self.store.append(app_root)
            self.store.set(
                it,
                0, app.id, 1, app.branch, 2, app.arch, 3, flatpak.human_size(app.size),
                4, None, 5, False, 6, app.ref,
            )

        self._apply_filter()
        return False  # ne pas re-appeler idle_add


    def _on_row_activated(self, tree_view, path, column):
        """Ouvre une fenêtre de détails pour la ligne double-cliquée."""
        model = tree_view.get_model()
        iter_ = model.get_iter(path)
        ref = model.get_value(iter_, 6)
        if not ref:
            return

        dialog = Gtk.Dialog(
            title=tr("dash_details_title"),
            transient_for=self.get_toplevel(),
            modal=True,
        )
        dialog.set_default_size(700, 450)
        dialog.add_button("OK", Gtk.ResponseType.CLOSE)

        content = dialog.get_content_area()
        content.set_margin_top(10)
        content.set_margin_bottom(10)
        content.set_margin_start(10)
        content.set_margin_end(10)
        content.set_spacing(8)

        ref_label = Gtk.Label()
        ref_label.set_markup(f"<b>{GLib.markup_escape_text(ref)}</b>")
        ref_label.set_xalign(0)
        content.pack_start(ref_label, False, False, 0)

        try:
            proc = subprocess.run(
                ["flatpak", "info", ref],
                capture_output=True, text=True,
                env={"LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"},
            )
            info_text = proc.stdout or proc.stderr or ""
        except Exception as e:  # noqa: BLE001
            info_text = f"Error: {e}"

        info_view = Gtk.TextView()
        info_view.set_editable(False)
        info_view.set_monospace(True)
        info_view.get_buffer().set_text(info_text)
        info_scrolled = Gtk.ScrolledWindow()
        info_scrolled.set_min_content_height(350)
        info_scrolled.add(info_view)
        content.pack_start(info_scrolled, True, True, 0)

        dialog.show_all()
        dialog.run()
        dialog.destroy()
