"""Tests des notifications : ne signaler que ce qui est nouveau."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flattrim import config, flatpak, history, notify, timer


def pin(name):
    return flatpak.Ref(f"{name}/x86_64/1", name, "x86_64", "1", 1000, "runtime")


class CheckTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = mock.patch.dict(os.environ, {"XDG_STATE_HOME": tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.cfg = config.Config(notifications=config.Notifications(True, True))

    def check(self, pins=(), updates=(), error="", **kwargs):
        """Vérifie, enregistre l'état, et retourne les onglets signalés."""
        with mock.patch.object(flatpak, "list_unused_pins",
                               return_value=[pin(p) for p in pins]), \
                mock.patch.object(flatpak, "list_updates",
                                  return_value=(list(updates), error)), \
                mock.patch.object(notify.time, "sleep"):
            messages, state, self.errors = notify.check(self.cfg, **kwargs)
        notify.save_state(state)
        self.messages = messages
        return [m.tab for m in messages]

    def test_reported_once_then_again_if_it_comes_back(self):
        self.assertEqual(self.check(pins=["a.Old"]), ["pins"])
        self.assertIn("a.Old", self.messages[0].body)
        self.assertEqual(self.check(pins=["a.Old"]), [])
        self.assertEqual(self.check(pins=["a.Old"], everything=True), ["pins"])
        self.assertEqual(self.check(pins=["a.Old", "a.New"]), ["pins"])
        self.assertEqual(self.check(pins=["a.New"]), [])
        self.assertEqual(self.check(pins=["a.Old", "a.New"]), ["pins"])

    def test_newer_version_is_a_new_update(self):
        ref = "app/a.b.App/x86_64/stable"
        self.assertEqual(self.check(updates=[(ref, "1", "2")]), ["update"])
        self.assertEqual(self.messages[0].body, "a.b.App")
        self.assertEqual(self.check(updates=[(ref, "1", "2")]), [])
        self.assertEqual(self.check(updates=[(ref, "1", "3")]), ["update"])

    def test_failure_keeps_what_was_reported(self):
        update = ("app/a.b.App/x86_64/stable", "1", "2")
        self.check(updates=[update])
        self.assertEqual(self.check(pins=["a.Old"], error="no network"), ["pins"])
        self.assertEqual(self.errors, ["no network"])
        self.assertEqual(self.check(pins=["a.Old"], updates=[update]), [])

    def test_only_what_is_enabled(self):
        self.cfg.notifications.unused_pins = False
        self.assertEqual(self.check(pins=["a.Old"], updates=[("a/b/c", "1", "2")]), ["update"])

    def test_history_is_recorded_only_when_enabled(self):
        self.cfg.notifications = config.Notifications()
        for daily in (False, True):
            self.cfg.history.daily = daily
            with mock.patch.object(config, "load", return_value=self.cfg), \
                    mock.patch.object(history, "sync") as sync:
                self.assertEqual(notify.run_check(), 0)
            self.assertEqual(sync.called, daily)

    def test_damaged_state_is_ignored(self):
        self.check(pins=["a.Old"])
        for text in ("{", "[]", '{"pins": 3}'):
            next(Path(os.environ["XDG_STATE_HOME"]).rglob("*.json")).write_text(text)
            self.assertEqual(self.check(pins=["a.Old"]), ["pins"])


class ServiceTests(unittest.TestCase):
    def test_command_is_quoted(self):
        with mock.patch.object(timer.launcher, "command",
                               return_value=["/usr/bin/python3", "/home/a b/100%/run.py"]):
            text = timer._notify_service_content()
        self.assertIn('ExecStart="/usr/bin/python3" "/home/a b/100%%/run.py" "--check"', text)
        self.assertIn("ConditionPathExists=/home/a b/100%%/run.py\n", text)


if __name__ == "__main__":
    unittest.main()
