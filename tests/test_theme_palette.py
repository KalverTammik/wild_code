"""Shared text tones (ui/theme_palette.py): moved out of three widgets and the filter unchanged."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if os.environ.get("QGIS_PREFIX_PATH"):
    sys.path.append(str(Path(os.environ["QGIS_PREFIX_PATH"]) / "python" / "plugins"))

from Kavitro_dev.ui import theme_palette

PLUGIN = Path(__file__).resolve().parents[1]


class ThemePaletteTest(unittest.TestCase):
    def test_the_tones_are_the_ones_the_widgets_had(self) -> None:
        self.assertEqual(theme_palette.text_tones(False), ("#24292e", "#6a737d"))
        self.assertEqual(theme_palette.text_tones(True), ("#d4d4de", "#9aa4b2"))

    def test_the_widgets_no_longer_carry_their_own_copy(self) -> None:
        for name in ("widgets/DataDisplayWidgets/ContactsWidget.py", "widgets/Tags/tag_chips.py",
                     "widgets/overflow_row.py"):
            with self.subTest(file=name):
                source = (PLUGIN / name).read_text(encoding="utf-8")
                self.assertIn("text_tones(", source)
                self.assertNotIn('"#9aa4b2" if dark', source)


if __name__ == "__main__":
    unittest.main()
