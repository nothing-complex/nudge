"""Exercise the foreground guard in an existing private, headless KWin 6 session."""
import os
from pathlib import Path
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@unittest.skipUnless(os.environ.get("NUDGE_TEST_VIRTUAL_KWIN") == "1", "needs private KWin test session")
class KDEDesktopTest(unittest.TestCase):
    def test_real_compositor_focus_switch_and_modal(self):
        from PyQt6.QtWidgets import QApplication, QDialog, QWidget
        from element_linux_kwin import KWinProject

        app = QApplication([])
        probe = KWinProject()
        self.addCleanup(probe.close)

        def expect(title):
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                app.processEvents()
                current = probe()
                if (current.title if current else None) == title:
                    return
                time.sleep(0.02)
            self.fail(f"Expected foreground {title!r}, last result {current!r}")

        title = "DaVinci Resolve Studio - Linux fixture"
        window = QWidget()
        window.setWindowTitle(title)
        window.show()
        expect(None)  # This is a Qt test process, even with a Resolve title.
        probe.executable = Path(sys.executable).resolve()
        expect(title)
        other = QWidget()
        other.setWindowTitle("Other app")
        other.show()
        expect(None)
        other.close()
        expect(title)
        modal = QDialog(window)
        modal.setWindowTitle(title)
        modal.setModal(True)
        modal.show()
        expect(None)
        modal.close()
        expect(title)
        window.close()


if __name__ == "__main__":
    unittest.main()
