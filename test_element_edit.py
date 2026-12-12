from concurrent.futures import Future
from decimal import Decimal
import unittest
from unittest.mock import Mock, patch

from element_edit import EditSession, JogMotion, KnobMotion, ResolveEditor, ResolveView, frame_timecode, timecode_frames
import element_edit
from element_edit_controls import JogGesture
from element_layout import KB_A, TK_A, TK_B, ElementLayout, plain
from element_settings import JogResponse, Preferences
from element_workflow import MENU_A


def marker_store(target):
    markers = {}
    target.GetMarkers.return_value = markers

    def add(frame, color, name, note, duration, custom_data):
        markers[frame] = {"name": name, "color": color, "customData": custom_data}
        return True

    target.AddMarker.side_effect = add
    return markers


def mock_clip(kind):
    clip = Mock()
    clip.GetStart.return_value = 86430
    clip.GetEnd.return_value = 86530
    clip.GetDuration.return_value = 100
    clip.GetSourceStartFrame.return_value = 12
    clip.GetSourceEndFrame.return_value = 112
    clip.GetMediaPoolItem.return_value.GetClipProperty.return_value = "24"
    clip.GetUniqueId.return_value = kind
    clip.GetTrackTypeAndIndex.return_value = [kind, 1]
    marker_store(clip)
    return clip


class MarkerTests(unittest.TestCase):
    def setUp(self):
        self.resolve = Mock()
        self.resolve.GetCurrentPage.return_value = "edit"
        project = self.resolve.GetProjectManager.return_value.GetCurrentProject.return_value
        project.GetName.return_value = "Example"
        project.GetUniqueId.return_value = "project-1"
        self.timeline = project.GetCurrentTimeline.return_value
        self.timeline.GetUniqueId.return_value = "timeline-1"
        self.timeline.GetStartFrame.return_value = 86400
        self.timeline.GetEndFrame.return_value = 86700
        self.timeline.GetStartTimecode.return_value = "01:00:00:00"
        self.timeline.GetCurrentTimecode.return_value = "01:00:02:02"
        self.timeline.GetSetting.return_value = "24"
        self.timeline_markers = marker_store(self.timeline)
        self.title = "DaVinci Resolve Studio - Example"
        self.editor = ResolveEditor(lambda title: title == self.title, lambda: self.resolve, lambda: 1.0)
        self.view = self.editor.page(self.title)

    def test_timeline_marker_uses_timeline_offset_even_with_a_clip_selected(self):
        clip = mock_clip("video")
        self.timeline.GetSelectedClips.return_value = [clip]
        self.assertEqual(self.editor.mark("timeline", "Red", self.title, self.view, 1.5),
                         "Red timeline marker added")
        self.assertEqual(self.timeline_markers[50]["name"], "Timeline Marker")
        self.assertEqual(self.timeline_markers[50]["color"], "Red")
        clip.AddMarker.assert_not_called()

    def test_clip_marker_uses_trimmed_source_position_for_linked_video_and_audio(self):
        video, audio = mock_clip("video"), mock_clip("audio")
        video.GetLinkedItems.return_value = [audio]
        self.timeline.GetSelectedClips.return_value = [audio, video]
        self.assertEqual(self.editor.mark("clip", "Cyan", self.title, self.view, 1.5), "Cyan clip marker added")
        self.assertEqual(video.GetMarkers()[32]["name"], "Clip Marker")
        self.assertEqual(video.GetMarkers()[32]["color"], "Cyan")
        self.timeline.AddMarker.assert_not_called()
        audio.AddMarker.assert_not_called()

    def test_missing_clip_or_unsupported_timing_never_falls_back_to_timeline(self):
        self.timeline.GetSelectedClips.return_value = []
        self.timeline.GetItemListInTrack.return_value = []
        self.assertEqual(self.editor.mark("clip", "Blue", self.title, self.view, 1.5), "Select a clip at playhead")
        clip = mock_clip("video")
        clip.GetMediaPoolItem.return_value.GetClipProperty.return_value = "25"
        self.timeline.GetSelectedClips.return_value = [clip]
        self.assertEqual(self.editor.mark("clip", "Blue", self.title, self.view, 1.5), "Clip timing unsupported")
        self.timeline.AddMarker.assert_not_called()
        clip.AddMarker.assert_not_called()

    def test_legacy_playhead_target_drives_markers_clip_edges_and_reframe(self):
        clip = mock_clip("video")
        clip.GetTrackTypeAndIndex = None
        clip.GetSourceStartFrame = clip.GetSourceEndFrame = None
        clip.GetLeftOffset.return_value = 12
        clip.GetRightOffset.return_value = 38
        clip.GetMediaPoolItem.return_value.GetClipProperty.side_effect = {"FPS": "24", "Frames": "150"}.__getitem__
        self.timeline.GetSelectedClips = None
        self.timeline.GetTrackCount.return_value = 1
        self.timeline.GetIsTrackEnabled.return_value = True
        self.timeline.GetIsTrackLocked.return_value = False
        self.timeline.GetItemListInTrack.return_value = [clip]
        self.assertIsNone(self.editor.page(self.title).clip_id)

        self.editor.legacy_clip_at_playhead = True
        view = self.editor.page(self.title)
        self.assertEqual((view.clip_id, view.navigation_clip_id), ("video", "video"))
        self.assertEqual(self.editor.mark("clip", "Cyan", self.title, view, 1.5), "Cyan clip marker added")
        self.assertIn(32, clip.GetMarkers())
        self.timeline.SetCurrentTimecode.return_value = True
        self.editor.jog(self.title, view, JogMotion(1.5, destination="clip", steps=1))
        self.timeline.SetCurrentTimecode.assert_called_once_with("01:00:05:09")
        clip.GetProperty.side_effect = [0, 0, 0, 0.5]
        clip.SetProperty.return_value = True
        self.assertEqual(self.editor.reframe(self.title, view, 1, KnobMotion(1.5, ticks=0.5)), ("0.5", None))
        clip.SetProperty.assert_called_once_with("Pan", 0.5)

        self.timeline.GetItemListInTrack.return_value = [clip, mock_clip("overlay")]
        self.assertIsNone(self.editor.page(self.title).clip_id)
        self.timeline.GetItemListInTrack.return_value = [clip]
        self.timeline.GetSelectedClips = lambda: []
        # 1.3.2: with nothing selected the clip under the playhead is used, legacy option or not.
        self.editor.legacy_clip_at_playhead = False
        self.assertEqual(self.editor.page(self.title).clip_id, "video")

    def test_page_change_and_expired_request_prevent_writes(self):
        self.resolve.GetCurrentPage.side_effect = ["edit", "color"]
        self.assertEqual(self.editor.mark("timeline", "Blue", self.title, self.view, 1.5), "Edit position changed")
        self.assertEqual(self.editor.mark("timeline", "Blue", self.title, self.view, 1.0), "Marker request expired")
        self.timeline.AddMarker.assert_not_called()

    def test_tk_perspective_uses_documented_clip_properties_and_limits(self):
        clip = mock_clip("video")
        self.timeline.GetSelectedClips.return_value = [clip]
        self.timeline.GetIsTrackLocked.return_value = False
        props = {"Yaw": 1.4, "Pitch": -0.25}
        clip.GetProperty.side_effect = props.__getitem__

        def set_value(key, value):
            props[key] = value
            return True

        clip.SetProperty.side_effect = set_value
        target = self.editor.page(self.title)
        self.assertEqual(self.editor.reframe(self.title, target, 12, KnobMotion(1.5, ticks=100)), ("1.5", None))
        self.assertEqual(self.editor.reframe(self.title, target, 13, KnobMotion(1.5, reset=True)), ("0", None))
        self.assertEqual(props, {"Yaw": 1.5, "Pitch": 0.0})
        clip.SetProperty.reset_mock()
        second = mock_clip("video")
        second.GetUniqueId.return_value = "second-video"
        self.timeline.GetSelectedClips.return_value = [clip, second]
        self.assertEqual(self.editor.reframe(self.title, target, 12, KnobMotion(1.5, ticks=-10)),
                         (None, "Clip selection changed"))
        clip.SetProperty.assert_not_called()

    def test_no_overwrite_and_no_success_without_marker_readback(self):
        self.timeline_markers[50] = {"name": "Existing marker"}
        self.assertEqual(self.editor.mark("timeline", "Pink", self.title, self.view, 1.5),
                         "Marker already at this frame")
        self.timeline.AddMarker.assert_not_called()
        self.timeline_markers.clear()
        self.timeline.AddMarker.side_effect = None
        self.timeline.AddMarker.return_value = True
        self.assertEqual(self.editor.mark("timeline", "Pink", self.title, self.view, 1.5),
                         "Marker could not be confirmed")

    def test_drop_frame_skips_labels_without_skipping_actual_frames(self):
        rate = Decimal("29.97")
        first = timecode_frames("01:00:59;29", rate, True)
        self.assertEqual(timecode_frames("01:01:00;02", rate, True) - first, 1)
        self.assertEqual(timecode_frames("01:10:00;00", rate, True)
                         - timecode_frames("01:00:00;00", rate, True), 17982)
        self.assertEqual(frame_timecode(first + 1, rate, True), "01:01:00;02")
        self.assertEqual(frame_timecode(first, rate, True), "01:00:59;29")
        self.assertEqual(frame_timecode(-1, rate, True), "23:59:59;29")

    def test_jog_steps_and_clamps_to_the_timeline(self):
        def seek(timecode):
            self.timeline.GetCurrentTimecode.return_value = timecode
            return True

        self.timeline.SetCurrentTimecode.side_effect = seek
        self.assertEqual(self.editor.jog(self.title, self.view, JogMotion(1.5, frames=1)), "01:00:02:03")
        self.assertEqual(self.editor.jog(self.title, self.view, JogMotion(1.5, seconds=Decimal("0.25"))),
                         "01:00:02:09")
        self.assertEqual(self.editor.jog(self.title, self.view, JogMotion(1.5, seconds=1)), "01:00:03:09")
        self.assertEqual(self.editor.jog(self.title, self.view, JogMotion(1.5, frames=-200)), "01:00:00:00")
        self.assertEqual(self.editor.jog(self.title, self.view, JogMotion(1.5, seconds=30)), "01:00:12:12")

    def test_jog_drops_stale_motion_after_page_or_playhead_changes(self):
        self.resolve.GetCurrentPage.side_effect = ["edit", "color"]
        self.assertIsNone(self.editor.jog(self.title, self.view, JogMotion(1.5, frames=1)))
        self.resolve.GetCurrentPage.side_effect = None
        self.timeline.GetCurrentTimecode.side_effect = ["01:00:02:02", "01:00:05:02"]
        self.assertIsNone(self.editor.jog(self.title, self.view, JogMotion(1.5, frames=1)))
        self.assertIsNone(self.editor.jog(self.title, self.view, JogMotion(1, frames=1)))
        self.timeline.SetCurrentTimecode.assert_not_called()

    def test_ring_jog_reuses_observed_handle_and_checks_the_live_timeline(self):
        manager = self.resolve.GetProjectManager.return_value
        self.resolve.GetProjectManager.reset_mock()
        self.timeline.SetCurrentTimecode.return_value = True
        self.editor.jog(self.title, self.view, JogMotion(1.5, frames=1))
        self.resolve.GetProjectManager.assert_called_once_with()
        self.timeline.SetCurrentTimecode.assert_called_once_with("01:00:02:03")

        self.timeline.SetCurrentTimecode.reset_mock()
        other = Mock()
        other.GetUniqueId.return_value = "timeline-2"
        manager.GetCurrentProject.return_value.GetCurrentTimeline.return_value = other
        self.assertIsNone(self.editor.jog(self.title, self.view, JogMotion(1.5, frames=1)))
        self.timeline.SetCurrentTimecode.assert_not_called()
        other.SetCurrentTimecode.assert_not_called()

    def test_page_diagnostic_reports_the_page_without_opening_a_panel(self):
        for code, output, message in [(0, b"edit\r\n", "Edit page"), (0, b"color\n", "Color page"),
                                      (2, b"", "Local"), (1, b"", "Python 3.12")]:
            with patch.object(element_edit.subprocess, "run", return_value=Mock(returncode=code, stdout=output)) as run, \
                    patch("builtins.print") as show:
                self.assertEqual(element_edit.check_edit(), int(code != 0))
                self.assertIn(message, show.call_args.args[0])
                self.assertEqual(run.call_args.args[0][-1], "--read-page")
                self.assertEqual(run.call_args.kwargs["timeout"], 5)

    def test_failed_sdk_probe_keeps_native_library_out_of_the_bridge(self):
        element_edit.scripting_runtime_available.cache_clear()
        self.addCleanup(element_edit.scripting_runtime_available.cache_clear)
        with (patch.object(element_edit.subprocess, "run", return_value=Mock(returncode=1)) as probe,
              patch.object(element_edit, "scripting_module") as load):
            self.assertIsNone(element_edit.script_application())
            self.assertIsNone(element_edit.script_application())
            probe.assert_called_once()
            load.assert_not_called()

    def test_sdk_probe_can_recover_after_a_timeout(self):
        element_edit.scripting_runtime_available.cache_clear()
        self.addCleanup(element_edit.scripting_runtime_available.cache_clear)
        timeout = element_edit.subprocess.TimeoutExpired("element_edit.py", 4)
        with (patch.object(element_edit.subprocess, "run", side_effect=[timeout, Mock(returncode=0)]) as probe,
              patch.object(element_edit, "scripting_module") as load):
            self.assertIsNone(element_edit.script_application())
            load.assert_not_called()
            resolve = load.return_value.scriptapp.return_value
            self.assertIs(element_edit.script_application(), resolve)
            self.assertIs(element_edit.script_application(), resolve)
            self.assertEqual(probe.call_count, 2)

    def test_tk_targets_cuts_markers_and_the_selected_clip_edges(self):
        clip = mock_clip("audio")
        self.timeline.GetSelectedClips.return_value = [clip]
        cut = mock_clip("video")
        cut.GetStart.return_value = 86480
        cut.GetEnd.return_value = 86600
        self.timeline.GetTrackCount.return_value = 2
        self.timeline.GetIsTrackEnabled.side_effect = lambda _, track: track == 1
        self.timeline.GetItemListInTrack.return_value = [cut]
        self.timeline_markers.update({24: {}, 70: {}})
        self.timeline.SetCurrentTimecode.return_value = True
        target = self.editor.page(self.title)
        for destination, steps, expected in (
            ("cuts", 1, "01:00:03:08"), ("markers", -1, "01:00:01:00"),
            ("clip", -1, "01:00:01:06"), ("clip", 1, "01:00:05:09"),
        ):
            self.editor.jog(self.title, target, JogMotion(1.5, destination=destination, steps=steps))
            self.timeline.SetCurrentTimecode.assert_called_with(expected)
        self.timeline.GetItemListInTrack.assert_called_once_with("video", 1)

    def test_tk_filters_read_enabled_tracks_and_timeline_colors(self):
        first, second = mock_clip("video"), mock_clip("video")
        first.GetStart.return_value = 86480
        second.GetStart.return_value = 86500
        self.timeline.GetTrackCount.return_value = 3
        self.timeline.GetIsTrackEnabled.side_effect = lambda _, track: track != 3
        self.timeline.GetItemListInTrack.side_effect = lambda _, track: [first if track == 1 else second]
        self.timeline_markers.update({60: {"color": "Blue"}, 72: {"color": "Red"}, 96: {"color": "Red"}})
        self.timeline.SetCurrentTimecode.return_value = True
        self.assertEqual(self.editor.filter_options(self.title, self.view, "cuts"), (None, 1, 2))
        self.assertEqual(self.editor.filter_options(self.title, self.view, "markers"), (None, "Blue", "Red"))
        for motion, expected in (
            (JogMotion(1.5, destination="cuts", steps=1, track=1), "01:00:03:08"),
            (JogMotion(1.5, destination="cuts", steps=1, track=2), "01:00:04:04"),
            (JogMotion(1.5, destination="markers", steps=1, color="Red"), "01:00:03:00"),
        ):
            self.editor.jog(self.title, self.view, motion)
            self.timeline.SetCurrentTimecode.assert_called_with(expected)

    def test_kb_changes_and_resets_confirmed_clip_properties(self):
        clip = mock_clip("video")
        self.timeline.GetSelectedClips.return_value = [clip, mock_clip("audio")]
        self.timeline.GetIsTrackLocked.return_value = False
        values = {"ZoomX": 1.0, "ZoomY": 1.5, "Pan": -3, "CropTop": 8}
        clip.GetProperty.side_effect = values.__getitem__

        def write(key, value):
            values[key] = value
            return True

        clip.SetProperty.side_effect = write
        target = self.editor.page(self.title)
        self.assertEqual(self.editor.reframe(self.title, target, 1, KnobMotion(1.5, ticks=4)), ("1", None))
        self.assertEqual(self.editor.reframe(self.title, target, 7, KnobMotion(1.5, reset=True)), ("0", None))
        _, error = self.editor.reframe(self.title, target, 0, KnobMotion(1.5, ticks=7))
        self.assertIsNone(error)
        self.assertAlmostEqual(values["ZoomY"] / values["ZoomX"], 1.5)
        self.assertGreater(values["ZoomX"], 1)

    def test_kb_reads_clip_name_and_lock_and_applies_fractional_ticks(self):
        clip = mock_clip("video")
        clip.GetName.return_value = "Wide angle"
        self.timeline.GetSelectedClips.return_value = [clip]
        self.timeline.GetIsTrackLocked.return_value = True
        target = self.editor.page(self.title)
        self.assertEqual((target.clip_id, target.clip_name, target.clip_locked), ("video", "Wide angle", True))
        self.timeline.GetIsTrackLocked.return_value = False
        value = 0

        def write(_, desired):
            nonlocal value
            value = desired
            return True

        clip.GetProperty.side_effect = lambda _: value
        clip.SetProperty.side_effect = write
        self.assertEqual(self.editor.reframe(self.title, target, 1, KnobMotion(1.5, ticks=0.1)), ("0.1", None))
        clip.SetProperty.assert_called_once_with("Pan", 0.1)

    def test_edit_rotation_uses_negative_angles_for_clockwise_turns(self):
        clip = mock_clip("video")
        self.timeline.GetSelectedClips.return_value = [clip]
        self.timeline.GetIsTrackLocked.return_value = False
        values = {"RotationAngle": 0.0}
        clip.GetProperty.side_effect = values.__getitem__

        def write(key, desired):
            values[key] = desired
            return True

        clip.SetProperty.side_effect = write
        target = self.editor.page(self.title)

        self.assertEqual(self.editor.reframe(self.title, target, 3, KnobMotion(1.5, ticks=8)), ("-0.8", None))
        self.assertEqual(self.editor.reframe(self.title, target, 3, KnobMotion(1.5, ticks=-10)), ("0.2", None))
        self.assertEqual(self.editor.reframe(self.title, target, 3, KnobMotion(1.5, reset=True)), ("0", None))

    def test_kb_refuses_clip_changes_and_restores_partial_zoom(self):
        clip = mock_clip("video")
        self.timeline.GetSelectedClips.return_value = [clip]
        self.timeline.GetIsTrackLocked.return_value = False
        target = self.editor.page(self.title)
        values = {"ZoomX": 1.0, "ZoomY": 1.5}
        clip.GetProperty.side_effect = values.__getitem__

        def reject_second_axis(key, value):
            if key == "ZoomY":
                return False
            values[key] = value
            return True

        clip.SetProperty.side_effect = reject_second_axis
        self.assertEqual(self.editor.reframe(self.title, target, 0, KnobMotion(1.5, ticks=4)),
                         (None, "Resolve rejected adjustment"))
        self.assertEqual(values, {"ZoomX": 1.0, "ZoomY": 1.5})
        clip.SetProperty.reset_mock()
        self.timeline.GetIsTrackLocked.return_value = True
        self.assertEqual(self.editor.reframe(self.title, target, 0, KnobMotion(1.5, reset=True)),
                         (None, "Selected clip track is locked"))
        self.timeline.GetSelectedClips.return_value = []
        self.timeline.GetItemListInTrack.return_value = []
        self.assertEqual(self.editor.reframe(self.title, target, 0, KnobMotion(1.5, ticks=4)),
                         (None, "Clip selection changed"))
        clip.SetProperty.assert_not_called()


class FakeExecutor:
    def __init__(self):
        self.pending = []

    def submit(self, fn, *args):
        future = Future()
        self.pending.append((future, fn, args))
        return future

    def complete_next(self):
        future, fn, args = self.pending.pop(0)
        future.set_result(fn(*args))


class EditPageTests(unittest.TestCase):
    def test_kb_fine_modifier_and_tk_filters_have_edit_feedback(self):
        filter_edit = Mock()
        reframe = Mock(return_value=None)
        layout = ElementLayout(Mock(), Mock(), reframe_edit=reframe, filter_edit=filter_edit)
        layout.set_page("edit", 1)
        layout.set_active(True, 1)
        layout.set_reframe_selection("clip", "Café plate", locked=True)
        self.assertIn("Locked: Cafe plate", plain(layout.feedback("kb", 0, 0)))
        layout.set_reframe_selection("clip", "Café plate")
        layout.input("kb", {"buttons": 1 << KB_A, "deltas": (0, 1)}, 1.01)
        reframe.assert_called_with(1, 0.1, 1.01)
        self.assertIn("Fine: Cafe plate", plain(layout.feedback("kb", 0, 0)))
        layout.input("kb", {"buttons": 0, "deltas": ()}, 1.02, fresh=False)
        layout.input("kb", {"buttons": 0, "deltas": (0, 1)}, 1.03)
        reframe.assert_called_with(1, 1, 1.03)
        self.assertNotIn("Fine", plain(layout.feedback("kb", 0, 0)))
        for button in (TK_A, TK_B):
            layout.input("tk", {"buttons": 1 << button, "deltas": ()}, 1.04)
            layout.input("tk", {"buttons": 0, "deltas": ()}, 1.05)
        self.assertEqual([call.args for call in filter_edit.call_args_list], [("cuts",), ("markers",)])
        layout.set_navigation_filters(2, "Fuchsia")
        row = plain(layout.feedback("tk", 0, 1))
        self.assertIn("Cuts V2", row)
        self.assertIn("Fuchsia", row)

    def test_tk_rings_and_kb_turns_and_resets_use_edit_routing(self):
        jump = Mock()
        reframe = Mock(return_value=None)
        host = Mock()
        layout = ElementLayout(host, Mock(), jump_edit=jump, reframe_edit=reframe)
        layout.set_page("edit", 1)
        layout.set_active(True, 1)
        self.assertIn("Cuts", plain(layout.feedback("tk", 0, 1)))
        self.assertIn("Select one video clip", plain(layout.feedback("kb", 0, 0)))
        layout.set_reframe_selection("clip")
        for axes, destination in (((9, 8, -1), "cuts"), ((0, 0, 0, 0, 0, -1), "markers"),
                                  ((0,) * 8 + (-1,), "clip")):
            layout.input("tk", {"buttons": 0, "deltas": axes}, 1.1, captured_at=1.09)
            jump.assert_called_with(destination, -1, 1.09)
        layout.input("kb", {"buttons": 1 << 7, "deltas": (0, 0, 3)}, 1.2)
        self.assertEqual([call.args for call in reframe.call_args_list], [(7, None, 1.2), (2, 3, 1.2)])
        layout.show_reframe_feedback(2, "3.5", None, 1.3)
        self.assertIn("3.5", plain(layout.feedback("kb", 0, 1)))
        layout.set_reframe_selection("another clip")
        self.assertIn("Position Y", plain(layout.feedback("kb", 0, 1)))
        host.button.assert_not_called()

    def test_pending_jog_is_coalesced_and_runs_before_a_marker(self):
        executor = FakeExecutor()
        editor = Mock()
        editor.page.return_value = ResolveView("edit", "p", "t")
        editor.jog.return_value = "01:00:03:07"
        editor.mark.return_value = "Purple timeline marker added"
        pages = EditSession(executor, editor, Mock())
        pages.update("Example", 1.0)
        executor.complete_next()
        pages.update("Example", 1.01)
        pages.scrub(29, False, 1.02)
        pages.scrub(-29, False, 1.03)
        self.assertEqual(pages.request("timeline", "Purple", 1.05), "Adding marker...")
        executor.complete_next()
        editor.jog.assert_called_once_with(
            "Example", pages.view, JogMotion(1.03 + element_edit.JOG_RING_LIFETIME, frames=-1),
        )
        editor.mark.assert_not_called()
        executor.complete_next()
        self.assertEqual(pages.update("Example", 1.06), "Purple timeline marker added")
        self.assertEqual(pages.jog_timecode, "01:00:03:07")
        executor.complete_next()
        pages.scrub(29, False, 1.07)
        pages.update(None, 1.08)
        pages.update("Example", 1.09)
        executor.complete_next()
        pages.update("Example", 1.10)
        self.assertEqual(executor.pending, [])
        editor.jog.assert_called_once()

    def test_pending_jog_goes_ahead_of_periodic_selection_poll(self):
        executor = FakeExecutor()
        editor = Mock()
        editor.page.return_value = ResolveView("edit", "p", "t")
        editor.jog.return_value = "01:00:02:03"
        pages = EditSession(executor, editor, Mock())
        pages.update("Example", 1)
        executor.complete_next()
        pages.update("Example", 1.01)
        pages.scrub(29, False, 1.19)
        pages.update("Example", 1.2)
        self.assertEqual([job[1] for job in executor.pending], [editor.jog, editor.page])

    def test_backlogged_ring_motion_is_bounded_in_both_directions(self):
        pages = EditSession(FakeExecutor(), Mock(), Mock())
        pages.view = ResolveView("edit", "p", "t")
        for direction in (1, -1):
            pages.motion = None
            pages.scrub(direction * 127, False, 1)
            pages.scrub(direction * 127, False, 1.01)
            self.assertLessEqual(1, pages.motion.frames * direction)
            self.assertLessEqual(pages.motion.frames * direction, element_edit.JOG_MAX_PENDING_FRAMES)
            pages.scrub(direction * 127, True, 1.01)
            self.assertEqual(pages.motion.frames, 0)
            self.assertEqual(pages.motion.seconds, direction * 2)
            pages.scrub(-direction, False, 1.02)
            self.assertIsNone(pages.motion)

    def test_fast_ring_reports_keep_their_distance_while_a_seek_is_in_flight(self):
        executor = FakeExecutor()
        pages = EditSession(executor, Mock(), Mock())
        pages.view = ResolveView("edit", "p", "t")
        gesture = JogGesture(1, 1)
        gesture.turn(29, 1)
        pages.scrub(29, False, 1)
        pages.submit_jog(1)

        expected = 0
        for index in range(7):
            now = 1.02 + index * 0.02
            expected += gesture.turn(24, now)
            pages.scrub(24, False, now)

        self.assertGreater(expected, 12)
        self.assertLess(expected, element_edit.JOG_MAX_PENDING_FRAMES)
        self.assertEqual(pages.motion.frames, expected)
        self.assertEqual(len(executor.pending), 1)

    def test_transport_cancels_the_submitted_seek_and_remaining_ring_motion(self):
        executor = FakeExecutor()
        editor = Mock()
        editor.jog.return_value = "01:00:03:07"
        pages = EditSession(executor, editor, Mock())
        pages.title = "Example"
        pages.next_poll = 100
        pages.view = ResolveView("edit", "p", "t")
        pages.scrub(29, False, 1)
        pages.submit_jog(1)
        pages.scrub(29, False, 1.03)
        self.assertIsNotNone(pages.motion)
        submitted = pages.jog_result[3]
        pages.cancel_jog()
        self.assertTrue(submitted.cancelled)
        self.assertIsNone(pages.motion)
        self.assertIsNone(pages.ring_gesture)
        executor.complete_next()
        pages.update("Example", 1.1)
        self.assertIsNone(pages.jog_timecode)
        self.assertIsNone(pages.jog_result)

    def test_configured_fast_seek_limit_applies_in_both_directions(self):
        pages = EditSession(FakeExecutor(), Mock(), Mock())
        pages.view = ResolveView("edit", "p", "t")
        pages.apply_preferences(Preferences(jog=JogResponse(fast_seconds=0.5, fast_max_seconds=8)))
        for direction in (1, -1):
            pages.motion = None
            pages.scrub(direction * 30, True, 1)
            self.assertEqual(pages.motion.seconds, direction * 8)

    def test_tiny_ring_motion_and_direction_changes_wait_for_deliberate_input(self):
        pages = EditSession(FakeExecutor(), Mock(), Mock())
        pages.view = ResolveView("edit", "p", "t")
        pages.scrub(1, False, 1)
        pages.scrub(27, False, 1.04)
        self.assertIsNone(pages.motion)
        pages.scrub(1, False, 1.08)
        self.assertEqual(pages.motion.frames, 1)
        pages.scrub(-3, False, 1.12)
        self.assertIsNone(pages.motion)
        pages.scrub(-26, False, 1.4)
        self.assertIsNone(pages.motion)
        pages.scrub(-3, False, 1.44)
        self.assertEqual(pages.motion.frames, -1)

    def test_ring_curve_covers_more_distance_for_longer_and_faster_turns(self):
        def sweep(reports, interval):
            gesture = JogGesture(1, 0)
            total = 0
            for ordinal in range(reports):
                total += gesture.turn(10, ordinal * interval)
            return total

        self.assertEqual(sweep(2, 0.04), 0)
        self.assertEqual(sweep(3, 0.04), 1)
        quarter_turn = sweep(15, 0.045)
        half_turn = sweep(30, 0.045)
        quick_half_turn = sweep(30, 0.025)
        self.assertGreater(half_turn, 2 * quarter_turn)
        self.assertGreater(quick_half_turn, half_turn)

    def test_measured_nudge_range_gives_one_frame(self):
        for count in (29, 30, 33, 35, 55):
            with self.subTest(count=count):
                gesture = JogGesture(1, 0)
                total = 0
                for ordinal in range(count):
                    total += gesture.turn(1, ordinal * 0.04)
                self.assertEqual(total, 1)

    def test_ring_motion_expires_after_a_brief_wait(self):
        executor = FakeExecutor()
        pages = EditSession(executor, Mock(), Mock())
        pages.view = ResolveView("edit", "p", "t")
        pages.scrub(29, False, 1)
        pages.submit_jog(1.1)
        self.assertIsNone(pages.motion)
        self.assertEqual(executor.pending, [])

    def test_tk_rings_keep_separate_nudges_and_drop_old_direction(self):
        pages = EditSession(FakeExecutor(), Mock(), Mock())
        pages.view = ResolveView("edit", "p", "t")
        pages.jump("cuts", 15, 1)
        pages.jump("markers", 15, 1.01)
        self.assertIsNone(pages.motion)
        pages.jump("cuts", 14, 1.02)
        self.assertEqual((pages.motion.destination, pages.motion.steps), ("cuts", 1))
        pages.jump("cuts", -3, 1.03)
        self.assertIsNone(pages.motion)
        pages.jump("markers", 14, 1.04)
        self.assertEqual((pages.motion.destination, pages.motion.steps), ("markers", 1))

    def test_tk_sweeps_accelerate_and_bound_queued_targets(self):
        def sweep(reports, interval):
            gesture = JogGesture(1, 0)
            return sum(gesture.jump_steps(10, index * interval) for index in range(reports))

        self.assertEqual(sweep(3, 0.04), 1)
        quarter = sweep(15, 0.045)
        half = sweep(30, 0.045)
        self.assertGreaterEqual(quarter, 2)
        self.assertGreater(half, quarter)
        self.assertGreater(sweep(30, 0.025), half)

        pages = EditSession(FakeExecutor(), Mock(), Mock())
        pages.view = ResolveView("edit", "p", "t")
        for index in range(8):
            pages.jump("cuts", 127, 1 + index * 0.03)
        self.assertEqual(pages.motion.steps, 3)

    def test_tk_clip_ends_fire_once_per_gesture(self):
        pages = EditSession(FakeExecutor(), Mock(), Mock())
        pages.view = ResolveView("edit", "p", "t", navigation_clip_id="clip-1")
        pages.jump("clip", 29, 1)
        self.assertEqual(pages.motion.steps, 1)
        pages.motion = None
        pages.jump("clip", 90, 1.03)
        self.assertIsNone(pages.motion)
        pages.jump("clip", -29, 1.06)
        self.assertEqual(pages.motion.steps, -1)
        pages.jump("clip", -29, 1.3)
        self.assertEqual(pages.motion.steps, -1)
        self.assertGreater(pages.motion.start_deadline, 1.3)

    def test_tk_jump_drops_if_it_cannot_start_promptly(self):
        executor = FakeExecutor()
        pages = EditSession(executor, Mock(), Mock())
        pages.view = ResolveView("edit", "p", "t")
        pages.jump("cuts", 29, 1)
        pages.submit_jog(1.21)
        self.assertIsNone(pages.motion)
        self.assertEqual(executor.pending, [])

    def test_tk_filters_cycle_and_clear_a_queued_jump_for_the_old_filter(self):
        executor = FakeExecutor()
        editor = Mock()
        editor.page.return_value = ResolveView("edit", "p", "t")
        editor.filter_options.side_effect = [(None, 1, 2), (None, "Blue", "Red")]
        pages = EditSession(executor, editor, Mock())
        pages.update("Example", 1)
        executor.complete_next()
        pages.update("Example", 1.01)

        pages.jump("cuts", 29, 1.02)
        pages.cycle_filter("cuts")
        self.assertIsNone(pages.motion)
        pages.update("Example", 1.03)
        pages.jump("cuts", 29, 1.04)
        self.assertIsNone(pages.motion)
        executor.complete_next()
        pages.update("Example", 1.05)
        pages.jump("cuts", 29, 1.06)
        self.assertEqual(pages.motion.track, 1)

        pages.cycle_filter("markers")
        pages.cycle_filter("markers")
        pages.update("Example", 1.07)
        executor.complete_next()
        pages.update("Example", 1.08)
        pages.jump("markers", 29, 1.09)
        self.assertEqual(pages.motion.color, "Red")

    def test_only_fresh_mf_ring_motion_jogs_and_a_changes_speed(self):
        jog = Mock()
        layout = ElementLayout(Mock(), Mock(), jog_edit=jog)
        layout.set_page("edit", 1)
        layout.set_active(True, 1)
        layout.input("mf", {"buttons": 0, "deltas": (11, -2, 1)}, 1.1, captured_at=1.09)
        jog.assert_called_with(1, False, 1.09)
        layout.input("mf", {"buttons": 1 << MENU_A, "deltas": (0, 0, -2)}, 1.2)
        jog.assert_called_with(-2, True, 1.2)
        self.assertIn(b"~1/4 sec", layout.feedback("mf", 1, 3))
        layout.input("mf", {"buttons": 0, "deltas": (0, 0, -2)}, 1.3, fresh=False)
        self.assertIn(b"Variable jog", layout.feedback("mf", 1, 3))
        layout.input("mf", {"buttons": 0, "deltas": (11, -2, 0)}, 1.4)
        self.assertEqual(jog.call_count, 2)
        layout.show_jog_timecode("01:00:03:07")
        self.assertIn(b"01:00:03:07", layout.feedback("mf", 1, 1))
        layout.set_page("color", 1.5)
        self.assertIn(b"Master Offset", layout.feedback("mf", 1, 0))

    def test_edit_labels_and_buttons_follow_only_the_verified_page(self):
        executor = FakeExecutor()
        editor = Mock()
        editor.page.side_effect = [ResolveView("edit", "p", "t"), ResolveView("color")]
        editor.mark.return_value = "Blue timeline marker added"
        pages = EditSession(executor, editor, Mock())
        host = Mock()
        layout = ElementLayout(host, Mock(), mark_edit=pages.request)

        def tick(now):
            result = pages.update("Example", now)
            if layout.page != pages.page:
                layout.set_page(pages.page, now)
            layout.set_active(True, now)
            if result:
                layout.show_marker_status(result, now)

        def press(mask, now, fresh=True):
            layout.input("bt", {"buttons": mask, "deltas": ()}, now, fresh)

        tick(1.0)
        press(1, 1.01)
        self.assertEqual(layout.page, "paused")
        executor.complete_next()
        tick(1.1)
        self.assertIn("TL Blue", plain(layout.feedback("bt", 0, 1)))
        self.assertIn("Clip Blue", plain(layout.feedback("bt", 0, 3)))
        press(1, 1.11)
        self.assertEqual(executor.pending, [])
        press(0, 1.12)
        press(2, 1.13, fresh=False)
        self.assertEqual(executor.pending, [])
        press(0, 1.14)
        press(1, 1.15)
        press(1, 1.16)
        self.assertEqual(len(executor.pending), 1)
        executor.complete_next()
        editor.mark.assert_called_once_with("timeline", "Blue", "Example", pages.view, 1.65)
        tick(1.17)
        self.assertIn(b"Blue timeline marker added", layout.feedback("bt", 0, 0))
        self.assertIn("Clip Pink", plain(layout.feedback("bt", 0, 4)))
        executor.complete_next()
        tick(1.2)
        self.assertEqual(layout.page, "color")
        self.assertIn("Curves", plain(layout.feedback("bt", 0, 1)))
        press(0, 1.21)
        press(2, 1.22)
        self.assertEqual(executor.pending, [])
        self.assertEqual(editor.mark.call_count, 1)

    def test_each_palette_key_uses_its_displayed_scope_and_color(self):
        add = Mock(return_value="Adding marker...")
        host = Mock()
        layout = ElementLayout(host, Mock(), mark_edit=add)
        layout.set_page("edit", 1)
        layout.set_active(True, 1)
        palettes = {
            "bt": (("Blue", "Green", "Red", "Yellow", "Cyan", "Pink"),
                   (("TL Blue", "TL Green", "TL Red"),
                    ("TL Yellow", "TL Cyan", "TL Pink"),
                    ("Clip Blue", "Clip Green", "Clip Red"),
                    ("Clip Yel", "Clip Cyan", "Clip Pink"))),
            "mf": (("Purple", "Fuchsia", "Rose", "Sky", "Mint", "Sand"),
                   (("TL Purple", "TL Fuchsia", "TL Rose"),
                    ("TL Sky", "TL Mint", "TL Sand"),
                    ("Clip Purp", "Clip Fuchs", "Clip Rose"),
                    ("Clip Sky", "Clip Mint", "Clip Sand"))),
        }
        for panel, (colors, label_rows) in palettes.items():
            for row, labels in enumerate(label_rows):
                display = plain(layout.feedback(panel, 0, row + 1))
                for column, label in enumerate(labels):
                    self.assertEqual(display[column * 11:column * 11 + 10].strip(), label)
                    index = row * 3 + column
                    layout.input(panel, {"buttons": 1 << index, "deltas": ()}, 2)
                    add.assert_called_with("timeline" if row < 2 else "clip", colors[index % 6], 2)
                    layout.input(panel, {"buttons": 0, "deltas": ()}, 2)
        self.assertEqual(add.call_count, 24)
        host.button.assert_not_called()
        layout.input("mf", {"buttons": 1 << 13, "deltas": ()}, 3)
        host.button.assert_called_once_with("mf", 13, True)
        self.assertEqual(add.call_count, 24)
        layout.advance(5.1)
        self.assertIn(b"Edit - Markers", layout.feedback("bt", 0, 0))
        self.assertIn(b"Edit - More Markers", layout.feedback("mf", 0, 0))
