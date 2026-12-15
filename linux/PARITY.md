# Linux 1.3.10 experimental

[Download the experimental RPM](https://github.com/nothing-complex/nudge/releases/tag/v1.3.10-linux.1) · [Installation guide](INSTALL.md) · [Previous Linux release](https://github.com/nothing-complex/nudge/releases/tag/v1.2.13)

Please try this on a test timeline. Check one jog on Edit, one adjustment on each of two selected nodes on Color and a saved change in Settings. If you have an Element Kb, try the [OFX workflow](#resolve-ofx). [Report what worked or failed](https://github.com/nothing-complex/nudge/issues) with your distro, desktop session, Resolve version, display scale and panel model. Remove project names and personal information from logs.

## Start here

1. Keep **Local scripting** enabled in Studio. Use **Advanced Remote Panel** with the loopback address in [the Color setup](RIPPLE-PREVIEW.md#color-via-remote-panel). Start Nudge before Studio.
2. Click the Nudge tray icon or launch **Nudge Settings**. Right-click for [quick controls and Exit](INSTALL.md#tray-and-settings). It opens the live session for your user account. Save changes and bring your Resolve project forward. You can also configure a profile with Nudge closed.
3. In **Assignments**, choose the page, module and bank. Select a physical button, record a shortcut and enter a label of up to ten characters. A held key releases when you lift your finger. Profile changes apply to the live session. Disabled slots are empty.
4. In **Displays**, arrange your panels and choose the readouts and idle pattern. Try the dark labels option in a dark room. Use the calibration view in the running session to check raw movement before adjusting sensitivity.

| Area | How to use it |
| --- | --- |
| Edit | Use the same jog, navigation, reframing, marker and custom button settings as Windows. Hold Mf Stop and tap Forward or Reverse to step with K+L or K+J. Use the standard Resolve shortcuts. The saved Resolve jog/shuttle assignment uses timeline jog via Local scripting on Linux. |
| Pointer | Try the Mf cursor, ring scroll override and reset buttons on X11. The XTEST extension is required. Native Wayland windows are outside the X11 pointer backend. |
| Color | Use Tk or Ripple on the selected node. The optional Baselight-style layout, Mf Offset, fine control and individual RGB LGG adjustments use Remote Panel. The RGB bank accepts saved Primary or Black Offset assignments in its remaining positions. |
| Bt | Open Nodes, Gallery, Version or Tracker for shortcuts. Use B to return. A returns to Primary A. Select Windows twice for a circle. Select Log manually in Resolve if the wheels do not change. |
| Kb | Keep the matching palette visible for the additional on-screen controls. Home → Follow palettes can follow HDR alone or switch with recognized palettes. This includes Saturation, Hue, Luma Mix, HDR, master and RGB Soft Clip, Curves, Qualifier, Blur, Window, Key and the extra sizing fields. Some controls are only visible for a compatible selection. |
| OFX | Show **Effects → Settings** and the selected node in the node graph. Auto-load or assign **OFX Knobs** on Bt. In **Settings → Resolve OFX**, pin a visible slider, checkbox or list. See [the workflow](#resolve-ofx). |

### Resolve OFX

1. On Color, select a single node. Keep the node graph visible at normal zoom and the **Effects → Settings** inspector docked at the right. Show the top of the effect and expand any additional groups you need.
2. Wait for the effect name on Kb. On a single page, press **OFX Knobs** on Bt to reveal recognized collapsed groups. If auto-load is off, press once to load the effect first. Once the header shows multiple pages, use the same button to cycle through them. Turn a slider to change it, push to reset. Push a checkbox to toggle it or turn a list to step through choices.
3. In **Settings → Resolve OFX**, choose a saved effect or the latest one. Pick a knob and a control, then **Apply**. The Linux reader stores control names and types locally for future editing. It does not save images. Existing offline templates only work with matching rows that Resolve actually shows.
4. If a row is missing, check that it is enabled, visible and unkeyed. Use the mouse for unrecognized rows and compound controls. If the layout changes, wait for the labels to update before turning again.

Linux checks the inspector geometry and node highlight before each change. It reads the first visible effect within the top 1200 pixels of the window. It does not scroll to hidden rows. A change to a switch can reveal or hide other knobs. OCR runs locally using English Tesseract data. Matching is conservative and a misread is still possible. Check the labels and values before grading.

### Soft Clip

Assign **High Clip** or **Low Clip** under **Assignments → Color → Element Bt → Tools**. Open that bank and keep the Custom Curves panel visible. Nudge checks the Soft Clip channel buttons before moving the slider. It leaves the chosen channel selected. Use either master knob to link the channels again.

| Kb row | Left | Centre | Right |
| --- | --- | --- | --- |
| 1 | Red clip | Green clip | Blue clip |
| 2 | Master clip | | |
| 3 | | | Master softness |
| 4 | Red softness | Green softness | Blue softness |

Press a knob to return its handle to neutral. If the panel cannot identify the active channel, the adjustment stops.

## Where the builds differ

- Remote Panel reads values from Resolve. The supplemental on-screen route matches the visible controls in English Studio 21.2.1 at 100% scaling. The inspected lab desktop was 3840 × 2160. It will refuse other appearances it cannot identify. Leave the Color inspector docked, the node graph at normal scale and a single node selected for OFX. Rows that fail validation are skipped. Duplicate control names within a group or an ambiguous selection can make the whole effect unavailable. A failed match does not fall back to another knob.
- Recognized numeric fields can show their values. Some controls, including individual Soft Clip handles, use movement feedback. Unverified reset targets remain unavailable. The range of supported inspector layouts, keyboard shortcuts and palettes still differs from Windows.
- Resolve must own the verified foreground window and the localhost connection. If Linux hides the process information, Nudge pauses control. Keep the application unprivileged. For locked process information there is an [optional per-session check](INSTALL.md#protected-resolve-process).
- Capture One and the Hub/Warp handoff are Windows integrations.

## Desktop menu

The desktop launcher runs without a terminal. The Nudge icon supports the StatusNotifierItem protocol and classic X11 docking. If neither host is available, a small window exposes the same menu. Automated tests use a private bus and a test X11 tray manager. An installed Plasma or Rocky desktop shell still needs a visual check.

## Evidence from 15 December 2026

Rocky Linux 8.10 under WSLg, Studio 21.2.1 build 7, one disposable timeline, two existing serial nodes and a third test node for Mosaic Blur. These checks used replayed reports or direct adapter calls. Studio stayed open. Early checks used a separate lab process monitor. Later bridge tests used the optional verifier with production PID, executable and loopback socket checks. WSLg lacks a desktop screen locker. Early replays used a lab foreground probe. The packaged X11 detector also recognized Studio’s KDE override plus normal window type on an isolated bus and paused on a simulated lock. Transient windows and dialog types are rejected.

- Native RGB Lift, Gamma and Gain changed and reset on all nine channels. The selection highlight moved with Previous and Next Node.
- On both Edit and Color, K+L moved the timeline from frame 00 to 01 and K+J returned it to 00.
- Saturation, Hue, Luma Mix and Black Offset changed and reset. The linked High Clip handle moved. All twelve separate RGB High and Low Clip threshold and softness handles moved by eight screen pixels and returned to neutral. A neighbouring channel was checked on each turn and stayed at neutral. Opening an individual palette does not confirm every control in it.
- Each Color Compressor control moved from 0.000 to 0.013 to 0.014 and reset to 0.000. Gaussian Blur Strength moved from 0.400 to 0.413 to 0.414 and reset to 0.400. After returning to Gaussian Blur with two visible controls, a replayed Bt press revealed 13 controls and the next press selected page two. An additional replay through the Linux bridge changed Strength to 0.412 and the simulated Kb display matched both 0.412 and the 0.400 reset. An outdated Compressor command was rejected on the Blur node. Replayed Mf navigation switched the simulated Kb between both effects. The displayed Hue value changed to 0.007 and reset to 0.000.
- Additional live reads included Saturation and Hue 50 → 48.20 → 50, Luma Mix 100 → 98.20 → 100 and Black Offset 0.000 → 0.010 → 0.000. Gaussian Blur allowed changing Border Type, Blur Alpha, Horizontal Red and Global Blend. Mosaic Blur used generic discovery. The bridge and simulated Kb agreed on Pixel Frequency 100 → 101.2 → 100, Cell Shape Square → Hexagon → Square, and Antialias Result off → on → off.
- The WSL GPU reported memory errors. These checks establish field and timeline behavior only. They do not establish Viewer rendering, playback performance or a physical end-to-end pass. A native Rocky X11 and Fedora/Nobara KDE session with the actual Element and Ripple hardware remain acceptance checks.
