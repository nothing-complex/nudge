import unittest

from element_workflow import MENU_A, MENU_B, MF_SOFTKEYS, native_menu, softkey_pulses


class ElementWorkflowTest(unittest.TestCase):
    def test_mixed_workflow_follows_physical_grid(self):
        self.assertEqual(
            [(key.label, key.menu_button, key.native_key) for key in MF_SOFTKEYS],
            [
                ("Prev Frame", MENU_A, 0), ("Next Frame", MENU_A, 1), ("Grab Still", MENU_B, 6),
                ("Prev Node", MENU_B, 9), ("Next Node", MENU_B, 10), ("Play Still", MENU_B, 7),
                ("Undo", MENU_A, 2), ("Redo", MENU_A, 5), ("Node OnOff", MENU_B, 4),
                ("Add Serial", MENU_B, 0), ("Add Par.", MENU_B, 1), ("Loop", MENU_A, 8),
            ],
        )

    def test_shortcut_uses_one_press_when_native_menu_is_confirmed(self):
        self.assertEqual(softkey_pulses(2, MENU_B), (6,))
        self.assertEqual(softkey_pulses(2, MENU_A), (18, 6))
        self.assertEqual(softkey_pulses(7), (12, 5))
        self.assertEqual(softkey_pulses(7, MENU_A), (5,))

    def test_native_menu_requires_exact_stock_title(self):
        self.assertEqual(native_menu(b"    Menu A    "), MENU_A)
        self.assertEqual(native_menu(bytes(byte | 0x80 for byte in b"  Menu   B  ")), MENU_B)
        self.assertIsNone(native_menu(b"Menu A unavailable"))
        self.assertIsNone(native_menu(b" " * 32))

    def test_stock_bank_preserves_native_keys_and_transport_is_outside_grid(self):
        self.assertEqual(tuple(softkey_pulses(i, stock=True) for i in range(12)),
                         tuple((i,) for i in range(12)))
        for index in (-1, 12, 13, 18):
            with self.subTest(index=index), self.assertRaises(ValueError):
                softkey_pulses(index)


if __name__ == "__main__":
    unittest.main()
