"""Tests de la programmation des mises à jour (sans systemd)."""
import subprocess
import unittest
from datetime import datetime
from unittest import mock

from flattrim import timer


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


if __name__ == "__main__":
    unittest.main()
