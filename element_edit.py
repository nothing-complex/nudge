"""Read Resolve's active page, jog the timeline and place markers."""

from dataclasses import dataclass, field, replace
from decimal import Decimal, InvalidOperation
from functools import cache
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from uuid import uuid4

from element_edit_controls import (
    JogGesture, REFRAME_CONTROLS, adjusted_values, cut_points, display_value, enabled_video_tracks, knob_values,
    marker_colors, selected_video, selection_for_navigation, step_between,
)
from element_settings import JogResponse


PAGE_POLL = 0.15
RETRY_POLL = 2.0
MARKER_LIFETIME = 0.5
JOG_LIFETIME = 0.2
JOG_RING_LIFETIME = 0.09
JOG_MAX_PENDING_FRAMES = 96
JOG_INTERVAL = 0.025
JOG_GESTURE_GAP = 0.2
JUMP_LIFETIME = 0.65
JUMP_MAX_PENDING = 3
REFRAME_LIFETIME = 0.35
EDIT_RESULT_POLL = 0.01
TIMECODE = re.compile(r"(\d{2}):(\d{2}):(\d{2})([:;])(\d{2,3})")
API_ERRORS = (AttributeError, ImportError, OSError, RuntimeError, SystemError, TypeError, ValueError)


@dataclass(frozen=True)
class ResolveView:
    page: str
    project_id: str | None = None
    timeline_id: str | None = None
    clip_id: str | None = field(default=None, compare=False)
    navigation_clip_id: str | None = field(default=None, compare=False)
    clip_name: str = field(default="", compare=False)
    clip_locked: bool = field(default=False, compare=False)


@dataclass(frozen=True)
class TimelineClock:
    timecode: str
    rate: Decimal
    drop: bool
    start: int
    offset: int


@dataclass
class JogMotion:
    expires: float
    frames: int = 0
    seconds: Decimal = Decimal(0)
    destination: str | None = None
    steps: int = 0
    track: int | None = None
    color: str | None = None
    start_deadline: float = float("inf")
    cancelled: bool = False


@dataclass
class KnobMotion:
    expires: float
    ticks: float = 0
    reset: bool = False


@cache
def scripting_module():
    if sys.platform == "linux":
        support = Path("/opt/resolve/Developer/Scripting")
    else:
        install = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData"))
        support = install / "Blackmagic Design" / "DaVinci Resolve" / "Support" / "Developer" / "Scripting"
    root = Path(os.environ.get("RESOLVE_SCRIPT_API", support))
    name = "DaVinciResolveScript"
    if name in sys.modules:
        return sys.modules[name]
    spec = spec_from_file_location(name, root / "Modules" / "DaVinciResolveScript.py")
    module = module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    # Blackmagic's loader replaces itself with the loaded extension.
    return sys.modules[name]


@cache
def scripting_runtime_available():
    # A native SDK fault can terminate Python before it raises an exception.
    # Probe in a disposable process so that grading and the tray stay available.
    check = subprocess.run(
        [sys.executable, "-B", str(Path(__file__).resolve())], stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return check.returncode == 0


def script_application():
    # A busy host can outlast the probe. Leave that result uncached so Edit can recover.
    try:
        available = scripting_runtime_available()
    except (OSError, subprocess.TimeoutExpired):
        return None
    if not available:
        return None
    return scripting_module().scriptapp("Resolve")


def check_edit():
    """Read the page once in a disposable process, without opening panels or changing Resolve."""
    print(f"Python {sys.version.split()[0]} ({sys.executable})")
    try:
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--read-page"],
                                capture_output=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        print("Resolve did not answer in time. Stop playback, close any dialogs and try again.")
        return 1
    page = result.stdout.decode("utf-8", "replace").strip()
    if result.returncode == 0 and page in {"media", "cut", "edit", "fusion", "color", "fairlight", "deliver", "photo"}:
        print(f"Resolve reports the {page.title()} page. Page detection is working.")
        return 0
    if result.returncode == 2:
        print("No active Resolve page. Open a Studio project and check that external scripting is set to Local.")
    else:
        print("Could not read the Resolve scripting interface. Check the Resolve installation and try Python 3.12.")
    return 1


def frame_rate(value):
    try:
        rate = Decimal(str(value).upper().removesuffix("DF").strip())
    except InvalidOperation as error:
        raise ValueError("Invalid frame rate") from error
    if not rate.is_finite() or not 1 <= rate <= 240:
        raise ValueError("Invalid frame rate")
    return rate


def timecode_frames(value, rate, drop):
    match = TIMECODE.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        raise ValueError("Invalid timeline timecode")
    hours, minutes, seconds, separator, frames = match.groups()
    hours, minutes, seconds, frames = map(int, (hours, minutes, seconds, frames))
    nominal = round(rate)
    if hours >= 24 or minutes >= 60 or seconds >= 60 or frames >= nominal:
        raise ValueError("Invalid timeline timecode")
    if not drop and separator != ";":
        return ((hours * 60 + minutes) * 60 + seconds) * nominal + frames
    if rate not in (Decimal("29.97"), Decimal("59.94"), Decimal("119.88")):
        raise ValueError("Unsupported drop frame rate")
    skipped = nominal // 15
    if minutes % 10 and seconds == 0 and frames < skipped:
        raise ValueError("Invalid drop frame timecode")
    total_minutes = hours * 60 + minutes
    return ((total_minutes * 60 + seconds) * nominal + frames
            - skipped * (total_minutes - total_minutes // 10))


def frames_per_day(rate, drop):
    nominal = round(rate)
    return timecode_frames(f"23:59:59:{nominal - 1:02}", rate, drop) + 1


def frame_timecode(frame, rate, drop):
    nominal = round(rate)
    frame %= frames_per_day(rate, drop)
    separator = ":"
    if drop:
        skipped = nominal // 15
        ten_minutes = 600 * nominal - 9 * skipped
        full_minute = 60 * nominal - skipped
        blocks, remainder = divmod(frame, ten_minutes)
        frame += skipped * (9 * blocks + max(0, (remainder - skipped) // full_minute))
        separator = ";"
    seconds, frames = divmod(frame, nominal)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}{separator}{frames:02}"


def timeline_clock(timeline):
    timecode = timeline.GetCurrentTimecode()
    start_code = timeline.GetStartTimecode()
    rate_text = timeline.GetSetting("timelineFrameRate")
    rate = frame_rate(rate_text)
    drop = "DF" in str(rate_text).upper() or ";" in start_code or ";" in timecode
    start = timecode_frames(start_code, rate, drop)
    offset = (timecode_frames(timecode, rate, drop) - start) % frames_per_day(rate, drop)
    return TimelineClock(timecode, rate, drop, start, offset)


def selected_clip(items, playhead):
    candidates = [item for item in items
                  if item.GetStart(True) <= playhead < item.GetEnd(True)]
    if len(candidates) == 1:
        return candidates[0]
    # Resolve often selects the video and its linked audio together.
    if len(candidates) > 1:
        video = [item for item in candidates if item.GetTrackTypeAndIndex()[0] == "video"]
        if len(video) == 1:
            item = video[0]
            group = {linked.GetUniqueId() for linked in (item.GetLinkedItems() or ())}
            group.add(item.GetUniqueId())
            if all(candidate.GetUniqueId() in group for candidate in candidates):
                return item
    return None


def clip_frame(clip, playhead, timeline_rate):
    start = clip.GetStart(True)
    duration = clip.GetDuration(True)
    media = clip.GetMediaPoolItem()
    if (not media or frame_rate(media.GetClipProperty("FPS")) != timeline_rate or start != int(start)
            or duration != int(duration) or duration <= 0):
        raise ValueError("Clip timing cannot be mapped")
    source_start_frame = getattr(clip, "GetSourceStartFrame", None)
    source_end_frame = getattr(clip, "GetSourceEndFrame", None)
    if callable(source_start_frame) and callable(source_end_frame):
        source_start, source_end = source_start_frame(), source_end_frame()
        if source_start < 0 or source_end - source_start not in (duration, duration - 1):
            raise ValueError("Clip timing cannot be mapped")
    else:
        # Older hosts expose trim offsets. Require the complete source length to
        # agree with both offsets and the timeline span before using them.
        source_start, right = clip.GetLeftOffset(True), clip.GetRightOffset(True)
        if (min(source_start, right) < 0 or source_start != int(source_start) or right != int(right)
                or source_start + duration + right != int(media.GetClipProperty("Frames"))):
            raise ValueError("Clip timing cannot be mapped")
    source_start = int(source_start)
    return source_start + playhead - int(start)


class ResolveEditor:
    """Use the SDK from one worker, including page and target checks at dispatch."""

    def __init__(self, focused, connect=script_application, clock=time.monotonic, *, owner=None, color=False,
                 cancelled=None):
        self.cancelled = cancelled or (lambda motion: motion.cancelled)
        self.focused = focused
        self.connect = connect
        self.clock = clock
        self.owner = owner
        self.color = color
        self.resolve = None
        self.cut_cache = None
        self.observed_target = None
        self.legacy_clip_at_playhead = False

    def selection(self, timeline):
        get_selected = getattr(timeline, "GetSelectedClips", None)
        if callable(get_selected):
            try:
                selection = get_selected()
            except (AttributeError, NotImplementedError):
                selection = None
            if selection:
                return selection, None
            # Nothing selected: use the clip under the playhead on the top enabled video track, so a
            # reframe or clip marker needs no mouse click first (1.3.2).
            fallback = True
        else:
            fallback = self.legacy_clip_at_playhead
        if not fallback:
            return (), None
        try:
            playhead = timeline.GetStartFrame() + timeline_clock(timeline).offset
            candidates = [
                (item, index) for index in enabled_video_tracks(timeline)
                for item in (timeline.GetItemListInTrack("video", index) or ())
                if item.GetStart(True) <= playhead < item.GetEnd(True)
            ]
        except (AttributeError, TypeError, ValueError):
            return (), None
        top = max((index for _, index in candidates), default=None)
        candidates = [candidate for candidate in candidates if candidate[1] == top]
        if len(candidates) != 1:
            return (), None
        item, index = candidates[0]
        return (item,), index

    def video_target(self, timeline):
        items, legacy_track = self.selection(timeline)
        video = items[0] if legacy_track is not None else selected_video(timeline, items)
        return video, ("video", legacy_track) if legacy_track is not None else (
            video.GetTrackTypeAndIndex() if video else None)

    def owns_target(self, title):
        return self.owner is None or self.owner(title)

    def can_write(self, title):
        return self.owns_target(title) and self.focused(title)

    def read(self, title, *, owner_checked=False):
        if not self.focused(title):
            return None, None
        if self.resolve is None:
            if not owner_checked and not self.owns_target(title):
                return None, None
            self.resolve = self.connect()
        if self.resolve is None:
            return None, None
        page = self.resolve.GetCurrentPage()
        if not page:
            self.resolve = None
            return None, None
        if page != "edit" and not (self.color and page == "color"):
            return ResolveView(page), None
        manager = self.resolve.GetProjectManager()
        project = manager.GetCurrentProject() if manager else None
        if not project or not title.endswith(" - " + project.GetName()):
            return None, None
        timeline = project.GetCurrentTimeline()
        return ResolveView(page, project.GetUniqueId(), timeline.GetUniqueId() if timeline else None), timeline

    def page(self, title):
        try:
            view, timeline = self.read(title, owner_checked=True) if self.owns_target(title) else (None, None)
        except API_ERRORS:
            self.resolve = None
            self.observed_target = None
            return None
        self.observed_target = (title, view, timeline) if timeline else None
        if timeline and view.page == "color":
            try:
                clip = timeline.GetCurrentVideoItem()
                clip_id = clip.GetUniqueId() if clip else None
                return replace(view, clip_id=clip_id if isinstance(clip_id, str) else None)
            except API_ERRORS:
                return view
        if timeline and view.page == "edit":
            try:
                items, legacy_track = self.selection(timeline)
                video = items[0] if legacy_track is not None else selected_video(timeline, items)
                clip = selection_for_navigation(items, video)
                name, locked = "", False
                if video:
                    name = video.GetName()
                    track = ("video", legacy_track) if legacy_track is not None else video.GetTrackTypeAndIndex()
                    locked = timeline.GetIsTrackLocked(*track) is not False
                return replace(view, clip_id=video.GetUniqueId() if video else None,
                               navigation_clip_id=clip.GetUniqueId() if clip else None,
                               clip_name=name if isinstance(name, str) else "", clip_locked=locked)
            except API_ERRORS:
                pass
        return view

    def filter_options(self, title, expected, destination):
        try:
            view, timeline = self.read(title)
            if view != expected or not timeline:
                return ()
            if destination == "cuts":
                return (None, *enabled_video_tracks(timeline))
            return (None, *marker_colors(timeline.GetMarkers() or {}))
        except API_ERRORS:
            return ()

    def navigate(self, view, timeline, clock, length, motion):
        start = timeline.GetStartFrame()
        if motion.destination == "clip":
            items, legacy_track = self.selection(timeline)
            clip = items[0] if legacy_track is not None else selection_for_navigation(items, selected_video(timeline, items))
            if not clip or clip.GetUniqueId() != view.navigation_clip_id:
                return clock.offset
            position = clip.GetStart() if motion.steps < 0 else clip.GetEnd() - 1
            return max(0, min(length, position - start))
        if motion.destination == "markers":
            markers = timeline.GetMarkers() or {}
            points = sorted({int(frame) for frame, marker in markers.items()
                             if 0 <= frame <= length and (motion.color is None or marker.get("color") == motion.color)})
        else:
            key = view, start, length, motion.track
            if self.cut_cache is None or key != self.cut_cache[0] or self.clock() >= self.cut_cache[1]:
                points = cut_points(timeline, start, length, motion.track)
                self.cut_cache = key, self.clock() + 0.3, points
            else:
                points = self.cut_cache[2]
        return step_between(points, clock.offset, motion.steps)

    def jog(self, title, expected, motion):
        if (self.cancelled(motion) or self.clock() >= min(motion.expires, motion.start_deadline)
                or not self.focused(title)):
            return None
        try:
            observed = self.observed_target
            if not motion.destination and observed and observed[:2] == (title, expected):
                # Use the observed handle for reads. The seek still revalidates the live target.
                _, view, timeline = observed
            else:
                view, timeline = self.read(title)
            if view != expected or view is None or view.page != "edit" or not timeline:
                return None
            clock = timeline_clock(timeline)
            length = timeline.GetEndFrame() - timeline.GetStartFrame()
            if not 0 <= clock.offset <= length:
                return None
            if motion.destination:
                offset = self.navigate(expected, timeline, clock, length, motion)
            else:
                step = motion.frames + round(motion.seconds * clock.rate)
                offset = max(0, min(clock.offset + step, length))
            if offset == clock.offset and motion.destination:
                return clock.timecode
            current_view, current_timeline = self.read(title)
            if current_view != expected or not current_timeline:
                return None
            if motion.destination == "clip":
                items, legacy_track = self.selection(current_timeline)
                clip = items[0] if legacy_track is not None else selection_for_navigation(
                    items, selected_video(current_timeline, items))
                if not clip or clip.GetUniqueId() != expected.navigation_clip_id:
                    return None
            if current_timeline.GetCurrentTimecode() != clock.timecode:
                return None
            if not self.can_write(title) or self.clock() >= motion.expires or self.resolve.GetCurrentPage() != "edit":
                return None
            if offset == clock.offset:
                return clock.timecode
            timecode = frame_timecode(clock.start + offset, clock.rate, clock.drop)
            if not self.cancelled(motion) and current_timeline.SetCurrentTimecode(timecode):
                return current_timeline.GetCurrentTimecode()
        except API_ERRORS:
            return None
        return None

    def reframe(self, title, expected, index, motion):
        knob = REFRAME_CONTROLS[index]
        if self.clock() >= motion.expires:
            return None, "Reframe request expired"
        try:
            view, timeline = self.read(title)
            if view != expected or not timeline:
                return None, "Edit timeline changed"
            clip, _ = self.video_target(timeline)
            if not clip or clip.GetUniqueId() != expected.clip_id:
                return None, "Clip selection changed"
            original = knob_values(clip, knob)
            desired = adjusted_values(knob, original, motion.ticks, motion.reset)
            current_view, current_timeline = self.read(title)
            if current_view != expected or not current_timeline:
                return None, "Edit timeline changed"
            target, track_index = self.video_target(current_timeline)
            if not target or target.GetUniqueId() != expected.clip_id:
                return None, "Clip selection changed"
            if current_timeline.GetIsTrackLocked(*track_index) is not False:
                return None, "Selected clip track is locked"
            if knob_values(target, knob) != original:
                return None, "Clip value changed in Resolve"
            if not self.can_write(title) or self.clock() >= motion.expires or self.resolve.GetCurrentPage() != "edit":
                return None, "Reframe request expired"
            try:
                for key, value in desired.items():
                    if target.GetProperty(key) != value and not target.SetProperty(key, value):
                        raise ValueError(f"Resolve rejected {key}")
                return display_value(knob_values(target, knob)), None
            except API_ERRORS:
                restored = True
                # Linked zoom can change both axes even if only one setter completed.
                for key, value in original.items():
                    try:
                        if target.GetProperty(key) != value and not target.SetProperty(key, value):
                            restored = False
                    except API_ERRORS:
                        restored = False
                if restored:
                    try:
                        restored = knob_values(target, knob) == original
                    except API_ERRORS:
                        restored = False
                return None, "Resolve rejected adjustment" if restored else "Check clip in Resolve"
        except API_ERRORS:
            return None, "Clip value unavailable"

    def mark(self, scope, color, title, expected, expires):
        if self.clock() >= expires:
            return "Marker request expired"
        try:
            return self.add_marker(scope, color, title, expected, expires)
        except API_ERRORS:
            return "Marker could not be confirmed"

    def add_marker(self, scope, color, title, expected, expires):
        view, timeline = self.read(title)
        if view != expected or view is None or view.page != "edit" or not timeline:
            return "Open an Edit timeline"
        clock = timeline_clock(timeline)
        timecode, rate, offset = clock.timecode, clock.rate, clock.offset
        playhead = timeline.GetStartFrame() + offset
        if playhead > timeline.GetEndFrame():
            return "Playhead outside timeline"

        target, frame = timeline, offset
        if scope == "clip":
            items, legacy_track = self.selection(timeline)
            target = selected_clip(items, playhead)
            if not target:
                return "Select a clip at playhead"
            if legacy_track is not None and (target.GetUniqueId() != expected.clip_id
                                             or timeline.GetIsTrackLocked("video", legacy_track) is not False):
                return "Clip target changed or locked"
            try:
                frame = clip_frame(target, playhead, rate)
            except ValueError:
                return "Clip timing unsupported"
        if frame in (target.GetMarkers() or {}):
            return "Marker already at this frame"

        current_view, current_timeline = self.read(title)
        if current_view != expected or not current_timeline or current_timeline.GetCurrentTimecode() != timecode:
            return "Edit position changed"
        if scope == "clip":
            items, current_legacy_track = self.selection(current_timeline)
            current_clip = selected_clip(items, playhead)
            if (not current_clip or current_clip.GetUniqueId() != target.GetUniqueId()
                    or current_legacy_track != legacy_track):
                return "Clip selection changed"
            if legacy_track is not None and current_timeline.GetIsTrackLocked("video", legacy_track) is not False:
                return "Clip target changed or locked"
            try:
                confirmed_frame = clip_frame(current_clip, playhead, rate)
            except ValueError:
                return "Clip timing changed"
            if confirmed_frame != frame:
                return "Clip timing changed"
        if not self.can_write(title) or self.clock() >= expires or self.resolve.GetCurrentPage() != "edit":
            return "Marker request expired"

        name = "Clip Marker" if scope == "clip" else "Timeline Marker"
        token = f"nudge:{uuid4()}"
        if target.AddMarker(frame, color, name, "", 1, token):
            marker = (target.GetMarkers() or {}).get(frame, {})
            if marker.get("customData") == token and marker.get("color") == color:
                return f"{color} {scope} marker added"
        return "Marker could not be confirmed"


class EditSession:
    """Keep page queries, jog requests and marker actions off the panel input loop."""

    def __init__(self, executor, editor, log, *, cancel_pending_jog=None):
        self.cancel_pending_jog = cancel_pending_jog
        self.executor = executor
        self.editor = editor
        self.log = log
        self.title = None
        self.epoch = 0
        self.view = None
        self.checked = False
        self.observed_page = False
        self.next_poll = 0.0
        self.page_query = None
        self.page_sampled_at = None
        self.marker = None
        self.motion = None
        self.ring_gesture = None
        self.navigation_gestures = {}
        self.jog_result = None
        self.next_jog = 0.0
        self.jog_timecode = None
        self.knobs = {}
        self.reframe_result = None
        self.reframe_feedback = None
        self.filters = {"cuts": None, "markers": None}
        self.filter_timeline = None
        self.filter_steps = {}
        self.filter_result = None
        self.jog_response = JogResponse()
        self.assignments = {}
        self.tk_layout = "standard"
        self.nav_response = JogResponse()
        self.navigation_spacing = 8
        self.fast_step = Decimal(str(self.jog_response.fast_seconds))
        self.fast_limit = Decimal(str(self.jog_response.fast_max_seconds))

    def apply_preferences(self, preferences):
        if self.tk_layout != preferences.tk_layout:
            self.tk_layout = preferences.tk_layout
            self.clear_navigation()
            self.knobs.clear()
        if self.editor.legacy_clip_at_playhead != preferences.legacy_clip_at_playhead:
            self.editor.legacy_clip_at_playhead = preferences.legacy_clip_at_playhead
            self.next_poll = 0.0
            self.clear_navigation()
            self.knobs.clear()
        if self.assignments != preferences.assignments:
            self.assignments = preferences.assignments
            self.clear_navigation()
            self.clear_ripple_motion()
        if self.jog_response != preferences.jog:
            self.jog_response = preferences.jog
            self.fast_step = Decimal(str(preferences.jog.fast_seconds))
            self.fast_limit = Decimal(str(preferences.jog.fast_max_seconds))
            self.ring_gesture = None
            if self.motion and self.motion.destination is None:
                self.motion = None
        if (self.nav_response, self.navigation_spacing) != (preferences.navigation, preferences.navigation_spacing):
            self.nav_response = preferences.navigation
            self.navigation_spacing = preferences.navigation_spacing
            self.clear_navigation()

    def clear_navigation(self):
        self.navigation_gestures.clear()
        self.filter_steps.clear()
        if self.motion and self.motion.destination is not None:
            self.motion = None

    def clear_ripple_motion(self):
        self.ring_gesture = None
        if self.motion and self.motion.destination is None:
            self.motion = None
        self.knobs.clear()

    def cancel_jog(self):
        self.motion = None
        self.ring_gesture = None
        self.navigation_gestures.clear()
        if self.jog_result:
            self.jog_result[3].cancelled = True
            if self.cancel_pending_jog is not None:
                self.cancel_pending_jog()

    @property
    def page(self):
        if self.view is not None:
            return self.view.page
        return "paused" if self.observed_page or not self.checked else "color"

    def update(self, title, now):
        self.reframe_feedback = None
        if title != self.title:
            self.title = title
            self.epoch += 1
            self.view = None
            self.page_sampled_at = None
            self.motion = None
            self.ring_gesture = None
            self.navigation_gestures.clear()
            self.knobs.clear()
            self.filter_steps.clear()
            self.jog_timecode = None
            self.next_poll = now
        if self.page_query and self.page_query[-1].done():
            epoch, started, query = self.page_query
            self.page_query = None
            if epoch == self.epoch:
                view = query.result()
                self.page_sampled_at = started if view else None
                if view != self.view:
                    self.motion = None
                    self.ring_gesture = None
                    self.navigation_gestures.clear()
                    self.jog_timecode = None
                    self.filter_steps.clear()
                if view and view.page == "edit" and view != self.filter_timeline:
                    self.filter_timeline = view
                    self.filters = {"cuts": None, "markers": None}
                if (view != self.view or (view and self.view and
                                          (view.clip_id, view.clip_locked) !=
                                          (self.view.clip_id, self.view.clip_locked))):
                    self.knobs.clear()
                if view and self.view and view.navigation_clip_id != self.view.navigation_clip_id:
                    self.navigation_gestures.pop("clip", None)
                    if self.motion and self.motion.destination == "clip":
                        self.motion = None
                self.view = view
                if not self.checked and self.view is None:
                    self.log("Edit controls unavailable. Check Local scripting and the Python setup."
                             + (" Run Run-Nudge.cmd --check-edit for details." if sys.platform == "win32" else ""))
                self.checked = True
                self.observed_page = self.observed_page or self.view is not None
                self.next_poll = now + (PAGE_POLL if self.view else RETRY_POLL)
        if self.jog_result and self.jog_result[2].done():
            epoch, view, seek, motion = self.jog_result
            self.jog_result = None
            if epoch == self.epoch and view == self.view and not motion.cancelled:
                result = seek.result()
                if isinstance(result, str) and TIMECODE.fullmatch(result):
                    self.jog_timecode = result
        message = None
        if self.marker and self.marker[2].done():
            epoch, view, marker = self.marker
            self.marker = None
            self.next_poll = now
            result = marker.result()
            self.log(result)
            if epoch == self.epoch and view == self.view:
                message = result
        if self.reframe_result and self.reframe_result[3].done():
            epoch, view, index, result = self.reframe_result
            self.reframe_result = None
            if epoch == self.epoch and view == self.view and view.clip_id == self.view.clip_id:
                self.reframe_feedback = index, *result.result()
        if self.filter_result and self.filter_result[4].done():
            epoch, view, destination, steps, query = self.filter_result
            self.filter_result = None
            if epoch == self.epoch and view == self.view:
                options = query.result()
                if options:
                    previous = self.filters[destination]
                    if previous in options:
                        self.filters[destination] = options[(options.index(previous) + steps) % len(options)]
                    else:
                        self.filters[destination] = options[(steps - 1) % len(options)]
        if self.filter_steps and not self.filter_result and not self.marker:
            destination = next(iter(self.filter_steps))
            steps = self.filter_steps.pop(destination)
            query = self.executor.submit(self.editor.filter_options, self.title, self.view, destination)
            self.filter_result = self.epoch, self.view, destination, steps, query
        if not self.jog_result and not self.marker and now >= self.next_jog:
            self.submit_jog(now)
        if title and not self.page_query and not self.marker and now >= self.next_poll:
            self.page_query = self.epoch, now, self.executor.submit(self.editor.page, title)
        if not self.reframe_result and not self.marker and not self.jog_result:
            self.submit_reframe(now)
        return message

    def input_wait(self, now, idle):
        if self.jog_result or self.reframe_result or self.marker:
            return min(idle, EDIT_RESULT_POLL)
        if self.motion is not None:
            return min(idle, max(0, self.next_jog - now))
        return idle

    def cycle_filter(self, destination):
        if self.page != "edit" or self.view.timeline_id is None:
            return
        self.filter_steps[destination] = self.filter_steps.get(destination, 0) + 1
        self.navigation_gestures.pop(destination, None)
        if self.motion and self.motion.destination == destination:
            self.motion = None

    def scrub(self, ticks, fast, now):
        if not ticks or self.page != "edit" or self.view.timeline_id is None:
            return
        ticks = -ticks if self.jog_response.inverted else ticks
        if fast:
            self.ring_gesture = None
            if (self.motion is None or self.motion.destination or self.motion.frames
                    or now >= self.motion.expires):
                self.motion = JogMotion(now + JOG_LIFETIME)
            seconds = self.motion.seconds + ticks * self.fast_step
            limit = self.fast_limit
            self.motion.seconds = max(-limit, min(limit, seconds))
            return

        direction = 1 if ticks > 0 else -1
        if self.motion and (self.motion.seconds or self.motion.frames * direction < 0):
            self.motion = None
        gesture = self.ring_gesture
        if gesture is None or gesture.direction != direction or now - gesture.last_at >= JOG_GESTURE_GAP:
            gesture = self.ring_gesture = JogGesture(direction, now, response=self.jog_response)
        frames = gesture.turn(abs(ticks), now)
        if frames:
            # Coalesce fresh movement while Resolve is busy, then bound the whole seek.
            if self.motion and not self.motion.destination and now < self.motion.expires:
                frames += abs(self.motion.frames)
            self.motion = JogMotion(
                now + JOG_RING_LIFETIME, frames=direction * min(frames, self.jog_response.max_frames),
            )

    def jump(self, destination, ticks, now):
        if not ticks or self.page != "edit" or self.view.timeline_id is None:
            return
        if (destination in self.filter_steps
                or (self.filter_result and self.filter_result[2] == destination)):
            return
        ticks = -ticks if self.nav_response.inverted else ticks
        direction = 1 if ticks > 0 else -1
        gesture = self.navigation_gestures.get(destination)
        if gesture is None or gesture.direction != direction or now - gesture.last_at >= JOG_GESTURE_GAP:
            gesture = self.navigation_gestures[destination] = JogGesture(direction, now, response=self.nav_response)
            if self.motion and self.motion.destination == destination:
                self.motion = None
        clip_end_sent = destination == "clip" and gesture.navigation_credit is not None
        steps = gesture.jump_steps(abs(ticks), now, self.navigation_spacing)
        if not steps or clip_end_sent:
            return
        self.ring_gesture = None
        if self.motion and self.motion.destination == destination and now < self.motion.start_deadline:
            steps += abs(self.motion.steps)
        self.motion = JogMotion(
            now + JUMP_LIFETIME, destination=destination,
            steps=direction * (1 if destination == "clip" else min(JUMP_MAX_PENDING, steps)),
            track=self.filters["cuts"] if destination == "cuts" else None,
            color=self.filters["markers"] if destination == "markers" else None,
            start_deadline=now + JOG_LIFETIME,
        )

    def submit_jog(self, now):
        motion, self.motion = self.motion, None
        if (motion is None or now >= min(motion.expires, motion.start_deadline)
                or not (motion.frames or motion.seconds or motion.steps)):
            return
        self.jog_result = self.epoch, self.view, self.executor.submit(
            self.editor.jog, self.title, self.view, motion,
        ), motion
        self.next_jog = now + JOG_INTERVAL

    def adjust(self, index, ticks, now):
        if self.page != "edit" or self.view.clip_id is None:
            return "Select one video clip"
        if self.view.clip_locked:
            return "Selected clip track is locked"
        motion = self.knobs.get(index)
        if ticks is None or motion is None or now >= motion.expires:
            motion = KnobMotion(now + REFRAME_LIFETIME, reset=ticks is None)
            self.knobs[index] = motion
        if ticks is not None:
            motion.ticks = max(-128, min(128, motion.ticks + ticks))
        return None

    def submit_reframe(self, now):
        for index, motion in tuple(self.knobs.items()):
            del self.knobs[index]
            if now < motion.expires and (motion.ticks or motion.reset):
                result = self.executor.submit(self.editor.reframe, self.title, self.view, index, motion)
                self.reframe_result = self.epoch, self.view, index, result
                break

    def request(self, scope, color, now):
        if self.marker:
            return "Marker in progress"
        if self.page != "edit" or self.view.timeline_id is None:
            return "Open an Edit timeline"
        self.submit_jog(now)
        expires = now + MARKER_LIFETIME
        self.marker = self.epoch, self.view, self.executor.submit(
            self.editor.mark, scope, color, self.title, self.view, expires,
        )
        return "Adding marker..."


if __name__ == "__main__":
    try:
        resolve = scripting_module().scriptapp("Resolve")
        page = resolve.GetCurrentPage() if resolve else None
        if sys.argv[1:] == ["--read-page"]:
            if not page:
                raise SystemExit(2)
            print(page)
    except API_ERRORS:
        raise SystemExit(1)
