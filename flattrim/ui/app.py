"""Fenêtre principale de FlatTrim : Notebook avec 8 onglets."""
from __future__ import annotations

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from flattrim.ui.dashboard import Dashboard  # noqa: E402
from flattrim.i18n import tr  # noqa: E402
from flattrim.ui.purge import PurgePanel  # noqa: E402
from flattrim.ui.leftovers import LeftoversPanel  # noqa: E402
from flattrim.ui.pins import PinsPanel  # noqa: E402
from flattrim.ui.history import HistoryPanel  # noqa: E402
from flattrim.ui.update import UpdatePanel  # noqa: E402
from flattrim.ui.config_panel import ConfigPanel  # noqa: E402
from flattrim.ui.help import HelpPanel  # noqa: E402


_TAB_BADGE_CSS = b"""
.tab-update-badge {
    background-color: #e95420;
    color: white;
    border-radius: 9999px;
    min-width: 18px;
    min-height: 18px;
    padding: 0;
    font-weight: bold;
    font-size: 0.75em;
}
"""


def _present_in_front(win: Gtk.Window) -> None:
    """Met la fenêtre au premier plan, même demandé par un autre processus.

    Sans date récente, le gestionnaire de fenêtres la laisserait derrière les
    autres (protection contre le vol de focus)."""
    gdk_win = win.get_window()
    if gdk_win is not None and type(gdk_win).__name__ == "X11Window":
        gi.require_version("GdkX11", "3.0")
        from gi.repository import GdkX11
        gdk_win.set_events(gdk_win.get_events() | Gdk.EventMask.PROPERTY_CHANGE_MASK)
        win.present_with_time(GdkX11.x11_get_server_time(gdk_win))
    else:
        win.present()


class FlatTrimApp(Gtk.Application):
    """Application GTK principale."""

    def __init__(self) -> None:
        super().__init__(application_id="io.github.iky_tg.FlatTrim")
        self.win: Gtk.ApplicationWindow | None = None
        self.dashboard: Dashboard | None = None
        self.purge: PurgePanel | None = None
        self.leftovers: LeftoversPanel | None = None
        self.pins: PinsPanel | None = None
        self.history: HistoryPanel | None = None
        self.update_panel: UpdatePanel | None = None
        self.config_panel: ConfigPanel | None = None
        self._update_tab_badge: Gtk.Label | None = None

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        # Action reçue aussi d'un second lancement (clic sur une notification)
        action = Gio.SimpleAction.new("show-tab", GLib.VariantType("s"))
        action.connect("activate", lambda _a, name: self.show_tab(name.unpack()))
        self.add_action(action)
        search = Gio.SimpleAction.new("search", None)
        search.connect("activate", lambda _a, _p: self._focus_search())
        self.add_action(search)
        self.set_accels_for_action("app.search", ["<Primary>f"])

    def show_tab(self, name: str) -> None:
        """Ouvre la fenêtre au premier plan sur l'onglet "update", "pins" ou
        "history"."""
        self.activate()
        page = {"update": self.update_panel, "pins": self.pins,
                "history": self.history}.get(name)
        if page is not None:
            self._notebook.set_current_page(self._notebook.page_num(page))

    def do_activate(self) -> None:
        if self.win is not None:
            _present_in_front(self.win)
            return

        win = Gtk.ApplicationWindow(application=self, title="FlatTrim")
        win.set_default_size(1000, 795)
        import pathlib as _pl
        _icon = _pl.Path(__file__).parent.parent / "data" / "flattrim.png"
        if _icon.exists():
            win.set_icon_from_file(str(_icon))
        win.set_wmclass("io.github.iky_tg.FlatTrim", "io.github.iky_tg.FlatTrim")

        # CSS pour le badge de l'onglet (appliqué au widget directement)
        self._tab_provider = Gtk.CssProvider()
        self._tab_provider.load_from_data(_TAB_BADGE_CSS)

        notebook = Gtk.Notebook()

        # Onglet 1 : Tableau de bord
        self.dashboard = Dashboard()
        notebook.append_page(self.dashboard, Gtk.Label(label=tr("tab_dashboard")))

        # Onglet 2 : Mise à jour — label + badge rond
        tab_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        tab_box.set_halign(Gtk.Align.CENTER)
        tab_box.set_valign(Gtk.Align.CENTER)
        self._update_tab_title = Gtk.Label(label=tr("tab_update"))
        self._update_tab_title.show()
        tab_box.pack_start(self._update_tab_title, False, False, 0)

        self._update_tab_badge = Gtk.Label(label="")
        self._update_tab_badge.get_style_context().add_class("tab-update-badge")
        self._update_tab_badge.get_style_context().add_provider(
            self._tab_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self._update_tab_badge.set_valign(Gtk.Align.CENTER)
        self._update_tab_badge.set_no_show_all(True)  # masqué tant que count == 0
        tab_box.pack_start(self._update_tab_badge, False, False, 0)
        tab_box.show_all()
        self._update_tab_badge.hide()

        self.update_panel = UpdatePanel(on_count_changed=self._on_update_count_changed)
        notebook.append_page(self.update_panel, tab_box)

        # Onglets 3-8
        self.purge = PurgePanel()
        notebook.append_page(self.purge, Gtk.Label(label=tr("tab_purge")))

        self.leftovers = LeftoversPanel()
        notebook.append_page(self.leftovers, Gtk.Label(label=tr("tab_data")))

        self.pins = PinsPanel()
        notebook.append_page(self.pins, Gtk.Label(label=tr("tab_pins")))

        self.history = HistoryPanel()
        notebook.append_page(self.history, Gtk.Label(label=tr("tab_history")))

        self.config_panel = ConfigPanel(on_purge_pref_changed=self._on_purge_pref_changed)
        notebook.append_page(self.config_panel, Gtk.Label(label=tr("tab_config")))

        notebook.append_page(HelpPanel(), Gtk.Label(label=tr("tab_help")))

        notebook.connect("switch-page", self._on_tab_switched)
        self._notebook = notebook

        win.add(notebook)
        win.connect("destroy", lambda _w: self.quit())
        win.show_all()
        self.win = win

        self.dashboard.refresh_async()
        if self.purge is not None:
            self.purge.refresh_async()
        if self.pins is not None:
            self.pins.refresh_async()
        if self.history is not None:
            self.history.refresh_async()
        if self.update_panel is not None:
            self.update_panel.refresh_update_count()

    # --------------------------------------------------------------- internes

    def _focus_search(self) -> None:
        """Ctrl+F : va au champ de recherche de l'onglet affiché, s'il en a un."""
        if self.win is None:
            return
        page = self._notebook.get_nth_page(self._notebook.get_current_page())
        if hasattr(page, "search"):
            page.search.grab_focus()

    def _on_tab_switched(self, _notebook, page, _page_num) -> None:
        if page is self.update_panel and self.update_panel is not None:
            self.update_panel.refresh_update_count()
        elif page is self.history and self.history is not None:
            self.history.refresh_async()
        elif page is self.leftovers and self.leftovers is not None:
            self.leftovers.refresh_async()

    def _on_purge_pref_changed(self) -> None:
        """Le réglage des SDK change la liste des orphelins."""
        self.dashboard.refresh_async()
        self.purge.refresh_async()

    def _on_update_count_changed(self, count: int) -> None:
        if self._update_tab_badge is None:
            return
        if count > 0:
            self._update_tab_badge.set_text(str(count))
            self._update_tab_badge.show()
        else:
            self._update_tab_badge.hide()


def run(tab: str | None = None) -> int:
    app = FlatTrimApp()
    if tab:
        app.register(None)
        app.activate_action("show-tab", GLib.Variant("s", tab))
    return app.run(None)
