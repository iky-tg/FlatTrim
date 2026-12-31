"""Tests du fichier des notes."""
import os
import tempfile
import unittest
from unittest import mock

from flattrim import notes
from flattrim.flatpak import Ref


def ref(installation="system"):
    return Ref("a.Sdk/x86_64/51", "a.Sdk", "x86_64", "51", 1, "runtime", installation)


class NotesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name})
        env.start()
        self.addCleanup(env.stop)

    def test_one_note_per_installation(self):
        self.assertEqual(notes.load(), {})
        self.assertEqual(notes.save(ref(), "  pour : Errands\n # été "), "pour : Errands # été")
        notes.save(ref("user"), "autre")
        self.assertEqual(notes.load(), {"system:a.Sdk/x86_64/51": "pour : Errands # été",
                                        "user:a.Sdk/x86_64/51": "autre"})
        notes.save(ref(), " ")
        self.assertEqual(notes.load(), {"user:a.Sdk/x86_64/51": "autre"})

    def test_unreadable_file_is_kept_aside(self):
        p = notes.default_path()
        p.parent.mkdir(parents=True)
        p.write_text("a: [1\n", encoding="utf-8")
        self.assertEqual(notes.load(), {})
        self.assertEqual(p.with_name("notes.yaml.invalid").read_text(), "a: [1\n")
        p.write_text("- 1\n", encoding="utf-8")
        self.assertEqual(notes.load(), {})
        p.write_text("x: 12\ny: ok\n", encoding="utf-8")
        self.assertEqual(notes.load(), {"y": "ok"})


if __name__ == "__main__":
    unittest.main()
