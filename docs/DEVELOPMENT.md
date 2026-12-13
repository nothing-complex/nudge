# Development

Nudge uses the Python standard library, Windows APIs and a small .NET feedback helper. Install Python 3.12+ with Tcl/Tk and the .NET 10 SDK on Windows. From the repository root in PowerShell:

~~~powershell
dotnet build offset_feedback/ResolveOffsetFeedback.csproj -c Release
python -B -m unittest discover -p 'test_*.py'
.\Run-Nudge.cmd
~~~

The tests cover OLED rendering, focus, routing, native protocol messages, Edit controls, gesture handling, settings and USB recovery. See [Compatibility](COMPATIBILITY.md) for the distinction between those tests and live hardware verification.

## Test on Linux

For the Linux build, see [Linux setup](../linux/README.md). Run `python3 -B -m unittest discover` from the repository root. The Linux tests cover hidraw framing and timeouts, exclusive access to settings, IPv4 and IPv4-mapped socket ownership, and simulated native panel motion with foreground and page changes. Run the two desktop checks separately.

- `python3 -B linux/check_x11.py` starts a private Xvfb server, exercises X11 focus and transient-window checks, then stops the server. It supplies simulated desktop-lock states. To exercise the Settings save/reload test, run the unit suite with `DISPLAY` set to a private X display and `NUDGE_TEST_VIRTUAL_X11=1`.
- In a private Plasma 6 Wayland session with an unlocked screen, session D-Bus, PyQt6 and dbus-next, run `NUDGE_TEST_VIRTUAL_KWIN=1 python3 -B linux/check_kwin.py`. This opens a test project window, another window and a modal dialog in the compositor. It exercises the real KWin adapter. The test process stands in for Resolve.

## Package the Windows release

Install [NSIS](https://nsis.sourceforge.io/Download), CMake 3.21+ and Visual Studio 2022 with the Desktop development with C++ workload and Windows SDK. Pass the root folder of NSIS, which contains `makensis.exe` and `COPYING`.

~~~powershell
.\Package.ps1 -Version 1.3.10 -NsisDirectory 'C:\Tools\NSIS'
~~~

The script builds the Windows x64 launcher and self-contained .NET feedback helper, makes the installer and portable ZIP from one file set, verifies each ZIP entry, and writes hashes for the three assets. The source archive includes the Windows and Linux packaging recipes. [Windows setup](SETUP.md) · [Build the Linux RPM](../linux/README.md#rebuild-the-rpm)

## Advanced launch options

In stock Capture One mode, `--capture-one-layout PATH` overrides Kb positions for selected banks. The file is a JSON object keyed by **Exposure**, **3-Way**, **Skin Tone** or **Finishing**. Each array replaces that bank’s Kb row order from top left to bottom right. Use up to twelve entries, each a key from `PARAMETERS` in [element_capture_one_stock.py](../element_capture_one_stock.py) or `null` for an empty position. Banks omitted from the file keep their standard layout.

For example, to put Exposure, Contrast and Saturation on the top row only, save `{"Exposure":["exposure","contrast","saturation"]}` as `capture-layout.json`. Exit the tray app before running a diagnostic session.

~~~powershell
.\Run-Nudge.cmd --follow-project --capture-one-stock --capture-one-layout .\capture-layout.json
~~~

`--capture-one` selects the optional Spektrafilm development connection, which requires the separate host adapter. For standard Capture One, use `--capture-one-stock` or choose **Stock Capture One** in [Settings](SETTINGS.md#capture-one).

## Code layout

- `element_resolve.py` starts the bridge and manages foreground ownership. `element_focus.py` identifies the recognized editor and project.
- `element_hid.py`, `element_display.py` and `element_workers.py` handle USB input, OLED writes and per-module reconnects.
- `tangent_native.py` and `tangent_managed.py` carry the native Resolve and stock Capture One traffic, respectively.
- `element_layout.py` and `element_workflow.py` map the Resolve Color controls. `element_edit.py` and `element_edit_controls.py` handle Edit. `element_capture_one_stock.py` maps stock Capture One.
- On Windows, `element_windows_edit.py` runs Edit scripting calls in a separate process. Resolve 20 can block those calls during playback. The main process still reads panel input and delivers transport commands to the verified foreground window.
- `element_assignments.py` publishes the same control and action choices to Settings, profile validation and live routing. Reuse an existing verified action when adding a choice. Assignments from Settings take precedence over a diagnostic Capture One Kb layout file for the assigned positions.
- `element_readout.py` and `element_value_map.py` schedule numeric overlays. `offset_feedback/` reads the visible Resolve Primaries values through Windows accessibility.
- `element_tray.py` and `element_preferences_window.py` implement the tray and Settings. `element_settings.py` saves preferences under `%LOCALAPPDATA%\TangentMidi\ElementBridge\screens.json`. `element_settings_assets.py` holds the Settings icons as embedded PNG data, and `element_settings_assets_hidpi.py` the same images at 1.5x and 2x for scaled displays; regenerate both with `python tools/build_settings_assets.py` (needs `cairosvg`, development only).
- `element_motion.py` handles adjustable control response. `element_patterns.py` provides the shared animation frames. `element_idle.py` schedules playback and restores the active layout when the panels wake.

Keep the active host and editor target verified before forwarding a move. Preserve fractional deltas, bounded input queues, and the ability to clear stale moves and held controls on target changes or disconnect.
