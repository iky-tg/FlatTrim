"""Tests des onglets. Nécessitent un affichage (xvfb-run en CI)."""
import os
import tempfile
import unittest
from unittest import mock

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from flattrim import config, flatpak, i18n  # noqa: E402
from flattrim.ui import config_panel, purge, update  # noqa: E402


def run_pending():
    while GLib.MainContext.default().iteration(False):
        pass


@unittest.skipUnless(Gtk.init_check()[0], "pas d'affichage")
class PanelTests(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name})
        env.start()
        self.addCleanup(env.stop)

    def test_timer_failure_does_not_loop(self):
        panel = config_panel.ConfigPanel()
        boom = mock.Mock(side_effect=RuntimeError("no <systemd>"))
        with mock.patch.multiple(config_panel.timer, install=boom, remove=boom,
                                 is_active=lambda: False):
            panel.check_auto.set_active(True)
        self.assertEqual(boom.call_count, 1)
        self.assertFalse(panel.check_auto.get_active())
        self.assertFalse(config.load().auto_update.enabled)
        self.assertIn("no <systemd>", panel.info_label.get_text())

    def test_failed_check_is_not_up_to_date(self):
        panel = update.UpdatePanel()
        with mock.patch.object(flatpak, "list_updates", return_value=([], "no network")):
            panel._worker_check()
            run_pending()
        self.assertEqual(panel.status_label.get_text(), i18n.tr("upd_status_check_failed"))

    def test_purge_removes_only_checked_and_still_unused(self):
        refs = [flatpak.Ref(f"{n}/x86_64/1", n, "x86_64", "1", 1, "runtime")
                for n in ("a.b.Keep", "a.b.Gone", "a.b.Purge")]
        panel = purge.PurgePanel()
        panel._render(flatpak.Usage(orphans=refs))
        panel._checks[0].set_active(False)
        now = flatpak.Usage(orphans=[refs[0], refs[2]])
        proc = mock.Mock(stdout=[], wait=lambda: 0)
        with mock.patch.object(flatpak, "find_orphans", return_value=now), \
                mock.patch.object(purge.subprocess, "Popen", return_value=proc) as popen:
            self.assertTrue(panel._purge(panel._selected_refs()))
        names = [a for a in popen.call_args.args[0] if a.startswith("runtime/")]
        self.assertEqual(popen.call_count, 1)
        self.assertEqual(names, ["runtime/a.b.Purge/x86_64/1"])


if __name__ == "__main__":
    unittest.main()
