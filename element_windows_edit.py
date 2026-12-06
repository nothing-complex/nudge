"""Keep blocking Resolve SDK calls out of Nudge's input process on Windows."""

from multiprocessing import get_context

from element_edit import ResolveEditor
from element_focus import ResolveProjectWindow


def run_editor(pipe, jog_generation):
    window = ResolveProjectWindow()
    target = None
    request_generation = 0

    def focused(title):
        return target.title == title and window() == target

    def cancelled(motion):
        return motion.cancelled or jog_generation.value != request_generation

    editor = ResolveEditor(focused, cancelled=cancelled)
    with pipe:
        try:
            while True:
                method, target, request_generation, legacy, args = pipe.recv()
                editor.legacy_clip_at_playhead = legacy
                response = getattr(editor, method)(*args) if focused(target.title) else None
                pipe.send(response)
        except (EOFError, OSError):
            pass


class WindowsResolveEditor:
    def __init__(self, window, log):
        self.window = window
        self.log = log
        self.legacy_clip_at_playhead = False
        context = get_context("spawn")
        self.jog_generation = context.Value("Q", 0, lock=False)
        self.pipe, child = context.Pipe()
        self.process = context.Process(target=run_editor, args=(child, self.jog_generation), daemon=True)
        try:
            self.process.start()
        except BaseException:
            self.pipe.close()
            raise
        finally:
            child.close()

    def close(self):
        # An SDK call can still be waiting on Resolve when Nudge exits or changes sessions.
        if self.process.is_alive():
            self.process.terminate()
        self.process.join()
        self.pipe.close()
        self.process.close()

    def request(self, method, title, args, *, generation=0):
        target = self.window()
        if target is None or target.title != title:
            return None
        try:
            self.pipe.send((method, target, generation, self.legacy_clip_at_playhead, args))
            return self.pipe.recv()
        except (EOFError, OSError) as error:
            if not self.pipe.closed:
                self.log(f"Resolve Edit worker disconnected: {error}")
            return None

    def cancel_jog(self):
        self.jog_generation.value += 1

    def page(self, title):
        return self.request("page", title, (title,))

    def filter_options(self, title, expected, destination):
        return self.request("filter_options", title, (title, expected, destination))

    def jog(self, title, expected, motion):
        generation = self.jog_generation.value
        if motion.cancelled:
            return None
        return self.request("jog", title, (title, expected, motion), generation=generation)

    def reframe(self, title, expected, index, motion):
        return self.request("reframe", title, (title, expected, index, motion))

    def mark(self, scope, color, title, expected, expires):
        return self.request("mark", title, (scope, color, title, expected, expires))
