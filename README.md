<img src="docs/nudge-logo.png" width="72" height="72" alt="">

# Nudge

*Your tangent panels, but better.*

[**Windows 1.3.10**](https://github.com/nothing-complex/nudge/releases/tag/v1.3.10) · [**Linux 1.3.10 experimental**](https://github.com/nothing-complex/nudge/releases/tag/v1.3.10-linux.1) · [What’s new](CHANGELOG.md)

**New in Windows 1.3.10** · For a darker grading room, turn on **Displays → Look → Theatre mode**. Element labels and values appear as light text on black.

Fill the spare row in **Assignments → Color → Kb → RGB LGG** with Saturation, HDR Black Offset or other Primary controls. Both Kb response curves now go down to **0.01**. On Edit and Color, the **Mf → Reset buttons** can hold a shortcut or a mouse click until you let go. [Grading](docs/SETTINGS.md#rgb-lift-gamma-and-gain) · [Mf cursor](docs/SETTINGS.md#mf-cursor)

Nudge keeps keyboard shortcuts held for as long as you hold the panel button. If you already mapped **C** to **Go To → Mouse Pointer** on Mf, it works with your saved layout. Scrolling over sliders and numbers now moves the Settings page without changing your values. [Assign a shortcut](docs/SETTINGS.md#custom-keyboard-shortcuts)

Hold Mf Stop and tap Reverse or Forward to step a frame on Edit or Color. For mouse-wheel scrolling inside Resolve, choose **Mf cursor → Always + scroll** from the tray. [Transport](docs/SETTINGS.md#mf-transport) · [Cursor modes](docs/SETTINGS.md#mf-cursor)

**OFX** — [Set up Color Compressor](docs/SETTINGS.md#resolve-ofx) with Resolve closed. Hue, Saturation and Luminance each get a knob. Choose the Bt button for paging through effects directly in the editor. If a turn fails, Nudge rechecks the visible effect and discards the old motion. [OFX test coverage](docs/COMPATIBILITY.md)

**Prefer keyboard shortcuts to markers?** In [Assignments → Edit → Bt or Mf → Buttons](docs/SETTINGS.md#custom-keyboard-shortcuts), select a button, choose **Shortcut…**, record your keys and give it a label of up to ten characters. Choose **Use shortcut** and **Apply**. **Home → Export** saves your keys and labels with the rest of the layout.

![Your name on the panels: six styles](docs/brand-styles.png)

**From 1.3.1.** Fixed readout panels, a tie side for nearby readouts, an Mf cursor that works on its own, screensavers that space themselves to your desk order and a decoding NUDGE logo at startup.

**From 1.3.0.** Turn a control and the Element panels beside it show its value with the panels' own meters, numbers and a text tone curve, for grading, Edit reframes and OFX. Drag the panels on the Settings Home page into your desk order, and shape the readouts under **Displays → Nearby readouts**. OFX Knobs maps supported sliders, checkboxes and dropdowns and can load an effect’s pages by itself when you select its node. The screens update about 4.7 times faster, Settings is redesigned with Ctrl+K search, Tk A can switch to Offset or drive the mouse, Nudge has a new dot-tile icon and there are six new screensavers. [Settings](docs/SETTINGS.md) · [Nearby readouts](docs/SETTINGS.md#nearby-readouts) · [OFX effects](docs/OFX-EFFECTS.md) · [Changelog](CHANGELOG.md)

Nudge gives the Tangent Element Bt, Mf, Tk and Kb custom Resolve Color and Edit layouts on Windows and Linux. The panels connect over USB, and their displays show control names and confirmed values where the host provides them. Windows also supports stock Capture One.

[Releases and downloads](https://github.com/nothing-complex/nudge/releases) · [Windows setup](docs/SETUP.md) · [Linux setup](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/INSTALL.md) · [Control maps](#control-diagrams) · [Settings](docs/SETTINGS.md) · [Compatibility](docs/COMPATIBILITY.md)

> **Help fund Capture One development**
>
> I develop with an older version of Capture One, and a monthly subscription is outside the project budget. Donations go toward a current perpetual licence so I can keep testing and updating Nudge on recent Capture One builds.
>
> [Contribute on Ko-fi](https://ko-fi.com/lukakauzlaric)

## Control diagrams

### DaVinci Resolve Color

[![Nudge controls for Resolve Color: Bt tool buttons, Kb Primary knobs, Mf transport banks and playback, Tk colour wheels, Mf Offset, and the Bt shortcuts that open Kb banks](docs/nudge-resolve-color-controls.png)](docs/nudge-resolve-color-controls.png)

[Color control guide](docs/CONTROLS.md#resolve-color)

### DaVinci Resolve Edit

[![Nudge controls for Resolve Edit, showing the Bt and Mf marker grids, Kb clip adjustments, Mf playback buttons and jog ring, and the optional Baselight-style Tk layout](docs/nudge-resolve-edit-controls.png)](docs/nudge-resolve-edit-controls.png)

[Edit SVG](docs/nudge-resolve-edit-controls.svg) · [Edit control guide](docs/CONTROLS.md#resolve-edit)

The diagrams show the Windows Resolve layouts. Use Assignments to add HDR Wheels to Bt and HDR Black Offset to Kb. The Linux Remote Panel guide lists the tools and assignments available there. [HDR controls](docs/CONTROLS.md#hdr-wheels-and-black-offset) · [Linux control coverage](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/PARITY.md) · [Baselight-style Tk mapping](docs/CONTROLS.md#baselight-style-tk-preset)

### Tangent Ripple

This map shows the default layout. You can change the marked buttons, dials and resets in Settings. [Assignments walkthrough](docs/SETTINGS.md#assignments)

Ripple support is in preview. Nudge detects it over USB and gives a connected Element Tk priority. [Windows setup](docs/SETUP.md#tangent-ripple-preview) · [Linux setup](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/INSTALL.md#try-the-tangent-ripple-preview)

[![Nudge’s Tangent Ripple map showing the physical controls, Color controls, Edit navigation and markers, and the Hold B clip-adjustment layout](docs/nudge-ripple-controls.png)](docs/nudge-ripple-controls.png)

[Ripple SVG](docs/nudge-ripple-controls.svg) · [Ripple control guide](docs/CONTROLS.md#tangent-ripple)

### Stock Capture One

[![Nudge’s stock Capture One layout, with Bt and Mf button positions, the Tk Color Balance wheels, and three Kb knob grids](docs/nudge-capture-one-controls.png)](docs/nudge-capture-one-controls.png)

[Stock Capture One SVG](docs/nudge-capture-one-controls.svg)

<details>
<summary>Halide development bridge layout</summary>

[![Nudge’s staged Halide bridge layout, showing Capture One and Halide bank positions and the Skin Tone picker sequence](docs/nudge-spektrafilm-controls.svg)](docs/nudge-spektrafilm-controls.svg)

[Halide bridge SVG](docs/nudge-spektrafilm-controls.svg)

</details>

## Install Nudge

### Windows

Exit any running copy of Nudge before installing an update.

1. Install Python 3.12 or newer with Tcl/Tk support. Tcl/Tk is selected by default in the standard Python installer. [Python for Windows](https://www.python.org/downloads/windows/)
2. Run the Windows x64 installer and open **Nudge** from Start. For a portable copy, extract the ZIP and open **Nudge.exe** from that folder. [Windows downloads](https://github.com/nothing-complex/nudge/releases/latest)
3. Connect the Element modules over USB and quit **Tangent Hub** from its tray icon. In Resolve, select **Tangent Devices Element** in **Preferences → System → Control Panels**. If you changed the panel type, save the setting and restart Resolve.
4. Bring your Resolve project to the front. Either app can start first. If Nudge stays on **Waiting for Resolve**, restart Resolve with Nudge running. For Capture One, follow the stock connection steps. [Full setup for both editors](docs/SETUP.md)

Use the tray or an assigned panel button to hand the panels to Tangent Hub for Warp. Quit Tangent Hub to return to Nudge. [Warp setup](docs/SETUP.md#switch-between-nudge-and-tangent-hub)

### Linux

**[Linux 1.3.10 experimental](https://github.com/nothing-complex/nudge/releases/tag/v1.3.10-linux.1)** · [Download the x86-64 RPM](https://github.com/nothing-complex/nudge/releases/download/v1.3.10-linux.1/nudge-element-1.3.10-1.x86_64.rpm) · [Setup](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/INSTALL.md) · [Controls and test results](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/PARITY.md)

This experimental build adds a tray menu, live Settings, held shortcuts, RGB Lift/Gamma/Gain, Soft Clip and visible OFX controls. Try it on a test project in Resolve Studio on X11 or KDE Plasma 6 Wayland. [Report a result](https://github.com/nothing-complex/nudge/issues) with your distro, desktop, Resolve version and panel model. [Previous Linux build](https://github.com/nothing-complex/nudge/releases/tag/v1.2.13)

Install the x86-64 RPM, reconnect the panels, and run `nudge-element doctor` as your regular user to check USB access. Open **Nudge for Resolve** from your applications menu. The guide covers X11, KDE Plasma 6 Wayland and the Resolve preferences required for Color and Edit. [Linux installation guide](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/INSTALL.md)

## DaVinci Resolve

### Color

The full layout below uses the native Tangent route on Windows. The Linux Remote Panel route has a smaller set of available controls. [Linux controls](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/PARITY.md)

- **Kb** gives you Primary A and B. Tap A or B to choose a bank, hold A for fine adjustment, and push a knob to reset its value.
- **Tk** defaults to Lift, Gamma and Gain with their resets. On Windows, **Tk A** can instead switch the Tk to Offset or turn the balls into a mouse. The **Mf** ring defaults to Master Offset in Primary A, Primary B and Log. Choose **Resolve jog/shuttle** in Assignments to pass the ring through to Resolve. Enable RGB Offset on the Mf ball in Settings or from the Windows tray. [Tk A options](docs/SETTINGS.md#assignments)
- **Bt** opens Curves, Qualifier, Windows, Sizing, Key, Nodes, Gallery, Log and other tools. **Last Tool** takes you back after a quick adjustment on a Primary page.
- **Soft Clip** uses Bt to open High Clip or Low Clip and Kb to adjust master and RGB clip thresholds and softness. Add either shortcut under **Assignments → Color → Element Bt → Tools** or **Keys**. [Soft Clip positions](docs/CONTROLS.md#soft-clip)
- **OFX Knobs** on a Bt button puts every slider, checkbox and dropdown of the selected node’s Resolve OFX effect on the Kb, a page at a time. [OFX effects](docs/OFX-EFFECTS.md)
- **Mf** softkeys give you timeline and node navigation, stills, Undo and Redo. On Windows, values read from **Primaries Color Wheels** or **Color Bars** briefly replace labels on the OLEDs, and the panels beside the moving control show its value with meters, numbers and a text tone curve. [Nearby readouts](docs/SETTINGS.md#nearby-readouts) Resolve controls which values it exposes and the minimum visible Gallery Wipe step.

### Edit

The panels switch layouts when you move between **Edit** and **Color**. Edit uses Resolve Studio’s **Preferences → System → General → External Scripting Using → Local** setting.

| Panel | Edit controls |
| --- | --- |
| **Bt and Mf buttons** | One press adds a coloured marker. The top two rows mark the timeline playhead and the bottom two mark the selected clip. Together they offer 12 colours for each target. |
| **Mf transport and ring** | Reverse, Stop and Forward control playback. A deliberate ring nudge steps one frame. A faster turn or holding Mf A moves farther. The right display shows the last confirmed jog timecode. |
| **Tk rings** | Jump between cuts, timeline markers, or the boundaries of the selected clip. Tk A filters cuts by track and Tk B filters markers by colour. |
| **Kb knobs** | Adjust zoom, position, rotation, opacity and crop for a selected video clip. Hold A for fine control and push to reset. The display shows the selected clip name and locked track status. |

For clip markers, select a clip that spans the playhead. The clip marker route checks that reported source and timeline durations agree. [Edit verification](docs/COMPATIBILITY.md#resolve-edit)

## Capture One

**Stock Capture One** uses Capture One’s built-in Tangent connection from the normal launcher. On Bt, select **Exposure**, **3-Way**, **Skin Tone** or **Finishing**. Kb follows that bank. Tk handles 3-Way Color Balance. The Mf ring adjusts Exposure or Viewer Zoom, and the Mf ball adjusts Master Color Balance in the 3-Way bank.

Select **Stock Capture One** in **Settings → Capture One** and restart Nudge. Enable **Tangent device support** in Capture One’s preferences. Nudge follows the foreground editor and restores its bank. The stock mapping targets **16.4.6.2414** and **16.9.1.3943** on Windows x64. Both builds were checked against their installed control definitions, and the protocol passed isolated tests. A full live panel check is still open. [Capture One verification](docs/COMPATIBILITY.md#capture-one)

### Halide for Capture One

Halide brings RAW film and print looks, independent Lens and Diffuse controls, and native Capture One Export. The Windows Nudge installer includes stock Capture One support. The Halide connection requires a separate development adapter.

Halide’s Windows panels were tested on **16.9.1.3943** (.NET 10) and **16.4.6.2414** (.NET 8). On 16.4, active Lens caused severe darkening in the Viewer and native TIFF export on an edited Fuji RAW.

## Nudge Settings

On Windows, right-click Nudge’s icon near the clock and choose **Settings…**. Settings opens on **Home**: drag the panels into your desk order, pick a feel for knobs, trackballs and rings, and see everything you’ve changed. Press **Ctrl+K** to search every setting. Try **Grading → Knobs → Precision**, click **Apply** in the bar at the bottom, then test a small turn in Resolve. [Settings walkthrough](docs/SETTINGS.md)

On [Linux 1.3.10 experimental](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/INSTALL.md#tray-and-settings), open **Nudge Settings** from the tray and click **Apply**. The earlier 1.2.13 build requires a restart after saving.

[<img src="docs/settings-home.png" width="760" alt="Nudge Settings Home with the Element panels in desk order, feel presets, the Changed list and Quick settings">](docs/SETTINGS.md#home)

| Page | What you can tune |
| --- | --- |
| [**Home**](docs/SETTINGS.md#home) | Drag the panels into your desk order, choose a preset for knobs, trackballs and rings, review every changed setting, flip the quick switches (Tk layout, Tk A, J/K/L, screensaver, Warp) and import or export a profile. |
| [**Grading**](docs/SETTINGS.md#grading) | Tune knobs, RGB LGG, trackballs, rings and Mf Offset separately. Pick a preset or adjust sensitivity, acceleration, rolloff, dead zone and direction. |
| [**Edit**](docs/SETTINGS.md#edit) | Tune the first step and faster sweeps independently for Mf jog and Tk navigation. Reframe speed applies to Kb and the optional Tk preset. |
| [**Assignments**](docs/SETTINGS.md#assignments) | Choose button, knob and ring functions by page, panel and bank. Select the optional Tk preset, choose what Tk A does or assign a Windows Warp shortcut. Restore defaults for one control, one bank or all assignments. |
| [**Capture One**](docs/SETTINGS.md#capture-one) | Choose a connection mode and tune Capture One’s knobs, trackballs, rings and fine multiplier. |
| [**Displays**](docs/SETTINGS.md#displays) | Choose one of 16 screensavers on Windows (**Tide (text)** for new settings), shape the nearby-panel readouts, and adjust value hold, startup playback and when the displays go dark. |
| [**Resolve OFX**](docs/SETTINGS.md#resolve-ofx) | Customise layouts offline, learn other effects and tune each control. Windows only. |

**Apply** saves edits across all pages. Reset a page with the arrow at its top right, or use **Export** on Home to back up your setup. [Profiles and resets](docs/SETTINGS.md#save-reset-and-share-profiles)

Nudge is an independent project. [Troubleshooting](docs/TROUBLESHOOTING.md) · [Development](docs/DEVELOPMENT.md) · [GPL-3.0-or-later license](LICENSE) · [Changelog](CHANGELOG.md) · [Support Luka on Ko-fi](https://ko-fi.com/lukakauzlaric)
