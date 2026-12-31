"""Tests de la couche métier, avec des sorties réelles de flatpak 1.14."""
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest import mock

from flattrim import flatpak, i18n

UNUSED = """
These runtimes in installation 'system' are pinned and won't be removed; see flatpak-pin(1):
  runtime/org.t.Pinned/x86_64/1


 1.\t   \torg.t.Old\tx86_64\t1\tr
 2.\t   \torg.t.Sdk\tx86_64\t1\tr
 3.\t   \torg.t.Masked\tx86_64\t1\tr

Proceed with these changes to the system installation? [Y/n]: n
"""
RUNTIMES = "".join(
    f"org.t.{name}/x86_64/{branch}\t3.0\u00a0MB\tsystem\n"
    for name, branch in (("Old", 1), ("Old", 2), ("Sdk", 1), ("Masked", 1), ("Pinned", 1))
)


def ref(name, installation="system"):
    return flatpak.Ref(ref=f"{name}/x86_64/1", id=name, arch="x86_64", branch="1",
                       size=1, kind="runtime", installation=installation)


class FakeFlatpak:
    """Remplace subprocess.run : réponses par sous-commande, appels mémorisés."""

    def __init__(self, **answers):
        self.answers = answers
        self.calls = []

    def __call__(self, cmd, **_kwargs):
        self.calls.append(cmd[1:])
        key = cmd[1].replace("-", "_")
        if cmd[1] == "list" and "--app" in cmd:
            key = "list_app"
        rc, out, err = self.answers.get(key, (0, "", ""))
        return SimpleNamespace(returncode=rc, stdout=out, stderr=err)

    def patch(self):
        return mock.patch("flattrim.flatpak.subprocess.run", self)


class OrphanTests(unittest.TestCase):
    def test_orphans_are_what_flatpak_calls_unused(self):
        fake = FakeFlatpak(list=(0, RUNTIMES, ""), uninstall=(1, UNUSED, ""),
                           mask=(0, "  org.t.Masked/x86_64/1\n", ""))
        with fake.patch():
            usage = flatpak.find_orphans()
        self.assertEqual([o.ref for o in usage.orphans], ["org.t.Old/x86_64/1"])
        query = next(c for c in fake.calls if c[0] == "uninstall")
        self.assertNotIn("-y", query)

    def test_nothing_unused(self):
        fake = FakeFlatpak(uninstall=(0, "Nothing unused to uninstall\n", ""))
        with fake.patch():
            self.assertEqual(flatpak.list_unused([ref("org.t.Old")]), [])

    def test_unreadable_answer_is_an_error(self):
        fake = FakeFlatpak(uninstall=(1, "", "error: boom"))
        with fake.patch(), self.assertRaisesRegex(RuntimeError, "boom"):
            flatpak.list_unused([ref("org.t.Old")])


class UninstallTests(unittest.TestCase):
    def test_only_given_refs_per_installation(self):
        cmds = flatpak.uninstall_commands([ref("a.b.C"), ref("d.e.F", "user")])
        self.assertEqual([c[4:] for c in cmds],
                         [["--system", "runtime/a.b.C/x86_64/1"],
                          ["--user", "runtime/d.e.F/x86_64/1"]])
        self.assertFalse(any("--unused" in c for c in cmds))


class ProtectionTests(unittest.TestCase):
    def test_protect_pins_and_masks(self):
        fake = FakeFlatpak()
        with fake.patch():
            flatpak.protect(ref("a.b.C"))
        self.assertIn(["pin", "--system", "runtime/a.b.C/x86_64/1"], fake.calls)
        self.assertIn(["mask", "--system", "a.b.C/x86_64/1"], fake.calls)

    def test_failed_mask_removes_pin(self):
        fake = FakeFlatpak(mask=(1, "", "error: cancelled"))
        with fake.patch(), self.assertRaises(flatpak.AuthCancelled):
            flatpak.protect(ref("a.b.C"))
        self.assertIn(["pin", "--system", "--remove", "runtime/a.b.C/x86_64/1"], fake.calls)

    def test_unprotect_removes_both(self):
        fake = FakeFlatpak(mask=(0, "  a.b.C/x86_64/1\n", ""),
                           pin=(0, "  runtime/a.b.C/x86_64/1\n", ""))
        with fake.patch():
            flatpak.unprotect(ref("a.b.C"))
        self.assertIn(["mask", "--system", "--remove", "a.b.C/x86_64/1"], fake.calls)
        self.assertIn(["pin", "--system", "--remove", "runtime/a.b.C/x86_64/1"], fake.calls)

    def test_unprotect_runtime_only_pinned_by_flatpak(self):
        fake = FakeFlatpak(pin=(0, "  runtime/a.b.C/x86_64/1\n", ""))
        with fake.patch():
            flatpak.unprotect(ref("a.b.C"))
        self.assertIn(["pin", "--system", "--remove", "runtime/a.b.C/x86_64/1"], fake.calls)

    def test_allow_updates_keeps_the_pin_and_removes_the_mask(self):
        masks = ["  a.b.C/x86_64/1\n", ""]  # avant, puis après le retrait
        fake = FakeFlatpak(pin=(0, "  runtime/a.b.C/x86_64/1\n", ""))
        with fake.patch(), mock.patch.object(
                flatpak, "_patterns", side_effect=lambda command, _inst: (
                    ["runtime/a.b.C/x86_64/1"] if command == "pin"
                    else masks.pop(0).split())):
            flatpak.allow_updates(ref("a.b.C"))
        self.assertEqual(fake.calls, [["mask", "--system", "--remove", "a.b.C/x86_64/1"]])

    def test_allow_updates_pins_before_unmasking(self):
        fake = FakeFlatpak(mask=(0, "  a.b.*\n  a.b.C/x86_64/1\n", ""))
        with fake.patch(), self.assertRaisesRegex(RuntimeError, "wider pattern"):
            flatpak.allow_updates(ref("a.b.C"))
        self.assertLess(fake.calls.index(["pin", "--system", "runtime/a.b.C/x86_64/1"]),
                        fake.calls.index(["mask", "--system", "--remove", "a.b.C/x86_64/1"]))

    def test_protection_states(self):
        fake = FakeFlatpak(mask=(0, "  a.b.Full/x86_64/1\n  a.b.Mask/x86_64/1\n", ""),
                           pin=(0, "  runtime/a.b.Pin/x86_64/1\n  runtime/a.b.Full/x86_64/1\n", ""))
        with fake.patch():
            states = flatpak.list_protection([ref(n) for n in ("a.b.Full", "a.b.Pin", "a.b.Pin2", "a.b.Mask")])
        self.assertEqual(list(states.values()), ["full", "purge", "", "mask"])

    def test_patterns(self):
        for pattern, expected in (("a.b.C", True), ("a.b.*", True), ("runtime/a.b.C//1", True),
                                  ("a.b", False), ("a.b.C//2", False), ("app/a.b.C", False)):
            self.assertIs(flatpak.is_masked("a.b.C/x86_64/1", [pattern]), expected, pattern)


class UsageTests(unittest.TestCase):
    APPS = ("a.b.Krita/x86_64/stable\tp.Platform/x86_64/1\tsystem\tKrita\n"
            "a.b.Brave/x86_64/stable\tp.Platform/x86_64/1\tuser\tBrave\n")
    EXTENSIONS = {
        "a.b.Krita/x86_64/stable": ["p.Plugin"],
        "a.b.Brave/x86_64/stable": [],
        "p.Platform/x86_64/1": ["p.GL.nvidia-2-0", "p.GL.nvidia-1-0"],
        "p.Plugin/x86_64/1": ["p.Nested"],
    }

    def answer(self, *args):
        if args[0] == "--gl-drivers":
            return "nvidia-2-0\ndefault\nhost\n"
        if args[0] == "list":
            return self.APPS
        self.assertEqual(args[0], "info")
        return "".join(f"\nExtension: runtime/{e}/x86_64/1\n       ID: {e}\n"
                       for e in self.EXTENSIONS.get(args[-1], []))

    def test_usage(self):
        names = ("p.Platform", "p.Plugin", "p.Nested", "p.GL.nvidia-2-0",
                 "p.GL.nvidia-1-0", "p.Unused")
        with mock.patch.object(flatpak, "_run", side_effect=self.answer):
            usage = flatpak.list_usage([ref(n) for n in names])
        self.assertEqual({k.split("/")[0]: v for k, v in usage.items()}, {
            "p.Platform": ["Brave", "Krita"],
            "p.Plugin": ["Krita"],
            "p.Nested": ["Krita"],
            "p.GL.nvidia-2-0": ["Brave", "Krita"],
            "p.GL.nvidia-1-0": [],
            "p.Unused": [],
        })

    def test_unused_pins(self):
        names = ("p.Platform", "p.Unused", "p.Chosen", "p.Free", "p.Sdk")
        refs = [ref(n) for n in names]
        states = dict(zip(names, ("purge", "purge", "full", "", "purge")))
        usage = {r.ref: [] for r in refs} | {refs[0].ref: ["Krita"]}
        with mock.patch.object(flatpak, "list_all", return_value=refs), \
                mock.patch.object(flatpak, "list_usage", return_value=usage), \
                mock.patch.object(flatpak, "list_protection", return_value={
                    (r.ref, r.installation): states[r.id] for r in refs}):
            self.assertEqual([r.id for r in flatpak.list_unused_pins()], ["p.Unused"])

    def test_nvidia_is_kept_when_driver_is_unknown(self):
        self.assertFalse(flatpak.is_inactive_nvidia(ref("p.GL32.nvidia-1-0"), set()))
        self.assertFalse(flatpak.is_inactive_nvidia(ref("p.GL32.nvidia-1-0"), {"default"}))
        self.assertTrue(flatpak.is_inactive_nvidia(ref("p.GL32.nvidia-1-0"), {"nvidia-2-0"}))

    def test_dev_tools(self):
        self.assertTrue(flatpak.is_dev_tool(ref("org.gnome.Sdk")))
        self.assertTrue(flatpak.is_dev_tool(ref("org.gnome.Sdk.Locale")))
        self.assertFalse(flatpak.is_dev_tool(ref("org.gnome.Platform")))


class HistoryTests(unittest.TestCase):
    HISTORY = (
        "Dec 30 08:00:00\tuninstall\tapp/a.b.App/x86_64/stable\tuser\n"
        "Jan  2 21:35:45\tremove remote\t\tsystem\n"
        "Jan  3 06:24:19\tdeploy update\truntime/a.b.GL/x86_64/1.4\tsystem\n")

    def test_year_is_deduced_across_new_year(self):
        fake = FakeFlatpak(history=(0, self.HISTORY, ""))
        with fake.patch():
            operations = flatpak.list_history(now=datetime(2027, 1, 3, 12))
        self.assertEqual(operations, [
            (datetime(2026, 12, 30, 8), "uninstall", "app/a.b.App/x86_64/stable", "user"),
            (datetime(2027, 1, 2, 21, 35, 45), "remove remote", "", "system"),
            (datetime(2027, 1, 3, 6, 24, 19), "deploy update",
             "runtime/a.b.GL/x86_64/1.4", "system")])
        self.assertIn("--since=2026-01-08", fake.calls[0])

    def test_empty_history(self):
        with FakeFlatpak().patch():
            self.assertEqual(flatpak.list_history(), [])

    def test_unknown_date_is_ignored(self):
        self.assertIsNone(flatpak._parse_history_time("27 déc. 06:24", datetime(2027, 1, 3)))


class SizeTests(unittest.TestCase):
    def test_same_value_as_flatpak(self):
        self.addCleanup(i18n.set_language, i18n.get_language())
        for shown, size, en, fr in (
                ("512 bytes", 512, "512 B", "512 o"),
                ("999.96\u00a0kB", 999960, "1.0 MB", "1,0 Mo"),
                ("821.6\u00a0MB", 821600000, "821.6 MB", "821,6 Mo"),
                ("2,5 Go", 2500000000, "2.5 GB", "2,5 Go"),
                ("?", 0, "0 B", "0 o")):
            self.assertEqual(flatpak.parse_size(shown), size)
            i18n.set_language("en")
            self.assertEqual(flatpak.human_size(size), en)
            i18n.set_language("fr")
            self.assertEqual(flatpak.human_size(size), fr)


class UpdateTests(unittest.TestCase):
    def test_update_without_version_is_listed(self):
        fake = FakeFlatpak(
            remote_ls=(0, "app/a.b.App/x86_64/stable\t2.0\nruntime/a.b.GL/x86_64/1\n", ""),
            list=(0, "a.b.App/x86_64/stable\t1.0\tsystem\na.b.GL/x86_64/1\t\tsystem\n", ""))
        with fake.patch():
            updates, error = flatpak.list_updates()
        self.assertEqual(updates, [("app/a.b.App/x86_64/stable", "1.0", "2.0"),
                                   ("runtime/a.b.GL/x86_64/1", "?", "?")])
        self.assertEqual(error, "")

    def test_masked_updates_are_not_listed(self):
        def answer(*args):
            if args[0] == "list":
                return ("a.b.App/x86_64/stable\t1.0\tsystem\n"
                        "a.b.GL/x86_64/1\t\tsystem\n"
                        "a.b.Two/x86_64/1\t\tsystem\na.b.Two/x86_64/1\t\tuser\n")
            return {"--system": "  a.b.*\n", "--user": ""}[args[1]]

        out = "app/a.b.App/x86_64/stable\t2.0\nruntime/a.b.GL/x86_64/1\t\nruntime/a.b.Two/x86_64/1\t\n"
        with FakeFlatpak(remote_ls=(0, out, "")).patch(), \
                mock.patch.object(flatpak, "_run", side_effect=answer):
            updates, _error = flatpak.list_updates()
        self.assertEqual([u[0] for u in updates], ["runtime/a.b.Two/x86_64/1"])

    def test_failure_is_reported(self):
        with FakeFlatpak(remote_ls=(1, "", "error: no network")).patch():
            self.assertEqual(flatpak.list_updates(), ([], "error: no network"))


if __name__ == "__main__":
    unittest.main()
