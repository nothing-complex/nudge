"""Checks on Run-Nudge.cmd's Python selection.

The batch file can't run on non-Windows test machines, so these tests read it
and model the parts that decide which Python is used.
"""
from pathlib import Path
import re
import unittest

SCRIPT = (Path(__file__).resolve().parent / "Run-Nudge.cmd").read_text(encoding="ascii")

# The Python install manager's ERROR_NO_MATCHING_INSTALL (0xA0000004) as cmd sees it.
NO_MATCHING_INSTALL = 0xA0000004 - (1 << 32)


def subroutine(name):
    lines = SCRIPT.splitlines()
    start = lines.index(f":{name}") + 1
    body = []
    for line in lines[start:]:
        if line.startswith(":"):
            break
        body.append(line.strip())
    return body


def errorlevel_test(line, code):
    """Evaluate a cmd 'if [not] errorlevel N' condition for an exit code."""
    match = re.fullmatch(r"if (not )?errorlevel (-?\d+) exit /b 0", line)
    if not match:
        return None
    result = code >= int(match.group(2))
    return not result if match.group(1) else result


def probe_rejects(check_lines, code):
    return any(errorlevel_test(line, code) for line in check_lines)


class WindowsLauncherTests(unittest.TestCase):
    def probe_checks(self):
        body = subroutine("probe_python")
        probes = [i for i, line in enumerate(body) if line.startswith("%nudge_candidate%")]
        self.assertEqual(len(probes), 2, "expected a version probe and a Tcl/Tk probe")
        checks = []
        for index in probes:
            following = []
            for line in body[index + 1:]:
                if errorlevel_test(line, 0) is None:
                    break
                following.append(line)
            checks.append(following)
        return checks

    def test_each_probe_rejects_failed_candidates_including_negative_exit_codes(self):
        for checks in self.probe_checks():
            self.assertTrue(checks, "probe has no exit code check")
            self.assertFalse(probe_rejects(checks, 0))
            for code in (1, 9009, -1, NO_MATCHING_INSTALL):
                with self.subTest(code=code):
                    self.assertTrue(probe_rejects(checks, code))

    def test_python_312_is_preferred_before_any_python_3(self):
        candidates = re.findall(r'set "?nudge_candidate=([^"\r\n]+)', SCRIPT)
        self.assertEqual(candidates[0], "py.exe -V:3.12")
        first_generic = candidates.index("py.exe -V:3")
        self.assertTrue(all("3.12" in c or "%%" in c for c in candidates[:first_generic]))
        self.assertIn("pymanager.exe exec -V:3", candidates[first_generic:])
        self.assertIn("Python3*", SCRIPT)

    def test_missing_python_and_missing_tk_keep_distinct_exit_codes(self):
        self.assertIn("exit /b 20", SCRIPT)
        self.assertIn("exit /b 21", SCRIPT)

    def test_user_bin_before_generic_python_and_diagnostics_use_tray_runtime(self):
        self.assertLess(SCRIPT.index(r"%USERPROFILE%\.local\bin\python3.12.exe"), SCRIPT.index('py.exe -V:3"'))
        self.assertIn('if /i "%~1"=="--check-edit" set "nudge_needs_tk=1"', SCRIPT)
        self.assertIn('if /i "%~1"=="--check-edit" goto check_edit', SCRIPT)


if __name__ == "__main__":
    unittest.main()
