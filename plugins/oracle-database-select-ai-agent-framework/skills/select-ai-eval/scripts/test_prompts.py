from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import prompts


class RevisionTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "revision"
        self.bundle = dict(role="## Rol\r\nEspañol", task="Read {query}",
                           tools={"Z": "Find", "A": "Inspect"}, process="sequential")

    def test_round_trip_order_and_no_overwrite(self):
        pin = prompts.export(self.folder, **self.bundle)
        actual = prompts.load(self.folder, expected=pin)
        self.assertEqual(actual, self.bundle)
        self.assertEqual(list(actual["tools"]), ["Z", "A"])
        with self.assertRaises(FileExistsError):
            prompts.export(self.folder, **self.bundle)

    def test_detect_changed_files_and_wrong_pin(self):
        pin = prompts.export(self.folder, **self.bundle)
        with self.assertRaises(ValueError):
            prompts.load(self.folder, expected="other")
        for f in self.folder.iterdir():
            original = f.read_bytes()
            f.write_bytes(original + b" ")
            with self.assertRaises(ValueError):
                prompts.load(self.folder, expected=pin)
            f.write_bytes(original)

    def test_order_changes_revision(self):
        pin = prompts.export(self.folder, **self.bundle)
        self.bundle["tools"] = dict(reversed(list(self.bundle["tools"].items())))
        self.assertNotEqual(pin, prompts.export(self.folder.parent / "other", **self.bundle))

    def test_invalid_revision(self):
        for bad in (dict(tools={}), dict(tools={"../x": "xx"}), dict(tools={"a": "one", "A": "two"}),
                    dict(role=""), dict(task=" "), dict(process="unknown")):
            with self.assertRaises(ValueError):
                prompts.export(self.folder, **{**self.bundle, **bad})
        self.assertFalse(self.folder.exists())


if __name__ == "__main__":
    unittest.main()
