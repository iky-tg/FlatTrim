"""Fenêtre principale de FlatTrim : Notebook avec 4 onglets."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from flattrim.ui.dashboard import Dashboard  # noqa: E402
from flattrim.ui.purge import PurgePanel  # noqa: E402
from flattrim.ui.pins import PinsPanel  # noqa: E402
from flattrim.ui.update import UpdatePanel  # noqa: E402
from flattrim.ui.config_panel import ConfigPanel  # noqa: E402


class FlatTrimApp(Gtk.Application):
    """Application GTK principale."""

    def __init__(self) -> None:
        super().__init__(application_id="io.github.iky_tg.FlatTrim")
        self.win: Gtk.ApplicationWindow | None = None
        self.dashboard: Dashboard | None = None
        self.purge: PurgePanel | None = None
        self.pins: PinsPanel | None = None
        self.update_panel: UpdatePanel | None = None
        self.config_panel: ConfigPanel | None = None

    def do_activate(self) -> None:
        if self.win is not None:
            self.win.present()
            return

        win = Gtk.ApplicationWindow(application=self, title="FlatTrim")
        win.set_default_size(1000, 680)
        # Icône de la fenêtre
        import pathlib as _pl
        _icon = _pl.Path(__file__).parent.parent / "data" / "flattrim.png"
        if _icon.exists():
            win.set_icon_from_file(str(_icon))
        # WM_CLASS pour que le gestionnaire de fenêtres associe la fenêtre au lanceur
        win.set_wmclass("io.github.iky_tg.FlatTrim", "io.github.iky_tg.FlatTrim")

        notebook = Gtk.Notebook()

        # Onglet 1 : Tableau de bord
        self.dashboard = Dashboard()
        notebook.append_page(self.dashboard, Gtk.Label(label="Tableau de bord"))

        # Onglets placeholders
        self.update_panel = UpdatePanel()
        notebook.append_page(self.update_panel, Gtk.Label(label="Mise à jour"))
        self.purge = PurgePanel()
        notebook.append_page(self.purge, Gtk.Label(label="Purge"))

        self.pins = PinsPanel()
        notebook.append_page(self.pins, Gtk.Label(label="Protection"))
        self.config_panel = ConfigPanel()
        notebook.append_page(self.config_panel, Gtk.Label(label="Configuration"))

        win.add(notebook)
        win.connect("destroy", lambda _w: self.quit())
        win.show_all()
        self.win = win

        # Chargement initial des données
        self.dashboard.refresh_async()
        if self.purge is not None:
            self.purge.refresh_async()
        if self.pins is not None:
            self.pins.refresh_async()

    def _placeholder(self, text: str) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        label = Gtk.Label(label=text)
        label.set_margin_top(24)
        box.pack_start(label, False, False, 0)
        return box


def run() -> int:
    app = FlatTrimApp()
    return app.run(None)
