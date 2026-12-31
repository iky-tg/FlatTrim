"""Tests du résultat d'une mise à jour, avec une fausse commande."""
import unittest
from unittest import mock

from flattrim import config, flatpak, i18n, notify, timer, updater

ONE, TWO = ("a.One/x86_64/stable", "system"), ("a.Two/x86_64/1", "user")
BEFORE = {ONE: ("c1", "One"), TWO: ("c1", "Two")}
AFTER = {ONE: ("c2", "One"), TWO: ("c2", "Two"), ("a.New/x/1", "user"): ("c1", "New")}
WARNING = ("F: Warning: Treating remote fetch error as non-fatal since app/a.One/x86_64/"
           "stable is already installed: No such ref")


class RunTests(unittest.TestCase):
    def run_script(self, script, after=AFTER, check_error=""):
        self.lines = []
        with mock.patch.object(flatpak, "list_commits", side_effect=[BEFORE, after]), \
                mock.patch.object(flatpak, "list_updates", return_value=([], check_error)):
            return updater.run(["/bin/sh", "-c", script], self.lines.append)

    def test_success_lists_what_changed(self):
        result = self.run_script("echo Updating; echo; echo Done")
        self.assertEqual(result, updater.Result(["One", "Two"], ["New"], ""))
        self.assertEqual(self.lines, ["Updating", "Done"])

    def test_failure_keeps_the_error_and_what_changed(self):
        result = self.run_script("echo 'Error: disk full' >&2; echo end; exit 1",
                                 {**BEFORE, ONE: ("c2", "One")})
        self.assertEqual(result, updater.Result(["One"], [], "disk full"))
        self.assertEqual(self.run_script("exit 3").error, "code 3")

    def test_unreachable_remote_is_an_error(self):
        # flatpak retourne 0 : seule la vérification révèle la panne
        script = f"echo '{WARNING}'; echo 'Nothing to do.'"
        self.assertEqual(self.run_script(script, BEFORE, "no network"),
                         updater.Result(error="no network"))
        # Application retirée de son dépôt : pas une panne
        self.assertEqual(self.run_script(script, BEFORE), updater.Result())

    def test_commits_are_read_with_apps_first(self):
        outputs = ["a.One/x86_64/stable\tsystem\tc1\tOne\n", "a.Two/x86_64/1\tuser\tc1\t\n"]
        with mock.patch.object(flatpak, "_run", side_effect=outputs):
            self.assertEqual(flatpak.list_commits(),
                             {ONE: ("c1", "One"), TWO: ("c1", "a.Two")})


class NotifyTests(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")

    def test_message(self):
        message = notify.update_message
        self.assertIsNone(message(updater.Result()))
        ok = message(updater.Result(["One", "Two"], ["New"]))
        self.assertEqual((ok.body, ok.tab, ok.urgent),
                         ("Updated: One, Two\nAdded: New", "history", False))
        failed = message(updater.Result(error="x" * 500))
        self.assertEqual((len(failed.body), failed.tab, failed.urgent),
                         (201, "update", True))
        partial = message(updater.Result(["One"], error="disk full"))
        self.assertEqual(partial.body, "Updated: One\ndisk full")
        self.assertNotEqual(partial.title, failed.title)

    def test_failed_snapshot_reports_nothing_as_added(self):
        self.assertEqual(updater.changes({}, AFTER), ([], []))

    def run_update(self, *results, after=AFTER):
        with mock.patch.object(updater, "snapshot", side_effect=[BEFORE, after]), \
                mock.patch.object(updater, "run", side_effect=results) as run, \
                mock.patch.object(notify.time, "sleep"), \
                mock.patch.object(notify, "_show") as show:
            code = notify.run_update()
        self.runs = run.call_count
        return code, [m.title for call in show.call_args_list for m in call.args[0]]

    def test_automatic_update_retries_then_reports_once(self):
        failed = updater.Result(error="no network")
        # Le total compte aussi ce qu'un essai raté a mis à jour
        self.assertEqual(self.run_update(failed, updater.Result()),
                         (0, ["Flatpak update complete"]))
        self.assertEqual(self.run_update(*[failed] * 4, after=BEFORE),
                         (1, ["Flatpak update failed"]))
        self.assertEqual(self.runs, 4)

    def test_nothing_to_update_is_silent(self):
        self.assertEqual(self.run_update(updater.Result(), after=BEFORE), (0, []))


class ServiceTests(unittest.TestCase):
    def test_command_depends_on_the_setting(self):
        cfg = config.Config()
        self.assertIn("ExecStart=/usr/bin/flatpak update -y --noninteractive\n",
                      timer._service_content(cfg))
        cfg.notifications.update_result = True
        with mock.patch.object(timer.launcher, "command",
                               return_value=["/usr/bin/python3", "/home/a b/run.py"]):
            text = timer._service_content(cfg)
        self.assertIn('ExecStart="/usr/bin/python3" "/home/a b/run.py" "--update"\n', text)
        self.assertIn("ConditionPathExists=/home/a b/run.py\n", text)
        self.assertIn("KillMode=process\n", text)


if __name__ == "__main__":
    unittest.main()
