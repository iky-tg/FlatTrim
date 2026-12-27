"""Tests du redémarrage de mintupdate, avec un faux programme."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flattrim import mintupdate

# Se renomme comme mintupdate le fait avec setproctitle.
_FAKE = "#!/bin/bash\nexec -a mintUpdate {python} -c 'import time; time.sleep(60)'\n"


class RestartTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.program = Path(tmp.name) / "mintUpdate.py"
        self.program.write_text(_FAKE.format(python=sys.executable), encoding="utf-8")
        self.program.chmod(0o755)
        self.before = set(mintupdate._pids("mintUpdate"))
        if self.before:
            self.skipTest("le vrai mintupdate est lancé")
        self.procs = []
        self.addCleanup(self.kill_all)
        patch = mock.patch.object(mintupdate, "_PROGRAM", self.program)
        patch.start()
        self.addCleanup(patch.stop)

    def kill_all(self):
        for pid in set(mintupdate._pids("mintUpdate")) - self.before:
            os.kill(pid, 9)
        for proc in self.procs:
            proc.wait(5)

    def start(self):
        proc = subprocess.Popen([str(self.program)])
        self.procs.append(proc)
        self.assertTrue(mintupdate._wait_until(lambda: mintupdate._pids("mintUpdate"), 5))
        return proc

    def test_restart_replaces_the_process(self):
        old = self.start()
        with mock.patch.object(mintupdate, "is_busy", return_value=False):
            mintupdate.restart()
        self.assertEqual(old.wait(5), -15)
        self.assertNotIn(old.pid, mintupdate._pids("mintUpdate"))
        self.assertEqual(len(mintupdate._pids("mintUpdate")), 1)

    def test_nothing_is_stopped_while_busy(self):
        old = self.start()
        with mock.patch.object(mintupdate, "is_busy", return_value=True), \
                self.assertRaises(mintupdate.Busy):
            mintupdate.restart()
        self.assertIsNone(old.poll())

    def test_not_running(self):
        with self.assertRaises(mintupdate.NotRunning):
            mintupdate.restart()


class BusyTests(unittest.TestCase):
    def busy(self, app_ids=(), aptkit=None, worker=()):
        def call(_bus, _name, path, _iface, method, args=None):
            if method == "GetInhibitors":
                return ([str(i) for i in range(len(app_ids))],)
            if method == "GetAppId":
                return (app_ids[int(path)],)
            if method == "NameHasOwner":
                return (aptkit is not None,)
            if isinstance(aptkit, Exception):
                raise aptkit
            return aptkit

        with mock.patch.object(mintupdate, "_call", call), \
                mock.patch.object(mintupdate.Gio, "bus_get_sync"), \
                mock.patch.object(mintupdate, "_pids", return_value=list(worker)):
            return mintupdate.is_busy()

    def test_signals(self):
        self.assertFalse(self.busy())
        self.assertFalse(self.busy(app_ids=["firefox"], aptkit=("", [])))
        self.assertTrue(self.busy(app_ids=["firefox", "mintupdate"]))
        self.assertTrue(self.busy(aptkit=("/org/aptkit/transaction/1", [])))
        self.assertTrue(self.busy(aptkit=mintupdate.GLib.Error("refused")))
        self.assertTrue(self.busy(worker=[42]))


if __name__ == "__main__":
    unittest.main()
