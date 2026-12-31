"""Tests de la lecture du fichier de configuration."""
import tempfile
import unittest
from pathlib import Path

from flattrim import config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "flattrim.yaml"

    def load(self, text):
        self.path.write_text(text, encoding="utf-8")
        return config.load(self.path)

    def test_round_trip(self):
        cfg = config.Config(language="fr")
        cfg.auto_update.hour = 0
        cfg.purge.keep_dev_tools = False
        cfg.notifications.updates = True
        config.save(cfg, self.path)
        self.assertEqual(config.load(self.path), cfg)

    def test_invalid_values_fall_back_one_by_one(self):
        cfg = self.load("auto_update: {enabled: 'false', hour: abc, schedule: daily}\n"
                        "purge: 12\nlanguage: de\nlog_dir: /ancien/reglage\n")
        expected = config.Config()
        expected.auto_update.schedule = "daily"
        self.assertEqual(cfg, expected)
        self.assertEqual(self.load("auto_update: {hour: 25}").auto_update.hour, 3)
        self.assertEqual(self.load("- une\n- liste\n"), config.Config())

    def test_unreadable_file_is_kept_aside(self):
        self.assertEqual(self.load("a: [1\n"), config.Config())
        self.assertEqual(self.path.with_name("flattrim.yaml.invalid").read_text(), "a: [1\n")
        self.assertEqual(config.load(self.path), config.Config())


if __name__ == "__main__":
    unittest.main()
