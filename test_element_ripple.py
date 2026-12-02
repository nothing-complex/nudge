import unittest
from unittest.mock import Mock, call

from element_layout import ElementLayout
from element_ripple import A_MASK, B_MASK


class RippleLayoutTests(unittest.TestCase):
    def setUp(self):
        self.host = Mock()
        self.layout = ElementLayout(self.host, Mock(), mark_edit=Mock(return_value="Marker"),
                                    jog_edit=Mock(), jump_edit=Mock(), reframe_edit=Mock(return_value=None),
                                    filter_edit=Mock())
        self.layout.ripple = True
        self.layout.set_active(True, 1)

    def report(self, buttons=0, deltas=(), now=1, **kwargs):
        self.layout.input("tk", {"buttons": buttons, "deltas": deltas}, now, **kwargs)

    def edit(self):
        self.layout.set_page("edit", 1)
        self.layout.set_active(True, 1)

    def test_color_keeps_native_controls_and_b_tap_or_fine(self):
        self.report(B_MASK, now=1.1)
        self.report(0, now=1.2)
        self.assertEqual(self.host.button.call_args_list, [call("tk", 7, True), call("tk", 7, False)])
        self.host.reset_mock()
        self.report(B_MASK, (0, 0, 20), 1.3)
        self.report(0, now=1.4)
        self.host.move_encoder.assert_called_once_with("tk", 2, 2)
        self.host.button.assert_not_called()
        self.report(A_MASK | 2, now=1.5)
        self.report(0, now=1.6)
        self.assertEqual(self.host.button.call_args_list,
                         [call("tk", 0, True), call("tk", 1, True), call("tk", 0, False), call("tk", 1, False)])

    def test_edit_markers_navigation_jog_and_filters(self):
        self.edit()
        self.report(2, (9, 0, -4, 0, 0, 5, 0, 0, 6), 1.1)
        self.layout.mark_edit.assert_called_with("timeline", "Blue", 1.1)
        self.layout.jog_edit.assert_called_with(9, False, 1.1)
        self.assertEqual(self.layout.jump_edit.call_args_list,
                         [call("cuts", -4, 1.1), call("markers", 5, 1.1), call("clip", 6, 1.1)])
        self.report(A_MASK, now=1.2)
        self.report(A_MASK | 64, (10,), 1.3)
        self.report(0, now=1.4)
        self.layout.mark_edit.assert_called_with("clip", "Pink", 1.3)
        self.layout.jog_edit.assert_called_with(10, True, 1.3)
        self.layout.filter_edit.assert_not_called()
        self.report(A_MASK, now=1.5)
        self.report(0, now=1.6)
        self.report(B_MASK, now=1.7)
        self.report(0, now=1.8)
        self.assertEqual(self.layout.filter_edit.call_args_list, [call("cuts"), call("markers")])

    def test_edit_reframe_preserves_marker_scope_and_rejects_stale_input(self):
        self.edit()
        self.report(B_MASK, (3, -4, 5, 6, 7, 8, 9, 10, 11), 1.1)
        self.assertEqual(self.layout.reframe_edit.call_args_list,
                         [call(index, delta, 1.1) for index, delta in
                          zip((1, 2, 0, 6, 7, 3, 8, 10, 4), (3, -4, 5, 6, 7, 8, 9, 10, 11))])
        self.layout.reframe_edit.reset_mock()
        self.report(B_MASK | 8, now=1.2)
        self.assertEqual(self.layout.reframe_edit.call_args_list, [call(6, None, 1.2), call(7, None, 1.2)])
        self.report(B_MASK, (5,), 1.8, captured_at=1.4)
        self.report(2, now=1.9)
        self.layout.mark_edit.assert_not_called()
        self.layout.jog_edit.assert_not_called()
        self.layout.filter_edit.assert_not_called()
        self.assertEqual(self.layout.reframe_edit.call_count, 2)

    def test_held_modifier_does_not_survive_focus_loss(self):
        self.edit()
        self.report(B_MASK, now=1.1)
        self.layout.set_active(False, 1.2)
        self.layout.set_active(True, 1.3)
        self.report(B_MASK, now=1.4)
        self.report(0, now=1.5)
        self.layout.filter_edit.assert_not_called()
        self.layout.reframe_edit.assert_not_called()
