# Panel Beater

*Your tangent panels, but better.*

Panel Beater gives the Tangent Element set a grading layout for DaVinci Resolve on Windows. It reads the panels over USB, sends control input through Resolve’s native Tangent Devices Element profile, and shows Resolve’s labels and values on the panel displays.

**Beta.** Tested with DaVinci Resolve Studio 21.0.4.5 and a Tk, Mf, Kb and Bt set. Arbitrary OFX parameters are outside the supported controls. See [compatibility and test results](docs/COMPATIBILITY.md) for details.

- **Kb** puts common grading controls on Primary A and the rest on Primary B. Hold A while moving a control for finer changes.
- **Mf** puts Master Offset on the ring and keeps transport and node shortcuts nearby. The optional ball mapping adjusts RGB Offset.
- **Bt** opens tools in one press. Last Tool returns to the last tool you used after a stop on a Primary page.
- **Tk** keeps Lift, Gamma and Gain on the native wheels. Supported controls show actual values for four seconds after movement.

## Start on Windows

1. Install [Python 3.12 or newer](https://www.python.org/downloads/windows/) and unpack the **Windows x64 ZIP** from [Releases](https://github.com/nothing-complex/panel-beater/releases).
2. In Resolve, choose **Preferences → System → Control Panels → Tangent Devices Element**. Restart Resolve if you changed the setting. Exit Tangent Hub and connect your panels.
3. Run **Run-Panel-Beater.cmd** and bring your Resolve project to the foreground. Open **Color → Primaries** and use Color Wheels or Color Bars for live numeric feedback.

The ZIP includes the feedback helper and its .NET runtime. [Setup and command options](docs/SETUP.md) cover the source build, the optional Mf ball, and switching back to the factory layout.

| Guide | What it covers |
| --- | --- |
| [Setup](docs/SETUP.md) | Portable ZIP, source build, launch options and stopping |
| [Controls](docs/CONTROLS.md) | Panel layouts, shortcuts, RGB Offset and OLED feedback |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Connection, foreground checks and feedback |
| [Compatibility](docs/COMPATIBILITY.md) | Tested hardware, Resolve versions and outstanding checks |
| [Development](docs/DEVELOPMENT.md) | Code layout, builds, tests and the portable package |

## Panel controls

[![Panel Beater controls showing the Bt tools, Kb Primary pages, Mf transport banks, and Tk and Mf wheels](docs/panel-beater-controls.png)](docs/panel-beater-controls.png)

[Download the SVG](docs/panel-beater-controls.svg)

Panel Beater is an independent project. [GPL-3.0-or-later license](LICENSE) · [Changelog](CHANGELOG.md) · [Support Luka on Ko-fi](https://ko-fi.com/lukakauzlaric)
