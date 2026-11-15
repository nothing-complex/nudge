import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from element_settings import load_screensaver, save_screensaver


class ElementSettingsTests(unittest.TestCase):
    def test_disabled_setting_survives_reload_and_can_be_reenabled(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "settings" / "screens.json"
            self.assertTrue(load_screensaver(path))
            save_screensaver(path, False)
            self.assertFalse(load_screensaver(path))
            save_screensaver(path, True)
            self.assertTrue(load_screensaver(path))
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_invalid_setting_falls_back_to_default(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "screens.json"
            path.write_text(json.dumps({"screensaver": "false"}), encoding="utf-8")
            self.assertTrue(load_screensaver(path))
            path.write_bytes(b"\xff")
            self.assertTrue(load_screensaver(path))
