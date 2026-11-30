<img src="docs/nudge-logo.png" width="72" height="72" alt="">

# Nudge

*Your tangent panels, but better.*

Nudge gives the Tangent Element Bt, Mf, Tk and Kb a custom layout on Windows. The panels connect over USB, and their displays show control names and confirmed values where the host provides them.

> **Help fund Capture One development**
>
> I develop with an older version of Capture One, and a monthly subscription is outside the project budget. Donations go toward a current perpetual licence so I can keep testing and updating Nudge on recent Capture One builds.
>
> [Contribute on Ko-fi](https://ko-fi.com/lukakauzlaric)

| Availability | What’s included |
| --- | --- |
| **Public Resolve beta** | The Color page layout. The download and launcher use the original **Panel Beater** name. [Download v0.1.0-beta](https://github.com/nothing-complex/nudge/releases/tag/v0.1.0-beta) |
| **Nudge development build** | Resolve Edit controls, the Windows tray app and Settings, stock Capture One controls, and a staged Spektrafilm bridge. [Compatibility and test results](docs/COMPATIBILITY.md) |

## DaVinci Resolve

### Color

- **Kb** gives you Primary A and B. Tap A or B to choose a bank, hold A for fine adjustment, and push a knob to reset its value.
- **Tk** keeps the Lift, Gamma and Gain wheels and their resets. The **Mf** ring handles Master Offset in Primary A, Primary B and Log. The development build also lets you enable RGB Offset on the Mf ball from the tray or Settings.
- **Bt** opens Curves, Qualifier, Windows, Sizing, Key, Nodes, Gallery, Log and other tools. **Last Tool** takes you back after a quick adjustment on a Primary page.
- **Mf** softkeys give you timeline and node navigation, stills, Undo and Redo. Values read from **Primaries Color Wheels** or **Color Bars** briefly replace labels on the OLEDs. Resolve controls which values it exposes and the minimum visible Gallery Wipe step.

### Edit · development build

The panels switch layouts when you move between **Edit** and **Color**. Edit uses Resolve Studio’s **Preferences → System → General → External Scripting Using → Local** setting.

| Panel | Edit controls |
| --- | --- |
| **Bt and Mf buttons** | One press adds a coloured marker. The top two rows mark the timeline playhead and the bottom two mark the selected clip. Together they offer 12 colours for each target. |
| **Mf ring** | A deliberate nudge steps one frame. A longer or faster turn moves farther, and holding Mf A gives a coarse step. The right display shows the last confirmed timecode. |
| **Tk rings** | Jump between cuts, timeline markers, or the boundaries of the selected clip. Tk A filters cuts by track and Tk B filters markers by colour. |
| **Kb knobs** | Adjust zoom, position, rotation, opacity and crop for a selected video clip. Hold A for fine control and push to reset. The display shows the selected clip name and locked track status. |

For clip markers, select a clip that spans the playhead. The clip marker route checks that reported source and timeline durations agree. Live checks for the newer Edit controls are recorded separately from isolated tests. [Compatibility](docs/COMPATIBILITY.md#resolve-edit-development)

## Capture One and Spektrafilm · development build

- **Stock Capture One** uses Capture One’s built-in Tangent connection from the normal launcher. On Bt, select **Exposure**, **3-Way**, **Skin Tone** or **Finishing**. Kb follows that bank. Tk handles 3-Way Color Balance, and Mf handles Exposure, Viewer Zoom or Master Color Balance depending on the bank.
- **Spektrafilm bridge** adds Skin Tone reference and Uniformity controls, Mf aiming and sampling in the Viewer, Geometry, selected curve points, and the available Spektrafilm sliders. Focus the docked or floating Spektrafilm tool to put its controls on Kb. Kb A and B change pages. Returning to the usual Capture One tools restores the previous bank.

Choose the connection mode in **Settings → Capture One** and restart Nudge. Stock mode requires Capture One’s **Enable Tangent device support** preference. The Spektrafilm mode requires the staged launcher. Nudge follows the foreground editor.

Stock mode and the staged bridge target Windows x64 Capture One **16.4.6.2414** and **16.9.1.3943**. The bridge’s build, preflight and isolated routing checks used Spektrafilm source `bca8819`. Live Tangent input, OLED feedback and Undo with Spektrafilm 1.0 are still open. [Tested integration scope](docs/COMPATIBILITY.md#capture-one-development)

**Spektrafilm for Capture One 1.0 Windows downloads are paused** while the maintainer reviews redistribution rights for third-party optical measurements and the renderer tables derived from them. [Public v1.0.0 status notice](https://github.com/nothing-complex/spektrafilm-for-capture-one/releases/tag/v1.0.0)

Spektrafilm’s Windows panels were tested on **16.9.1.3943** (.NET 10) and **16.4.6.2414** (.NET 8). On 16.4, active Lens caused severe darkening in the Viewer and native TIFF export on an edited Fuji RAW.

## Nudge Settings · development build

Open **Nudge.exe** and choose **Settings** from the Windows notification-area icon. The tray also has quick controls for the screensaver, Mf RGB Offset and Offset speed.

| Page | What you can tune |
| --- | --- |
| **Grading** | Separate sensitivity, acceleration, rolloff, starting dead zone and direction for knobs, trackballs, rings and Mf Offset. Includes live response curves, three presets, fine movement, wipe speed and separate Offset ring and ball speeds. |
| **Edit** | Mf jog and Tk navigation curves, the first step, sweep response, jump spacing, fast step, queued-frame limit and Kb reframe speed. |
| **Capture One** | Connection mode, separate response curves for knobs, trackballs and rings, and the fine multiplier. Restart Nudge to change the connection mode. |
| **Displays** | Value hold time, startup animation, idle delay, blanking delay, travel speed and pause between panels. |

Draft changes carry over between pages. Use **Apply changes** to save them, **Reset page** to restore defaults for the current page, or **Import profile** and **Export profile** to move a JSON profile between machines. [Settings screenshots](https://lukakauzlaric.com/nudge/#features)

The startup animation and screensaver move a square across the panel displays. By default, the screensaver starts after two minutes and the displays go dark after 15 minutes. A control movement restores the labels. On Resolve, hold **Bt A and B** for two seconds to toggle both animations.

## Install the public Resolve beta

1. Install [Python 3.12 or newer](https://www.python.org/downloads/windows/). Download the file ending in **`-win-x64.zip`** and extract it. [Panel Beater v0.1.0-beta](https://github.com/nothing-complex/nudge/releases/tag/v0.1.0-beta)
2. Connect your Element modules over USB. In Resolve, set **Preferences → System → Control Panels → Tangent Devices Element**. Save and restart Resolve if you changed the panel type.
3. Exit **Tangent Hub** from the Windows tray. Double-click **Run-Panel-Beater.cmd** and keep its window open.
4. Open Resolve and bring a project to the front. Either app can start first. If the launcher stays on **Waiting for Resolve**, restart Resolve with the launcher running.

On **Color**, open **Primaries → Color Wheels** and turn the top-left Kb knob to check Contrast. To restore Tangent’s factory layout, press **Ctrl+C** in the launcher window and reopen Tangent Hub. [Setup](docs/SETUP.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Development](docs/DEVELOPMENT.md)

## Control diagrams

### DaVinci Resolve Color

[![Nudge controls for Resolve Color, showing the Bt tools, Kb Primary banks, Mf transport banks, and Tk and Mf wheels](docs/panel-beater-controls.png)](docs/panel-beater-controls.png)

[Resolve SVG](docs/panel-beater-controls.svg) · [Resolve control guide](docs/CONTROLS.md)

### Capture One · development build

[![Nudge’s stock Capture One layout, with Bt and Mf button positions, the Tk Color Balance wheels, and three Kb knob grids](docs/nudge-capture-one-controls.png)](docs/nudge-capture-one-controls.png)

[Stock Capture One SVG](docs/nudge-capture-one-controls.svg)

<details>
<summary>Spektrafilm bridge layout</summary>

[![Nudge’s staged Spektrafilm bridge layout, showing Capture One and Spektrafilm bank positions and the Skin Tone picker sequence](docs/nudge-spektrafilm-controls.png)](docs/nudge-spektrafilm-controls.png)

[Spektrafilm bridge SVG](docs/nudge-spektrafilm-controls.svg)

</details>

Nudge is an independent project. [GPL-3.0-or-later license](LICENSE) · [Changelog](CHANGELOG.md) · [Support Luka on Ko-fi](https://ko-fi.com/lukakauzlaric)
