"""Tests du repérage des données oubliées, dans un faux dossier personnel."""
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from flattrim import flatpak, history, leftovers


def installed(*ids):
    refs = [flatpak.Ref(f"{i}/x86_64/1", i, "x86_64", "1", 1, "app") for i in ids]
    return mock.patch.object(flatpak, "list_all", return_value=refs)


class LeftoversTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for patch in (mock.patch.dict(os.environ, {"HOME": tmp.name}),
                      mock.patch.object(history, "refresh", return_value=([], ""))):
            patch.start()
            self.addCleanup(patch.stop)
        self.dir = Path(tmp.name) / ".var" / "app"

    def make(self, app_id, size=1):
        folder = self.dir / app_id / "data"
        folder.mkdir(parents=True)
        (folder / "file").write_bytes(b"x" * size)
        return self.dir / app_id

    def test_only_folders_without_an_installed_app(self):
        for name in ("org.a.Here", "org.a.Gone", "backup", "org.old"):
            self.make(name)
        self.make("org.a.Big", 500_000)
        (self.dir / "org.a.Renamed").symlink_to("org.a.Here")
        (self.dir / "org.a.File").write_text("")
        with installed("org.a.Here"):
            found = leftovers.find()
        self.assertEqual([i.id for i in found], ["org.a.Big", "org.a.Gone"])
        self.assertGreaterEqual(found[0].size, 500_000)

    def test_no_data_folder(self):
        with installed():
            self.assertEqual(leftovers.find(), [])

    def test_nothing_is_reported_when_flatpak_fails(self):
        self.make("org.a.Here")
        with mock.patch.object(flatpak, "list_all", side_effect=RuntimeError("boom")):
            self.assertRaises(RuntimeError, leftovers.find)

    def test_symlinks_are_not_followed_and_hard_links_count_once(self):
        outside = self.make("org.a.Here", 900_000)
        folder = self.make("org.a.Gone", 100_000)
        os.link(folder / "data" / "file", folder / "copy")
        (folder / "link").symlink_to(outside)
        os.utime(folder / "data" / "file", (0, datetime(2030, 1, 2).timestamp()))
        with installed("org.a.Here"):
            item, = leftovers.find()
        self.assertLess(item.size, 200_000)
        self.assertEqual(item.modified, datetime(2030, 1, 2))

    def test_last_removal_date(self):
        self.make("org.a.Gone")
        events = [history.Event(datetime(2026, 12, day), kind, "org.a.Gone/x86_64/1", "system")
                  for day, kind in ((30, "remove"), (29, "install"), (28, "remove"))]
        with installed(), mock.patch.object(history, "refresh", return_value=(events, "")):
            self.assertEqual(leftovers.find()[0].removed, datetime(2026, 12, 30))
        with installed(), mock.patch.object(history, "refresh", side_effect=OSError):
            self.assertIsNone(leftovers.find()[0].removed)

    def test_trash_keeps_a_reinstalled_app_and_never_deletes(self):
        for name in ("org.a.Back", "org.a.Gone"):
            self.make(name)
        with installed():
            items = leftovers.find()
        files = mock.Mock()
        files.trash.side_effect = leftovers.GLib.Error("no trash")
        with installed("org.a.Back"), \
                mock.patch.object(leftovers.Gio.File, "new_for_path", return_value=files) as new:
            back, gone = leftovers.trash(items)
        self.assertIsInstance(back[1], leftovers.StillInstalled)
        self.assertIn("no trash", str(gone[1]))
        new.assert_called_once_with(str(self.dir / "org.a.Gone"))
        self.assertTrue((self.dir / "org.a.Gone" / "data" / "file").exists())


if __name__ == "__main__":
    unittest.main()
