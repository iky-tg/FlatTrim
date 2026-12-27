"""Tests de l'intégration Linux Mint."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flattrim import distro


class SessionPurgeTests(unittest.TestCase):
    def check(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mintupdate-launcher"
            if text is not None:
                path.write_text(text, encoding="utf-8")
            with mock.patch.object(distro, "_MINT_LAUNCHER", path):
                return distro.session_purges_unused()

    def test_detection(self):
        self.assertTrue(self.check('run(["flatpak", "uninstall", "--unused", "-y"])\n'))
        self.assertTrue(self.check('run(["flatpak",\n     "uninstall",\n     "--unused"])\n'))
        self.assertFalse(self.check("# flatpak uninstall --unused -y\n"))
        self.assertFalse(self.check("mintupdate\n"))
        self.assertFalse(self.check(None))


if __name__ == "__main__":
    unittest.main()
