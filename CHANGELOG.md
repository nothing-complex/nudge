# Changelog

## Unreleased · Windows

- Redesign Settings: a frameless dark window with its own minimise and close buttons, a Home page with panel status, feel presets and a list of everything changed from the defaults, Ctrl+K search across every setting, sliders and segmented controls instead of dropdowns, clickable panel drawings for assignments, and a Plug-ins section for Resolve OFX. Set `NUDGE_NATIVE_FRAME=1` to keep the standard Windows title bar. Saved and imported profiles are unchanged.
- Update the Element OLEDs up to about 4.7 times faster. Each panel now takes its next row as soon as it accepts the last one, about every 16 ms, instead of waiting 75 ms. A full Mf repaint drops from about 750 ms to 160 ms. Screensaver patterns show more of their frames.
- Check for Tangent Hub twice a second while writing instead of before every row.
- Read live Color values for OLED readouts through a feedback helper that stays running, instead of starting it for every sample, and sample every 60 ms instead of 180 ms.
- Add four screensavers drawn at dot resolution with custom characters: **Tide**, **Spectrum**, **Scope** and **Meters**. Each display gets the pattern's eight 5×8 characters before it starts. Whether Element panels accept custom characters is still being checked.
- While a Color value changes, the panels beside the control show a picture of it: the wheel and channel bars for Lift, Gamma, Gain and Offset, the tone curve and a tone ruler for Contrast and Pivot, a grey-to-vivid bar for Saturation, and where red sits on the hue ruler for Hue. Panels hand back from the outside in after the Value hold, and touching a borrowed panel gives it back at once. Turn it off under **Displays → Use nearby panels**. Depends on custom characters.
- Add ten more screensavers drawn with custom characters: **Plasma**, **Drizzle**, **Starfield**, **Fireworks**, **Life**, **Pong**, **Snake**, **Heartbeat**, **Aurora** and **Clock** (the time on the middle screen, the day and date beside it). Every screensaver shows NUDGE and the version in the bottom right corner of the Kb.
- Add six screensavers built only from what the Element panels draw themselves. **Static**, **Fog**, **Static Rain**, **Decode** and **Tide (text)** use text, inverted cells and the panels' fixed speckle characters. **Meter Wave** puts the Bt, Mf and Tk into the firmware's 3×3 cell grid and sends a wave through its pixel meters, with the Kb following in text. **Tide (text)** is now the default for new settings; saved settings keep their pattern.
- Element panels ignore custom characters, so the custom-character screensavers stay hidden. Their code stays in place behind one switch.
- Nearby panels now draw their pictures with the firmware's cell grid instead of custom characters. While a value changes, the Bt, Mf and Tk beside the control show it as labelled meters: each RGB channel and the master, warm/cool and green/magenta balance for the wheels, contrast and pivot with where shadows, midtones and highlights move, saturation, and which way red leans for Hue. Edit reframes (zoom, position, rotation, opacity, crops) and OFX Knobs dials get the same treatment: the turned control, its change since the turn began and the rest of the page. The Kb keeps its labels, since it hasn't been seen in grid mode. **Displays → Feedback → Nearby panels** is back. The numbers go on the panel next to the control and graphics, such as a text tone curve, one panel further out, using both sides when the control's panel sits in the middle. The Kb shows the numbers as text when it is the nearest panel.
- Add **Displays → Feedback → Desk order**: your panels from left to right. Click a panel to move it one place left. Nearby readouts and screensavers follow it. Saved and imported profiles without it keep Bt, Mf, Tk, Kb.
- Add **Displays → Look → Display style**. **Classic Nudge** keeps the panels as they looked in 1.2.13: no pictures on nearby panels, no name in the screensaver, and Split Pulse in place of any custom-character screensaver. Faster OLED writes and readouts apply in both styles.
- Add **Assignments → Tk → Color → Tk A** (also on Home) for the Nudge default Tk layout. **Resolve** keeps today's behaviour and stays the default. **LGG / Offset** makes A switch every Tk ball to RGB Offset and every ring to Master Offset, with the reset dots resetting Offset, and back. **Cursor** makes A turn the Tk balls and the Mf ball into a mouse: rings scroll, the left reset dots left-click and the right ones right-click, until A is pressed again. Saved and imported profiles without the setting keep **Resolve**.
- Ship the new display modules in the Windows package and the RPM.
- Assign the Warp shortcut to Tk **A** as well as its reset dots. Tk shows **A Warp** in its button legend on Color and Edit while the shortcut is set, including with the Baselight-style preset, whose A switch it replaces.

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
