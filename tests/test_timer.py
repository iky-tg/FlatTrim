"""Tests de la programmation des mises à jour (sans systemd)."""
import re
import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from flattrim import config, timer


class NextRunTests(unittest.TestCase):
    def _next_run(self, answer):
        done = subprocess.CompletedProcess([], 0, stdout=answer, stderr="")
        with mock.patch.object(timer.subprocess, "run", return_value=done):
            return timer.next_run()

    def test_date_given_by_systemd(self):
        when = datetime(2027, 1, 4, 3)
        self.assertEqual(self._next_run(f"t {int(when.timestamp())}000000\n"), when)

    def test_no_date_while_the_update_runs(self):
        self.assertIsNone(self._next_run("t 18446744073709551615\n"))


class NetworkTests(unittest.TestCase):
    HEADER = "Iface\tDestination\tGateway\n"

    def _online(self, route="", route6=""):
        pattern = re.search("'(.*)'", timer._WAIT_NETWORK).group(1)
        return subprocess.run(["grep", "-qE", pattern], text=True,
                              input=self.HEADER + route + route6).returncode == 0

    def test_only_a_default_route_counts(self):
        zeros = "0" * 32
        route6 = f"{zeros} 00 {zeros} 00 {zeros} ffffffff 00000001 00000000 00200200 "
        self.assertFalse(self._online())
        self.assertFalse(self._online("eth0\t0001A8C0\t00000000\n"))  # réseau local
        self.assertFalse(self._online(route6=f"{route6}      lo\n"))
        self.assertTrue(self._online("wlp4s0\t00000000\t0101A8C0\n"))
        self.assertTrue(self._online(route6=f"{route6}  wlp4s0\n"))


class RefreshTests(unittest.TestCase):
    def test_old_service_is_rewritten_once(self):
        cfg = config.Config()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(timer, "_systemd_user_dir", return_value=Path(tmp)), \
                mock.patch.object(timer, "_systemctl") as systemctl:
            path = Path(tmp) / timer.SERVICE_NAME
            cfg.auto_update.enabled = True
            timer.refresh(cfg)  # rien d'installé
            self.assertFalse(path.exists())
            path.write_text("old", encoding="utf-8")
            timer.refresh(cfg)
            timer.refresh(cfg)
            self.assertIn("ExecStartPre=", path.read_text(encoding="utf-8"))
            systemctl.assert_called_once_with("daemon-reload")


if __name__ == "__main__":
    unittest.main()
