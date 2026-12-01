"""Exercise the Rocky foreground guard on a newly allocated virtual X11 display."""
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class X11DesktopTest(unittest.TestCase):
    def test_project_dialog_and_focus_loss(self):
        from Xlib import X, Xatom, display
        from element_linux_focus import X11Project
        server = subprocess.Popen(["Xvfb", "-displayfd", "1", "-nolisten", "tcp"],
                                  stdout=subprocess.PIPE, text=True)
        try:
            number = server.stdout.readline().strip()
            self.assertTrue(number.isdigit())
            # Xvfb has no desktop locker. Supply the two locker states explicitly.
            with patch.dict(os.environ, DISPLAY=":" + number), patch("element_linux_focus.ScreenLock") as locker:
                desktop = display.Display()
                probe = X11Project()
                locker.return_value.unlocked.return_value = True
            self.addCleanup(probe.close)
            self.addCleanup(desktop.close)
            root = desktop.screen().root
            window = root.create_window(0, 0, 50, 50, 0, X.CopyFromParent)
            other = root.create_window(0, 0, 50, 50, 0, X.CopyFromParent)
            window.map()
            other.map()
            atom = desktop.intern_atom
            root.change_property(atom("_NET_ACTIVE_WINDOW"), Xatom.WINDOW, 32, [window.id])
            window.change_property(atom("_NET_WM_WINDOW_TYPE"), Xatom.ATOM, 32,
                                   [atom("_NET_WM_WINDOW_TYPE_NORMAL")])
            window.change_property(atom("_NET_WM_PID"), Xatom.CARDINAL, 32, [os.getpid()])
            title = "DaVinci Resolve Studio - Linux fixture"
            window.change_property(atom("_NET_WM_NAME"), atom("UTF8_STRING"), 8, title.encode())
            window.set_input_focus(X.RevertToParent, X.CurrentTime)
            desktop.sync()
            self.assertIsNone(probe())  # A matching caption alone cannot arm routing.
            probe.executable = Path(sys.executable).resolve()
            self.assertEqual(probe().title, title)
            locker.return_value.unlocked.return_value = False
            self.assertIsNone(probe())
            locker.return_value.unlocked.return_value = True
            other.set_input_focus(X.RevertToParent, X.CurrentTime)
            desktop.sync()
            self.assertIsNone(probe())
            window.set_input_focus(X.RevertToParent, X.CurrentTime)
            window.set_wm_transient_for(other)
            desktop.sync()
            self.assertIsNone(probe())
        finally:
            # Close clients before stopping the test's own X server.
            self.doCleanups()
            server.terminate()
            server.wait(timeout=5)
            server.stdout.close()


if __name__ == "__main__":
    unittest.main()
