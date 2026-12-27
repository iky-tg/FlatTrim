"""Tests des lanceurs."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flattrim import launcher


class LauncherTests(unittest.TestCase):
    def test_packaged_version_is_already_in_the_menu(self):
        with tempfile.TemporaryDirectory() as tmp:
            menu = Path(tmp) / "flattrim.desktop"
            root = Path(launcher.__file__).parent.parent
            with mock.patch.object(launcher, "_PACKAGE_MENU", menu), \
                    mock.patch.object(launcher, "_PACKAGE_ROOT", root), \
                    mock.patch.object(launcher.Path, "home", return_value=Path(tmp)):
                self.assertFalse(launcher.is_menu_installed())
                menu.touch()
                self.assertTrue(launcher.is_menu_installed())
                self.assertIn("Exec=/usr/bin/flattrim\n", launcher._desktop_content())
                # Une copie lancée depuis les sources garde son propre lanceur.
                with mock.patch.object(launcher, "_PACKAGE_ROOT", Path("/usr/share/flattrim")):
                    self.assertFalse(launcher.is_menu_installed())
                    self.assertIn("run.py", launcher._desktop_content())


if __name__ == "__main__":
    unittest.main()
