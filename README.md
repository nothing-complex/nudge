<img src="docs/nudge-logo.png" width="72" height="72" alt="">

# Nudge

*Your tangent panels, but better.*

Nudge gives the Tangent Element set a grading layout for DaVinci Resolve on Windows. It reads the panels over USB, sends control input through Resolve’s native Tangent Devices Element profile, and shows Resolve’s labels and values on the panel displays.

> **Help fund Capture One development**
>
> I develop with an older version of Capture One, and a monthly subscription is outside the project budget. Donations go toward a current perpetual licence so I can keep testing and updating Nudge on recent Capture One builds.
>
> [Contribute on Ko-fi](https://ko-fi.com/lukakauzlaric)

**Beta.** Tested with DaVinci Resolve Studio 21.0.4.5 and a Tk, Mf, Kb and Bt set. Arbitrary OFX parameters are outside the supported controls. See [compatibility and test results](docs/COMPATIBILITY.md) for details.

## Start on Windows

The public Windows download is **Panel Beater v0.1.0-beta**, the Resolve beta described below.

1. Install [Python 3.12 or newer](https://www.python.org/downloads/windows/). Download the file ending in **`-win-x64.zip`** from [Releases](https://github.com/nothing-complex/nudge/releases) and extract it.
2. Plug in your Element panels by USB. In Resolve, go to **Preferences → System → Control Panels** and select **Tangent Devices Element**. If you changed the setting, save it and close Resolve so it takes effect when you reopen it.
3. Exit **Tangent Hub** from the Windows system tray so Panel Beater can connect to the panels. Double-click **Run-Panel-Beater.cmd** in the extracted folder and keep its window open while you grade.
4. Open Resolve and load a project. If Resolve is already open, switch back to its project window.

**You can start Panel Beater before or after Resolve.** Panel Beater waits for Resolve to connect and the controls activate when your project window is in front. If the console still says **Waiting for Resolve** after your project is open, restart Resolve with Panel Beater running.

## Try the panels

On Resolve’s **Color** page, open **Primaries → Color Wheels**. Turn the top-left knob on the **Kb**. Contrast should change in Resolve, and the panel should show the value for about four seconds before returning to the label. **Color Bars** also supports live values.

- **Kb knobs** give you two pages of grading controls. Tap **A** or **B** to switch pages. Hold **A** while turning a knob for finer adjustment.
- **Tk wheels** control Lift, Gamma and Gain. The **Mf ring** controls Master Offset on Primary A, Primary B and Log. The Mf also has Undo, Redo and playback shortcuts. [Optional Mf ball setup for RGB Offset](docs/SETUP.md#launch-options)
- **Bt buttons** open tools like Curves, Windows and Gallery. **Last Tool** takes you back to the tool you were using after a quick adjustment on a Primary page.

To return to the factory layout, press **Ctrl+C** in the Panel Beater window and reopen Tangent Hub. [Troubleshooting](docs/TROUBLESHOOTING.md)

| Guide | What it covers |
| --- | --- |
| [Setup](docs/SETUP.md) | Portable ZIP, source build, launch options and stopping |
| [Controls](docs/CONTROLS.md) | Panel layouts, shortcuts, RGB Offset and OLED feedback |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Connection, foreground checks and feedback |
| [Compatibility](docs/COMPATIBILITY.md) | Tested hardware, Resolve versions and outstanding checks |
| [Development](docs/DEVELOPMENT.md) | Code layout, builds, tests and the portable package |

## Capture One and Spektrafilm

For film and print looks from RAW files, try **Spektrafilm for Capture One 1.0**. Its Lens and Diffuse controls can be used independently, and it uses Capture One’s native Export. [Spektrafilm 1.0 release](https://github.com/nothing-complex/spektrafilm-for-capture-one/releases/tag/v1.0.0)

Spektrafilm’s Windows panels were tested on Capture One **16.9.1.3943** (.NET 10) and **16.4.6.2414** (.NET 8). On 16.4, active Lens caused severe darkening in the Viewer and native TIFF export on an edited Fuji RAW.

Nudge’s public beta covers DaVinci Resolve. Stock Capture One controls and the staged Spektrafilm bridge for Tangent Element are part of Nudge’s development build. [Tested integration scope](docs/COMPATIBILITY.md#capture-one-development)

## Panel controls

[![Panel Beater controls showing the Bt tools, Kb Primary pages, Mf transport banks, and Tk and Mf wheels](docs/panel-beater-controls.png)](docs/panel-beater-controls.png)

[Download the SVG](docs/panel-beater-controls.svg)

Nudge is an independent project. [GPL-3.0-or-later license](LICENSE) · [Changelog](CHANGELOG.md) · [Support Luka on Ko-fi](https://ko-fi.com/lukakauzlaric)
