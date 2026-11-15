import unittest

from element_value_map import ValueTarget, value_target


class ElementValueMapTests(unittest.TestCase):
    def test_grade_uses_remapped_value_in_the_physical_cell(self):
        self.assertEqual(value_target("kb", "Grade", 0, 3), ValueTarget(1, 0, ("contrast",)))
        self.assertEqual(value_target("kb", "Grade", 6, 0), ValueTarget(3, 0, ("lift_y",)))
        self.assertIsNone(value_target("kb", "Grade", 0))

    def test_native_primary_adjustments_use_native_order(self):
        self.assertEqual(value_target("kb", "Primary Adj", 2), ValueTarget(1, 2, ("temperature",)))
        self.assertEqual(value_target("kb", "Primary Adj", 4), ValueTarget(2, 1, ("mid_detail",)))
        self.assertIsNone(value_target("kb", "Primary Adj", 6))

    def test_tk_axes_share_one_cell_and_ring_shows_luma_only(self):
        gamma_ball = ValueTarget(1, 1, ("gamma_r", "gamma_g", "gamma_b"))
        self.assertEqual(value_target("tk", "Grade", 3), gamma_ball)
        self.assertEqual(value_target("tk", "Grade", 4), gamma_ball)
        self.assertEqual(value_target("tk", "Primary Adj", 5), ValueTarget(1, 1, ("gamma_y",)))
        self.assertEqual(value_target("tk", "Primary", 8), ValueTarget(1, 2, ("gain_y",)))

    def test_mf_master_offset_is_distinct_from_unassigned_axes(self):
        for bank in ("Grade", "Primary Adj", "Log"):
            with self.subTest(bank=bank):
                self.assertEqual(value_target("mf", bank, 2),
                                 ValueTarget(4, 0, ("offset_r", "offset_g", "offset_b")))
        self.assertIsNone(value_target("mf", "Primary Adj", 1))

    def test_log_targets_controls_shared_with_primaries(self):
        self.assertEqual(value_target("kb", "Log", 3),
                         ValueTarget(2, 0, ("offset_r", "offset_g", "offset_b")))
        self.assertEqual(value_target("kb", "Log", 6), ValueTarget(3, 0, ("contrast",)))
        self.assertIsNone(value_target("tk", "Log", 0))
        self.assertIsNone(value_target("kb", "Log", 8))
        self.assertIsNone(value_target("kb", "Log", 4))

    def test_unmapped_banks_or_axes_do_not_get_overlays(self):
        self.assertIsNone(value_target("kb", "Gallery/Wipe Position", 11))
        self.assertIsNone(value_target("tk", "Unrecognized", 2))
        self.assertIsNone(value_target("mf", "Curves", 2))
        self.assertIsNone(value_target("kb", "Primary", -1))
        self.assertIsNone(value_target("kb", "Primary", 1, -1))
        self.assertIsNone(value_target("tk", "Primary", 9))


if __name__ == "__main__":
    unittest.main()
