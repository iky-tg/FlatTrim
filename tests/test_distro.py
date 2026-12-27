"""Tests de l'intégration Linux Mint."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flattrim import distro

_PURGE = 'run(["flatpak", "uninstall", "--unused", "-y"])\n'


class MintPurgeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.launcher = Path(tmp.name) / "mintupdate-launcher"
        self.session = Path(tmp.name) / "session_automatic_upgrades.py"
        self.settings = {}
        for patch in (
            mock.patch.object(distro, "_MINT_LAUNCHER", self.launcher),
            mock.patch.object(distro, "_MINT_SESSION_UPDATES", self.session),
            mock.patch.object(distro, "_gsettings_get", self.settings.get),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def test_launcher_detection(self):
        self.assertEqual(distro.mint_purge_schedule(), "")
        for text, expected in (
            (_PURGE, "login"),
            ('run(["flatpak",\n     "uninstall",\n     "--unused"])\n', "login"),
            ("# flatpak uninstall --unused -y\n", ""),
            ("mintupdate\n", ""),
        ):
            with self.subTest(text=text):
                self.launcher.write_text(text, encoding="utf-8")
                self.assertEqual(distro.mint_purge_schedule(), expected)

    def test_login_purge_ignores_settings(self):
        self.launcher.write_text(_PURGE, encoding="utf-8")
        self.settings["auto-update-flatpaks"] = False
        self.assertEqual(distro.mint_purge_active(), "login")

    def test_daily_purge_depends_on_automatic_updates(self):
        self.launcher.write_text("mintUpdate.py\n", encoding="utf-8")
        self.session.write_text(_PURGE, encoding="utf-8")
        self.assertEqual(distro.mint_purge_schedule(), "daily")
        self.assertEqual(distro.mint_purge_active(), "")
        for key in ("auto-update-flatpaks", "auto-update-cinnamon-spices"):
            with self.subTest(key=key):
                self.settings.clear()
                self.settings[key] = True
                self.assertEqual(distro.mint_purge_active(), "daily")


if __name__ == "__main__":
    unittest.main()
