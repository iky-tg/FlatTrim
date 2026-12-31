"""Tests de l'historique : garder ce que le journal système oublie."""
import os
import tempfile
import time
import unittest
from datetime import datetime
from unittest import mock

from flattrim import flatpak, history

REF = "runtime/a.b.GL/x86_64/1"


def installed(size):
    return flatpak.Ref(REF.removeprefix("runtime/"), "a.b.GL", "x86_64", "1",
                       size, "runtime")


def operation(day, change, ref=REF):
    return datetime(2026, 12, day, 12), change, ref, "system"


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = mock.patch.dict(os.environ, {"XDG_STATE_HOME": tmp.name, "TZ": "UTC"})
        env.start()
        time.tzset()
        self.addCleanup(time.tzset)
        self.addCleanup(env.stop)

    def refresh(self, operations, refs=()):
        with mock.patch.object(flatpak, "list_history", return_value=operations), \
                mock.patch.object(flatpak, "list_all", return_value=list(refs)):
            events, error = history.refresh()
        self.assertEqual(error, "")
        return [(e.when.day, e.kind, e.size) for e in events]

    def test_kept_once_after_the_journal_forgot(self):
        install, update = operation(1, "deploy install"), operation(2, "deploy update")
        self.refresh([install])
        self.refresh([install, update])
        self.assertEqual(self.refresh([update, operation(3, "remove remote", "")]),
                         [(2, "update", None), (1, "install", None)])

    def test_freed_size_is_the_last_one_seen(self):
        self.refresh([], [installed(1000)])
        self.refresh([], [installed(2000)])
        removal, again = operation(5, "uninstall"), operation(6, "deploy install")
        # Réinstallée avant la synchronisation, avec une autre taille
        expected = [(6, "install", None), (5, "remove", 2000)]
        self.assertEqual(self.refresh([removal, again], [installed(3000)]), expected)
        self.assertEqual(self.refresh([removal, again], [installed(3000)]), expected)

    def test_unreadable_journal_keeps_what_is_recorded(self):
        self.refresh([operation(1, "uninstall")])
        with mock.patch.object(flatpak, "list_history", side_effect=RuntimeError("no journal")):
            events, error = history.refresh()
        self.assertEqual((len(events), error), (1, "no journal"))

    def test_damaged_file_is_set_aside(self):
        self.refresh([operation(1, "uninstall")])
        history.path().write_bytes(b"not a database" * 100)
        self.assertEqual(self.refresh([operation(2, "uninstall")]), [(2, "remove", None)])
        self.assertTrue(history.path().with_name("history.db.invalid").exists())

    def test_recent_removals(self):
        self.refresh([operation(1, "uninstall"), operation(20, "deploy update"),
                      operation(25, "uninstall")])
        events = history.load()
        names = "a.b.GL/x86_64/1"
        self.assertEqual(
            history.recent_removals(events, now=datetime(2026, 12, 31, 13)),
            ([(datetime(2026, 12, 25, 12), names)], None))
        self.assertEqual(
            history.recent_removals(events, now=datetime(2026, 12, 26)),
            ([(datetime(2026, 12, 25, 12), names), (datetime(2026, 12, 1, 12), names)],
             datetime(2026, 12, 1, 12)))


if __name__ == "__main__":
    unittest.main()
