# Development

## Build and test

Install Python 3.12+ and the .NET 9 SDK on Windows. From the repository root:

~~~powershell
dotnet build offset_feedback/ResolveOffsetFeedback.csproj -c Release
python -B -m unittest discover -p 'test_*.py'
~~~

The Python tests cover display rendering, routing, gesture handling, focus, USB worker recovery and protocol frames. A passing test suite confirms simulated behaviors. Hardware and live Resolve results are listed in [Compatibility](COMPATIBILITY.md).

Build the portable Windows x64 archive from PowerShell:

~~~powershell
.\Package.ps1 -Version 0.1.0-beta
~~~

The package includes the Python bridge, launcher and self-contained .NET feedback helper. Use the matching tagged source for the release. The source build and portable setup steps are in [Setup](SETUP.md).

## Code layout

- `element_resolve.py` starts the bridge and tracks the current Resolve connection.
- `element_hid.py`, `element_display.py` and `element_workers.py` handle USB input, OLED writes and per-module reconnects.
- `tangent_native.py` exchanges native Element messages with Resolve over the localhost connection.
- `element_focus.py` limits input to the matching foreground project. Follow mode waits for a stable verified window before rebinding to another project.
- `element_layout.py` and `element_workflow.py` map controls and organize the displays.
- `element_value_map.py` and `element_readout.py` choose and schedule numeric overlays. `offset_feedback/` reads visible Primaries values using Windows accessibility.
- `element_idle.py` draws the animations and restores the grading layout on wake. `element_settings.py` saves the animation preference to `%LOCALAPPDATA%\TangentMidi\ElementBridge\screens.json`.

The main bridge uses Resolve’s Tangent Devices Element profile. The standalone `mf_offset.py` and `eclipse_probe.py` entry points came from an earlier Mf-only protocol experiment with the JLCooper Eclipse CX profile. Normal setup uses `element_resolve.py` or the portable launcher.

When changing the layout, verify the native page before forwarding a move to a remapped control. Preserve foreground-project checks, the bound on queued input, and the ability to clear held controls on disconnect. Keep simulated and physical verification results distinct.
