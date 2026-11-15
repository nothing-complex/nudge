import unittest

from element_workflow import native_menu_row


def native_line(label_bytes):
    return label_bytes.ljust(32)


def visible_slots(row):
    plain = bytes(byte & 0x7F for byte in row).decode("ascii")
    return tuple(plain[start:start + 10].strip() for start in (0, 11, 22))


class NativeMenuDisplayTests(unittest.TestCase):
    def test_live_kb_bt_and_mf_rows_keep_their_physical_slots(self):
        # Padded Resolve capture rows, plus Gallery's known bottom-right Wipe knob.
        for row, labels in (
            (b" Base Mem  Auto Color Switch TL", ("Base Mem", "Auto Color", "Switch TL")),
            (b"Base Mem Reset        Cursor On", ("Base Reset", "", "Cursor On")),
            (b"            Log >  Primary Adj >", ("", "Log >", "Prim B >")),
            (b"Saturation    Hue  Master Offset", ("Saturation", "Hue", "Offset")),
            (b"Highlights  Color Boost  Temp", ("Highlights", "Col Boost", "Temp")),
            (b"Master Offset", ("Offset", "", "")),
            (b"Wipe Position".rjust(32), ("", "", "Wipe Pos")),
            (b" Prev FM    Next FM      Undo", ("Prev FM", "Next FM", "Undo")),
            (b"", ("", "", "")),
        ):
            with self.subTest(row=row):
                boxed = native_menu_row(native_line(row))
                self.assertEqual(len(boxed), 32)
                self.assertEqual(visible_slots(boxed), labels)
                self.assertEqual(boxed[10], 32)
                self.assertEqual(boxed[21], 32)
                for start, label in zip((0, 11, 22), labels):
                    self.assertEqual([bool(byte & 0x80) for byte in boxed[start:start + 10]], [bool(label)] * 10)

    def test_highlighted_native_label_remains_distinct_inside_its_box(self):
        row = bytearray(native_line(b" Prev FM    Next FM      Undo"))
        row[12:19] = bytes(byte | 0x80 for byte in row[12:19])
        boxed = native_menu_row(bytes(row))
        self.assertEqual(visible_slots(boxed), ("Prev FM", "*Next FM", "Undo"))

    def test_unassigned_or_partially_highlighted_labels_keep_native_rendering(self):
        row_with_extra_labels = native_line(b" One    Two    Three    Four")
        highlighted_fragment = native_line(b" Prev \xc6M    Next FM      Undo")
        self.assertEqual(native_menu_row(row_with_extra_labels), row_with_extra_labels)
        self.assertEqual(native_menu_row(highlighted_fragment), highlighted_fragment)


if __name__ == "__main__":
    unittest.main()
