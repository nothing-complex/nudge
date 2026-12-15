# Changelog

## [Linux 1.3.10 experimental](https://github.com/nothing-complex/nudge/releases/tag/v1.3.10-linux.1) · 15 December 2026

This experimental build adds a tray menu, live Settings, held shortcuts, RGB Lift/Gamma/Gain, Soft Clip and visible OFX controls. Try it on a test project in Resolve Studio on X11 or KDE Plasma 6 Wayland. [Report a result](https://github.com/nothing-complex/nudge/issues) with your distro, desktop, Resolve version and panel model. [Previous Linux build](https://github.com/nothing-complex/nudge/releases/tag/v1.2.13) [Linux setup and testing notes](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/INSTALL.md)

## v1.3.10 · Windows

- **Theatre mode** under **Displays → Look** switches the Element labels and values to light text on black.
- **RGB LGG** can mix individual channels, Primary A and B controls, and HDR Black Offset. Knobs 10–12 stay empty until assigned. Knobs and RGB LGG now accept sensitivity down to **0.01**.
- **Assignments → Edit or Color → Mf → Reset buttons** lets each dot hold a keyboard shortcut or mouse button. Existing assignments keep working. Nudge releases its own clicks on disconnect and exit.

## v1.3.9 · Windows

- On Edit, Bt and Mf both show **Edit - Shortcuts**. Disabled buttons, knobs and rings leave their label positions blank. Active controls keep their positions.

## v1.3.8 · Windows

- Hold a button assigned to a Resolve keyboard shortcut and the key stays down until you release it. Existing profiles work as saved. Ripple A/B tap actions still fire on release so the buttons can also shift banks.
- Scrolling over sliders and numbers now moves the Settings page without changing values. Pages that fit stay still. Long assignment lists scroll independently, including over section headings.

## v1.3.7 · Windows

### Build 2

- The Windows files were refreshed under the same 1.3.7 download links. If your Settings footer lacks **build 2**, exit Nudge and download the installer or portable ZIP again. Existing profiles carry over.
- Mf Reverse, Stop and Forward now follow button presses and releases on Edit and Color. Hold Stop and tap a direction to step one frame, or hold the direction too for slow movement.
- **Mf cursor → Always + scroll** makes the ring a mouse wheel even inside Resolve. Choose **Always** to get your assigned ring back and keep the ball as a mouse.

### Included from the first build

- Custom shortcut labels now fit ten characters, including **Prev Frame** and **Next Frame**. Existing shortcuts and labels carry over in saved and exported profiles.

- Color Compressor is available in [Resolve OFX](docs/SETTINGS.md#resolve-ofx) with Resolve closed. Hue, Saturation and Luminance have separate labels on the Kb.
- Choose **Assign FX page button** directly in the editor to put **OFX Knobs** on Bt Tools. Existing shortcuts and effect switches stay in place.
- Nudge groups turns waiting behind a slow OFX drag and rechecks the visible effect after a rejected adjustment. It discards the old turn before accepting input on the refreshed controls.

## v1.3.6 · Windows

- **Assignments → Color → Kb → OFX** opens the full [effect editor](docs/SETTINGS.md#resolve-ofx). Assign knobs for nine effects with Resolve closed. Nudge remembers other effects after their first read. Existing Gaussian Blur placements still work.
- Three grading screensavers in **Displays**. Follow a signal through **Node Run**, watch three simulated channels drift in **RGB Parade**, or develop a moonlit landscape in **Print Wipe**.
- Settings adds subtle feedback to sliders, switches, page changes and the Apply bar. Presets and resets move the slider smoothly. Direct adjustments stay immediate. Settings follows the Windows animation preference when opened.
- **Displays → Signature → Layout** adds **Fill all** and **Custom**. Spread a name across all five Element displays or edit two lines per screen, including the two Mf displays separately.
- **Displays → Signature** keeps the preset buttons in place and previews the latest choice when you click through styles quickly. Closing Settings releases its draft listeners and cancels pending previews.
- Removed the falling Nudge version title. The optional startup logo or custom name plays once at launch. Idle starts the selected pattern directly unless you chose a custom screensaver name. The optional corner name is unchanged.
- Settings measures the opening page at your display scale and grows for taller tabs when there’s room. Moving or resizing the window keeps your chosen layout.
- **Home → Quick → Cursor feel** defaults to **Precision**. Small Mf ball movements give finer control, and the ring scrolls more gently as you start and slow down. **Classic** restores the 1.3.5 mouse response.
- Your choice of **Off**, **Outside Resolve** or **Always** stays the same. The change only affects mouse input. The ring still controls its usual job in Resolve.
- Added a [labelled Edit shortcut example](docs/SETTINGS.md#custom-keyboard-shortcuts) and checked all 24 Bt and Mf button positions with simulated input. The recorder was introduced in 1.3.5.

## v1.3.5 · Windows

- [Settings](docs/SETTINGS.md) shows button positions on small panel maps. Click a map on Home to edit that control. Preview Lift, Gain and Contrast across a sample desk in Displays. Resolve OFX uses shorter names and distinguishes knobs, switches and lists with icons. Narrow windows stack the controls to keep the whole panel accessible.

- [Put OFX checkboxes on Bt Tools](docs/OFX-EFFECTS.md#put-a-switch-on-bt). Each effect can have its own switches across all Kb pages. Your normal buttons return when you leave the effect. No switches are assigned by default.

- [Resolve OFX](docs/OFX-EFFECTS.md#pin-favourite-controls) shows all Kb pages for recently read effects. Pin a control from any page to knobs 1–11. If Resolve hides a pinned row, that knob stays empty.
- Tune each effect slider from 0.1× to 4× and choose how far to turn for each dropdown choice. The setting follows the control when you move it. Reset tuning and pins separately.
- Changing an OFX mode or checkbox drops any remaining turns from the old layout. Pausing, pressing or reversing a dropdown knob clears its partial step.
- Change **Mf cursor** directly from the Windows tray. Settings warns when **Always** takes over the RGB Offset ball. The ring keeps its Resolve assignment.
- Assign a Resolve keyboard shortcut and a short label to a Color Bt or Mf button, or an Edit Bt, Mf, Tk or Ripple button. Check the key combination in Settings and review any Warp conflict before applying. [Shortcut guide](docs/SETTINGS.md#custom-keyboard-shortcuts)
- Use three small movements to tune grading sensitivity or the first Edit jog or navigation step. Try the suggested value in your draft before saving. Existing settings stay as they are until you choose Apply. [Calibration guide](docs/SETTINGS.md#calibrate-your-controls)
- Nudge looks for Python 3.12 in your user bin folder even if Windows hasn't picked up a PATH change. Run `Run-Nudge.cmd --check-edit` from the Nudge folder to check which page Resolve reports.
- Importing an older profile now keeps the same automatic effect and palette choices as opening it at startup.
- After a panel node command, Nudge clears the previous effect's controls. With **Auto-load** on and the Effects inspector open, it reads the new controls even if Resolve reuses the same inspector. A busy read gets one retry. Old turns are discarded.
- OFX controls recheck the effect after revealing hidden rows. A mouse or keyboard change can cancel a pending click.
- Closing Settings cancels pending window and search callbacks. The source ZIP now includes the missing Windows helper files and OFX test data.

## v1.3.4 · Windows

- **Mf cursor → Always** leaves the Mf ring its own job while Resolve is in front: Master Offset or **Resolve jog/shuttle** on Color (**Assignments → Mf Offset**) and the Edit ring on Edit. The ball still moves the pointer and the reset dots still click. The ring scrolls the mouse only when another window is in front, and the Mf screen says which it is doing.

## v1.3.3 · Windows

- **Displays → Feedback → Labels only** (off by default): the panels show control names only, with no values, numbers, meters or nearby pictures, and Nudge stops reading values back from Resolve. The readout helper is closed while it is on, so nothing competes with your knob and ball moves. Turn it off and your Value hold and readout choices come back as they were. Saved settings and profiles from earlier versions load unchanged, with it off.

## v1.3.2 · Windows

- **Black Offset and RGB Lift Gamma Gain knobs hold one drag per turn**, like a mouse dial: Nudge presses on the field once when you start turning, streams every knob step as cursor movement, and lets go about 0.3 s after the knob rests. On a test desk a step took about 20 ms, against 140 to 300 ms per step in 1.3.1, and fast spins keep every step. Touching the real mouse lets go at once, and the cursor goes back where it was.
- Quick writes no longer open Resolve's text edit on a field (two presses inside the double-click time did that in 1.3.1 and left the knob saying **Close edit**).
- **HDR page on Kb** (**Home → Quick → Follow palettes**, new installs): open HDR Wheels in Resolve and Kb shows the HDR palette's sliders, Black Offset on the knob it already had; Kb A or B goes back, closing HDR hands Kb back. **All palettes** also switches Bt and Kb when you click Curves, Qualifier, Window and the rest, once the mouse goes quiet. Existing settings start with it off.
- **Open palettes for knobs** (on by default): turning Black Offset with Primaries showing opens HDR Wheels, and an RGB LGG knob with HDR showing opens Primaries, instead of saying **Open HDR** or **Open Prim**. HDR and Primaries share Resolve's palette slot, so only one shows at a time; Nudge also stops sampling Primaries readouts while HDR is open.
- **Your name on the panels** (**Displays → Your name on the panels**): your name or studio and a tagline at startup (after NUDGE or instead of it), on the screensavers (it opens them, comes back every minute and takes the corner), or both. Six styles from the NUDGE logo tests (Solid, Junk fill, On static, Inverted, Shimmer, Wide), big dot letters or the panels' text, four reveals (Decode, Type, Sweep, None), and **Test** shows it on the panels while you type. Across the desk it flows over your panels in desk order, gaps included.
- **Edit**: with no clip selected, Kb reframing and clip markers use the clip under the playhead on the top enabled video track, so a turn no longer needs a mouse click first.
- **Resolve keyboard actions** can go on Bt Keys and Mf Shortcuts buttons in Assignments: Highlight, Split Screen, Bypass All Grades, Cinema Viewer, Add Outside Node, Reset Grades and Nodes, Next and Previous Version, and Enable/Disable Current Node. They send Resolve's default shortcut, only while no key is held.
- **Extras** on Home turns on Black Offset on Kb, RGB LGG on Bt and OFX Knobs on Bt with one click each, showing where each lands before Apply. While Assignments is open, pressing a control on the desk selects it in the drawing.
- Kb **Primary B** rows 3 and 4, empty until now, hold Contrast, Pivot, Saturation and Offset, so Temperature work needs no flip back to Primary A.
- A quick double press of **Windows** on Bt no longer adds a stray Circle Window: the second press only adds one 0.4 s or more after the first.
- **Load effects automatically** is on for new installs and on Home's Quick list. **Tk A → Cursor** is no longer offered to new users (Mf cursor covers it); anyone using it keeps it.
- **Black Offset (HDR) on the Kb** now goes through the same running helper as RGB Lift Gamma Gain instead of starting a new helper for every turn, and has longer to finish a write before it asks you to turn again.
- **Black Offset, RGB Lift Gamma Gain and OFX knobs** keep fast turns whole. A write moves at most 96 steps; the rest is now sent straight after instead of being dropped. The helper also keeps each control it found between turns instead of searching Resolve's whole window every time.
- The Kb shows where Black Offset or an RGB channel is heading the moment you turn, then the value Resolve reports. Nudge learns how far one step moves each control.
- OLED readout sampling waits while a knob write is running, so the two don't query Resolve at the same time.
- **OFX Knobs** changes rows through the running helper instead of starting one per step, and moving the pointer with the **Mf cursor** no longer unlinks the effect's pages (clicks and scrolls still do, as they may pick another node).
- The wheel, balance and master bars on the panels ease toward the end instead of filling up: small moves look the same as before, a 1.3.1 full bar now fills half, and the number beside it stays exact.
- **Settings** is drawn at your display's scaling on Windows (125%, 150%, 200%…) with sharper text and 1.5x or 2x icons, instead of being stretched by Windows. Set `NUDGE_UI_SCALE` (for example `1.5`) to override the scale.
- Dragging the Settings title bar or resize grip moves the window inside Nudge rather than handing the drag to Windows, which crashed Nudge on some setups in 1.3.0 and 1.3.1. Windows' snap and shake gestures no longer apply to the Settings window.

## v1.3.1 · Windows

- Nudge now opens with a big NUDGE logo on the panels that decodes out of garbled characters, with the version on the last screen, before the startup screensaver. Classic Nudge keeps the old opening card.
- Add **Displays → Nearby readouts → Placement**. **Fixed panels** puts the numbers and the graphics on panels you choose, whichever control moves, in place of Reach and Sides. **Ties** picks the side when two panels are equally close to the control; by default it follows the ball, so Gain reads to the right.
- Rename **Kb as text** to **Kb for readouts** and explain that it only decides whether nearby readouts may borrow the Kb's screen.
- Add **Mf cursor** (Home → Quick, Windows): the Mf ball, ring and reset dots drive the mouse on their own, **Always** or **Outside Resolve** (whenever Resolve isn't the window in front). The Tk keeps grading.
- Screensavers now place their wide gaps beside the Tk in any desk order, not only Bt, Mf, Tk, Kb.

## v1.3.0 · Windows

- Redesign Settings: a frameless dark window with its own minimise and close buttons, a Home page with panel status, feel presets and a list of everything changed from the defaults, Ctrl+K search across every setting, sliders and segmented controls instead of dropdowns, and clickable panel drawings for assignments. Set `NUDGE_NATIVE_FRAME=1` to keep the standard Windows title bar. Saved and imported profiles are unchanged.
- Update the Element OLEDs up to about 4.7 times faster. Each panel takes its next row as soon as it accepts the last one, about every 16 ms, instead of waiting 75 ms. A full Mf repaint drops from about 750 ms to 160 ms. Nudge checks for Tangent Hub twice a second while writing instead of before every row.
- Read live Color values for OLED readouts through a feedback helper that stays running, and sample every 60 ms instead of 180 ms.
- While a value changes, the panels beside the control show it with the Element firmware's own meters and labels: each RGB channel, master, warm/cool and green/magenta for the wheels, contrast and pivot, saturation from grey to vivid, and hue rotation. Lift, Gamma, Gain and Contrast also draw a text tone curve. Edit reframes (zoom, position, rotation, opacity, crops) and OFX Knobs dials get the same treatment. The numbers go on the panel next to the control and the graphics one panel further out, either side when the panel sits mid-desk. Bt, Mf and Tk show meters; the Kb shows numbers and curves as text. Turn it off under **Displays → Feedback → Nearby panels**.
- Add **Desk order**: your panels from left to right. Drag the panels on the Settings Home page into the order they sit on your desk, or click one under **Displays → Feedback → Desk order** to move it one place left. Nearby readouts and screensavers follow it. Profiles without it keep Bt, Mf, Tk, Kb.
- Add **Displays → Nearby readouts** to shape the readouts: which controls show them (wheels, contrast, saturation, hue, reframe, OFX), whether to draw tone curves, balance bars, hue directions and Kb text, **Reach** (numbers and graphics, or numbers only), **Sides** (both, left only or right only), the name highlight (grey, marker or plain) and the meter fill (solid or grey). Every option starts at the behaviour described above.
- Add **Displays → Name in corner** to hide NUDGE and the version on screensavers, and **Resolve OFX → Pages** with **Curated first page** (off lists every control in Resolve's order) and **Blend on knob 12** (off gives every page twelve controls).
- Add six screensavers: **Static**, **Fog**, **Static Rain**, **Decode**, **Tide (text)** and **Meter Wave**. Meter Wave runs one wave through the firmware meters on the Bt, Mf and Tk. **Tide (text)** is the default for new settings; saved settings keep their pattern. Each screensaver shows NUDGE and the version in the bottom right corner of the last screen.
- Add **Displays → Look → Display style**. **Classic Nudge** keeps the panels as they looked in 1.2.13: no nearby-panel readouts and no name in the screensaver. Faster OLED writes and readouts apply in both styles.
- OFX Knobs reaches every slider, checkbox and dropdown of a Resolve OFX effect. Press the OFX Knobs key again to turn to the next page; it reads **Next Page** while there are more. Checkboxes toggle on press and dropdowns step through their options. Blend stays on knob 12 of every page. Curated first pages for Gaussian Blur, Vignette, Film Grain, Sharpen, Glow, Halation, Lens Blur, Mosaic Blur and Color Space Transform. The Kb title shows Fine, the effect name and the page like the grading banks.
- Add **Resolve OFX → Pages → Load effects automatically** (hotfix, off by default). When the selected node has an effect and Resolve's Effects panel is open, Kb shows its pages without pressing OFX Knobs, and drops back when you select a node without one. Leaving the pages keeps them closed until you pick another node or effect.
- Add **Assignments → Tk → Color → Tk A** (also on Home) for the Nudge default Tk layout. **Resolve** keeps today's behaviour and stays the default. **LGG / Offset** makes A switch every Tk ball to RGB Offset and every ring to Master Offset, with the reset dots resetting Offset, and back. **Cursor** makes A turn the Tk balls and the Mf ball into a mouse: rings scroll, the left reset dots left-click and the right ones right-click, until A is pressed again. Profiles without the setting keep **Resolve**.
- Assign the Warp shortcut to Tk **A** as well as its reset dots. Tk shows **A Warp** in its button legend on Color and Edit while the shortcut is set, including with the Baselight-style preset, whose A switch it replaces.
- Element panels ignore custom characters, so the custom-character screensavers and pictures built during this release stay switched off. Their code stays in place behind one switch.
- New app icon (hotfix): the dot tiles logo on Nudge.exe, the installer, the tray and the Settings title bar, with the NUDGE wordmark beside it.

## v1.2.13 · Windows and Linux

- On Windows, keep the RGB Lift, Gamma and Gain adjustment helper running across turns and shorten the delay before sending the first batch. Each adjustment still checks the foreground project and visible control before changing it.
- Tune the RGB LGG response separately under **Settings → Grading → RGB LGG**. Existing profiles start from their previous Knobs curve. Regular Color knobs keep their own settings.
- On Windows, fall back to any installed Python 3.12 or newer again when Python 3.12 isn't installed. Since 1.2.12 the newer Python install manager's “No runtime installed that matches 3.12” error was taken as success, so Nudge stopped before trying versions such as 3.15.
- The Linux RPM keeps its existing Resolve connection and control coverage.

## v1.2.12 · Windows and Linux

- Turn the mapped Edit Rotation control clockwise to rotate the selected clip clockwise.
- On Windows, keep Resolve scripting calls separate from panel input and use the foreground project’s J, K and L shortcuts for Mf playback.
- Prefer Python 3.12 when available on Windows for compatibility with Resolve 20 Local scripting.
- Show a tray status when the Windows Tangent port is busy and reconnect when the port becomes available.
- Label assigned global Warp buttons on the Bt and Mf displays so they don’t look like the bank actions they override.
- Put Previous and Next Node in unused Bt Node Keys slots when Resolve omits them. Match the live Mf action labels before sending either command.
- Give the Windows Tracker assignment a Bt bank with backward, stop and forward, and make all three assignable individually.
- Match the Baselight-style Tk right ball’s vertical hue direction to the regular Tk wheels. Show how to enable the Mf RGB Offset ball on its display.
- Use Resolve’s actual RGB channel reset controls on Windows. Keep fine RGB and Gaussian Blur motion across small turns and move the explicit OFX arming scan off the panel input thread.
- The Linux RPM keeps the selected-node Remote Panel route and the Ripple direction fix. Edit rotation and the Baselight-style Tk ball direction changes also apply on Linux.

## v1.2.11 · Windows and Linux

- Correct the horizontal direction of all three Ripple trackballs on the Linux Remote Panel Color route. Vertical motion and the dials keep the same direction.
- Document the physical Ripple Edit and Color test on Fedora 44 KDE Wayland.

## v1.2.10 · Windows and Linux

- Accept the larger Resolve Remote Panel Color state message reported by the Linux Ripple tester. Retain the frame size limit and Resolve process verification.
- On Windows, try Resolve’s dedicated Stop control before its keyboard shortcut. Reverse keeps the existing routing.
- Find **Base Mem** and **En/Dis All** by their native Mf menu label. Bt Node Keys use the shared Mf route for Previous and Next when Mf is present.
- Retain small Black Offset movements until they add up to a usable pointer step on Windows.
- Add optional Bt assignments for Circle Window, Tracker, RGB LGG, and OFX Knobs on Windows. The OFX preview supports Gaussian Blur Strength and requires an explicit arm.

## v1.2.9 · Windows and Linux

- Add **HDR Wheels** as an optional Element Bt assignment in the Color Tools and Keys banks. It opens the palette in the foreground Resolve project and leaves an already open palette alone. Default layouts are unchanged.
- Add the experimental Linux palette opener through desktop accessibility in Remote Panel mode. It is separate from the Kb Black Offset assignment.

## v1.2.8 · Windows and Linux

- Add an optional HDR Black Offset shortcut on the Windows Element Kb. It adjusts the visible HDR Wheels control and shows the value returned by Resolve.
- Send Mf Reverse and Stop shortcuts to the verified focused control in the Resolve project window. Keep the native fallback and queued-jog cancellation.
- Add experimental Linux Mf Reverse, Stop and Forward shortcuts on the Local scripting and Remote Panel routes. Target the focused Resolve X11 window, including under XWayland.
- Add an experimental Linux HDR Black Offset assignment through the visible Resolve accessibility field. The shortcut reports unavailable when it cannot verify the field or the target window.

## v1.2.7 · Windows and Linux

- Make Local scripting and selected-node Remote Panel the default Linux connection. Edit works while Color is waiting for its Remote Panel connection. Existing hosts with Tangent registration can opt into `--native-tangent`.
- Restore the lab's Linux scan improvements, including batched X11 checks, a single HID discovery pass when opening Tk or Ripple, and faster polling for pending Edit operations.
- Preserve the confirmed Remote Panel wheel mode when Resolve omits a duplicate state packet after a focus or page change. Clear the previous target's displayed values.
- Carry the Baselight-style Tk Color preset, Tk A toggle and available Bt and Mf assignment banks through the Linux Remote Panel route.
- Keep Windows on its existing Tangent route, including Soft Clip, mixed assignments, Mf playback shortcuts, and Warp handoff.

## v1.2.6 · Windows and Linux

- On Windows, let the Mf Reverse and Stop buttons use Resolve’s playback shortcuts on Edit and Color. Transport presses cancel queued timeline seeks on both platforms.
- Show the dedicated Mf playback buttons in both Resolve control maps and document the new Windows setting.

## v1.2.5 · Windows and Linux

- Add assignable High Clip and Low Clip shortcuts on Element Bt for Resolve’s native Soft Clip banks on Kb.
- Use Tk A on Color Primary A to switch between the Baselight-style preset and the regular grading wheels.
- Mix Primary A/B on Kb, Timeline and Nodes & Stills on Mf, and tool shortcuts in either Bt view.
- Find the Windows Warp shortcut directly from the top of Assignments.
- Update the Resolve Color and Edit maps with the optional Soft Clip and Baselight-style controls.
- Show the Nudge version on Element OLEDs around startup playback and the idle screensaver. The label moves one character right, then falls off the display.

## v1.2.3 · Windows and Linux

- Add an optional Baselight-style Element Tk layout with Edit clip transforms and Color Primary A Contrast, Pivot and Offset.

## v1.2.2 · Windows

- Keep Nudge in the Windows tray when switching to Tangent Hub for Warp. Nudge reconnects after you quit Tangent Hub.
- Assign the Warp switch to a physical button on any Element module or Ripple from the Windows Settings app.

The Linux download at the time was 1.2.0.

## v1.2.1 · Windows

- Choose Resolve's native Mf jog/shuttle on Color or Edit.
- Set a higher maximum fast seek for coarse scrubbing while holding Mf A or Ripple A.
- Hand the panels back to Tangent Hub from the tray to use existing Warp maps.
- Enable the opt-in clip-at-playhead fallback for Edit transforms, clip markers and Clip Ends when Resolve cannot report the timeline selection.

At the time, Resolve 20.3.1 and playback direction changes still needed a live check. The Linux download was 1.2.0.

## v1.2.0

- Publish Windows and Linux together from the main branch. The Linux RPM installs **Nudge for Resolve** and **Nudge Settings**.
- Choose from seven Element screensavers in **Settings → Displays**. **Split Pulse** is the default. **Travelling Square** brings back the original animation.
- Code Rain keeps the characters already on screen between passes. Code Rain, Cipher Rail and Glyph Relay send only the changed span of a row after the panel has received the full row once.
- Prioritize new bank titles and confirmed live values on the Element displays. A pending row can be replaced by its newest content during the USB cooldown. Normal rows still get a turn during sustained feedback.
- Include the Windows display playthrough for comparing 75, 50 and 25 ms writes and testing individual characters. The regular app uses the 75 ms write interval.
- Find newer Windows Python installs in their standard folders even when the launcher and PATH are unavailable. The Windows launcher reports Python, Tcl/Tk and missing feedback helper failures separately.

## v1.1.1-ripple-preview.1

- Add button, knob and dial assignments for Bt, Mf, Kb, Tk and Ripple in Resolve, and stock Capture One on Windows. Include per-control, per-bank and full resets and profile import/export.
- Color adds fine movement while holding Ripple B. Tap B for grade bypass.
- Edit adds left-ball jog, six one-press timeline colors, the same six clip marker colors on A, and the B-held clip adjustment layout.
- Add the [Ripple control map](docs/nudge-ripple-controls.png) and guide. Live Ripple use in Resolve is pending.

## v1.1.0-ripple-preview.1

- Detect Tangent Ripple on Windows and Linux and use it in the Element Tk slot. A connected Element Tk takes priority. Nudge switches when the trackball hardware changes.
- Add independent Ripple trackball, dial and Edit navigation response settings. Settings and the Windows tray adjust to the connected hardware.
- Include the Linux Ripple USB access rule in the RPM. Replayed physical captures and simulated both USB adapters and Resolve routing. Live Ripple use in Resolve is pending.

## v1.0.0

- Nudge name, blue icon, Windows installer, portable launcher and tray controls.
- Resolve Edit layout with coloured timeline and clip markers, adaptive Mf frame jog, Tk cut and marker navigation, and Kb clip reframing. The panels switch to the grading layout on Color.
- Stock Capture One route on the two verified control inventories, with Exposure, 3-Way, Skin Tone and Finishing banks. See the live verification limits in [Compatibility](docs/COMPATIBILITY.md#capture-one).
- Four Settings pages with adjustable motion response, jog curves and display timing, plus JSON profile import and export. [Illustrated Settings walkthrough](docs/SETTINGS.md)
- Default OLED idle cutoff at 15 minutes and adjustable value overlays, startup and idle animation timing.
- Self-contained .NET 10 Resolve feedback helper.

## v0.1.0-beta

First public beta for Windows x64 and DaVinci Resolve.

- Custom layouts for the four Tangent Element modules with boxed OLED labels and native Resolve control input.
- Primary A and B grading pages, Kb fine adjustment, and direct Bt tools with Last Tool.
- Mf Master Offset ring, optional RGB Offset ball and grouped timeline, node and still shortcuts.
- Temporary OLED readouts from Resolve Primaries Color Wheels and Color Bars.
- Foreground project following, optional exact-title mode and independent USB reconnect attempts.
- A single-square OLED animation at startup and when idle, with a remembered toggle.
- Portable Windows package, source build instructions and 89 isolated tests.

[Compatibility and verification](docs/COMPATIBILITY.md)
