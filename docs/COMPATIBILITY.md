# Compatibility and verification

**Windows 1.3.10.** Simulated input covered 336 RGB LGG knob and action combinations and 64 Mf button sequences, including overlapping clicks. Tests checked the OLED label bytes in Theatre mode, sensitivity down to 0.01, key release, Settings and saved profiles. Physical display appearance, mouse feel and live switching between HDR and Primaries on a mixed RGB LGG bank still need checking on a desk.

**Windows 1.3.9.** Simulated Edit reports check that disabling a slot clears the text and its background without shifting nearby labels. Tests cover all 36 Bt, Mf and Kb grid positions, Tk and Mf ring labels, the Warp override, and the return to **Edit - Shortcuts** after a marker message. The OLEDs still need visual confirmation on a physical desk.

**Windows 1.3.7 · build 2.** On a disposable 24 fps timeline in Resolve Studio 21.2.1 build 7, simulated Mf reports through Nudge’s layout and Windows transport moved Edit and Color from 01:00:20:00 to frames 01, 02, 01 and 00 with Stop held. Sustained movement, forward-to-reverse, reverse-to-forward and stopping were checked on both pages. This used replayed reports and a live Resolve project. Physical Mf timing is still open. Automated tests cover focus loss, disconnects, key releases, cursor routing and the tray. Test **Always + scroll** over a scrollable Resolve area with your own mouse settings.

**Windows 1.3.8.** Simulated panel reports and a mock Windows input receiver cover held shortcuts across Edit and Color, including stale releases, focus changes, shared modifiers and disconnects. Settings window tests exercise wheel routing over sliders, numeric fields and assignment lists. Still open is a physical Mf check of **C** with Resolve’s **Go To → Mouse Pointer**.

**Windows 1.3.7 profiles.** Settings tests cover importing existing custom shortcuts, exporting a mixed layout, applying it and loading the saved JSON at startup. Simulated Bt and Mf text rows show **Prev Frame** and **Next Frame** together. The separate nine-character graphics cell limit stays in place. Use 1.3.7 or later to open profiles with ten-character shortcut labels.

**Windows 1.3.7 OFX.** A 1.3.6 field recording showed Color Compressor on Kb with identical labels, rejected turns and slow Gaussian Blur changes. The new offline Compressor layout uses the recorded slider names and assumes the standard Global Blend row. Simulated tests check three independent slider keys, coalescing delayed reports, failed reads, a changed target mid-turn and a fresh turn after recovery. The Windows helper build rejected a mismatched foreground window. Live Resolve timing, the actual Compressor row identifiers and the physical panel loop still need verification.

**Windows 1.3.6.** Simulated Edit reports covered each of the twelve Bt and twelve Mf grid buttons, including its OLED label, key combination, held press and suppression of the default marker. The offline OFX editor was checked against nine recorded layouts. A sample extra effect retained its control names and types across a tray restart. The Settings screenshots use example profiles. Physical panel testing with a live Resolve project remains open for these changes.

**Settings, Windows 1.3.5.** The Settings screenshots use simulated devices and example profiles. The desk preview uses sample values and the same placement rules as the live readouts. Automated checks cover moving a shortcut, shrinking and expanding the window, changing the preview layout and searching OFX by group. The preview illustrates which panel gets each readout. Actual display timing and physical controls were outside this pass.

**Bt OFX switches, Windows 1.3.5.** A simulated held Bt press sent one toggle to a mock helper for Glow’s Add Atmosphere on a different Kb page. The display changed after a simulated inspector read. A rejected write showed Re-arm FX. Tests cover reserved positions, missing and ambiguous rows, profiles and Settings. For a physical check, try a real checkbox in a collapsed group, confirm the image and Bt sign agree, switch Kb pages, then leave OFX and check the original Bt tool. Live Windows accessibility and physical input remain unverified.

**OFX tuning, Windows 1.3.5.** Automated checks compare Settings with every Kb page for nine recorded effects. A simulated half-speed Glow turn reached the mock helper. A combined Vignette report changed Operating Mode and discarded the pending Softness turn. Hidden Settings tests cover page navigation, moving a tuned control and resetting offline. Live Resolve and physical testing remain open. On a disposable project, compare the same slow turn at 1× and 0.5×, then try changing modes while another knob moves.

**OFX pins and Mf cursor, Windows 1.3.5.** Automated tests compare the Kb map with the Settings drawing using previously recorded effect rows, including Blend, missing rows and duplicate names. A simulated Bt press and Kb turn reached the mock helper for Glow → Advanced Controls → Source Recovery. Reassigning while a turn was pending cancelled the old turn. The tray test simulated switching Mf cursor from Always to Outside Resolve. These changes still need live Resolve and physical testing. Check the pinned knob and reset on a disposable Glow node, then switch to an unrelated effect and back. Verify the Mf ball moves the pointer outside Resolve and grades inside with RGB Offset enabled.

**Customisation in Nudge 1.3.5 for Windows.** Automated checks cover simulated Element and Ripple reports, Settings drafts and cancellation, held keys, stale input, changing focus and a Warp conflict. For a physical check, try a known shortcut in Edit and Color on a disposable project. Check the panel label and confirm one action per press. Change apps and confirm the press does nothing there. Calibrate with the project visible, check that the samples leave it unchanged, then apply and try a real adjustment. Repeat the one-frame test on Mf and Ripple. Physical response and live key delivery remain unverified.

**Windows 1.3.5.** Regression tests simulate node navigation with a reused inspector, stale turn data, delayed menu confirmation and profile import. For a live check, use two nodes with the same effect and different values. Switch with Bt, Mf and the mouse in turn. Check the Kb labels, confirm only the selected node changes and repeat with a collapsed group. Check Edit and Color switching from the desktop shortcut and compare with `Run-Nudge.cmd --check-edit`. Live Resolve and physical panels remain unverified for these changes.

The table below describes the Windows Element checks. Linux uses Local scripting and Remote Panel by default. A tester used a physical Ripple for Edit navigation and Color grading on Fedora 44 KDE Wayland. A physical grading pass with the full Element set on native Linux remains open. [Linux setup and evidence](../linux/RIPPLE-PREVIEW.md) · [Published releases](https://github.com/nothing-complex/nudge/releases)

**Nudge 1.3.2 on Windows.** On Resolve Studio 21.0.4.5 the helper ran in live Resolve with a lab project. A held Black Offset or RGB LGG drag answered each step in about 20 ms (one-shot writes took 140 to 316 ms), and a fast spin of 40 bursts kept every step. HDR Tint and Contrast holds returned to their starting values. Every hold put the cursor back where it started. The user-mouse hook installed, and quick writes no longer opened Resolve's text edit. With HDR open, Primaries reads fail and an RGB LGG write asks for Primaries, and the reverse; **Open palettes for knobs** opened HDR Wheels in about 160 ms and Primaries in about 140 ms. The palette probe read the lit toolbar buttons and the HDR slider ids in 17 to 50 ms. Nine of the ten **Key ·** shortcuts worked on a customised keyboard preset; Apply Grade from One Clip Prior did not and was left out. Automated tests cover branding layout and styles in any desk order, the HDR page, palette follow, the Circle guard, the Primary B rows, the playhead clip in Edit, and that existing settings files keep **Load effects automatically** and **Follow palettes** off. Still open: a hand on the real mouse in the middle of a turn, and everything on the physical panels (branding on the OLEDs, the HDR page, palette follow, Extras, press-to-select, the Primary B rows and the Circle guard).

**Nudge 1.3.1 on Windows.** Automated tests cover the startup logo frames, **Fixed panels** and **Ties** placement, the **Mf cursor** modes and screensaver gaps in any desk order, and check that saved and imported profiles keep the 1.3.0 behaviour. The installed 1.3.1 build connected to physical Bt, Mf, Tk and Kb with Tangent Hub closed and wrote the settled NUDGE logo rows (lit cells, 0xA0) to the panels with no write errors. How the decode looks on the panels is a visual check for the owner. Fixed panels and the Mf cursor still need a physical session with Resolve.

**Nudge 1.3.0 on Windows.** Evidence levels below: automated tests, replayed or helper-driven runs in live Resolve, and physical panels. They are kept apart.

| 1.3.0 area | Verification |
| --- | --- |
| Faster OLED writes | Physical Mf, Kb and Bt, then all four modules with Tk: every row write took a 16 ms USB slot (median 16.0 ms, p95 16.1 ms) with no errors, and a full ten-row Mf repaint took about 160 ms instead of 750 ms. Clean rendering at full rate is a visual check for the owner. |
| Nearby-panel readouts | The firmware meters and 3×3 cell grid were mapped from filmed physical probes on Bt, Mf and Tk (see the OLED section below). `tools/readout_tour.py` played every readout on the physical panels twice without errors. Readout timing against live Resolve values and the Kb in grid mode remain open; the Kb uses text. |
| Persistent feedback reads | Automated tests cover the persistent helper and 60 ms sampling. Live Resolve readout timing on the release build remains open. |
| Screensavers | `tools/screensaver_tour.py` played the screensavers on the physical panels. Automated tests cover all 16 Windows patterns, Classic Nudge and the corner name. |
| OFX Knobs | On Resolve Studio 21.0.4.5, a lab copy of the helper read the rows of nine effects from the live inspector and changed and reset OFX sliders. Automated tests cover paging, checkboxes, dropdowns and Auto-load. Windows 1.3.6 tests compare offline assignments with recorded layouts and exercise learned controls across restarts. The full loop with physical panels remains open. [OFX effects](OFX-EFFECTS.md) |
| Tk A Offset and Cursor | Automated tests cover both modes and the Resolve default. Physical feel, including the pointer gain, remains open. |
| Settings window | Windows checks of the frameless window passed for the taskbar button, minimise, restore, move and close. Snapping with Win+Left or Win+Right is not expected to work. `NUDGE_NATIVE_FRAME=1` keeps the standard title bar. Automated tests check that saved and imported profiles stay byte-identical. |

**Ripple preview for Windows and Linux.** USB captures from a physical Ripple covered all six reset buttons and motion. The follow-up Fedora test used the installed balls and confirmed the dials and trackballs in Resolve Color with 1.2.10. The tester reported reversed horizontal trackball motion and a slight delay in Resolve’s wheel dots while the Viewer responded promptly. The horizontal correction is covered by automated routing tests and still needs a physical check. Physical Ripple grading on Windows remains open. [Ripple controls](CONTROLS.md#tangent-ripple)

**RGB LGG response in 1.2.13.** In a disposable Windows Resolve Studio 21.2.1 build 7 project, twelve alternating Red Gain writes had a median helper-to-confirmation time of 57 ms with the persistent helper, compared with 190 ms when launching it for each write. All nine RGB channels adjusted and reset. The measurement starts at the adjustment request and ends at Resolve value confirmation. Physical Kb feel and Viewer/OLED timing remain open. Automated settings tests verify profile migration and separate response curves.

**Windows Resolve Studio 21.2.1 build 7.** Replayed Element reports against a disposable project. All eight Mf Stop and direction-change cases passed across Edit and Color. A clockwise Kb turn rotated the selected clip clockwise and pressing the knob reset it. Previous and Next selected distinct nodes, Base Mem reset only the selected grade, and Enable/Disable All restored identical rendered pixels on its second press. The replay also covered both Baselight Tk ball axes, Mf RGB Offset, the two-press Circle Window workflow, Tracker backward/stop/forward, writes and resets for all nine RGB LGG channels, and HDR Black Offset from 0.000 to 0.028 and back. Gaussian Blur Strength read back 0.400, 0.424 and 0.412, and switching nodes disarmed the knob. Physical acceptance of these workflows on this Resolve build is still open.

**Tested configuration.** DaVinci Resolve Studio 21.0.4.5 on Windows with Element Tk, Mf, Kb and Bt panels, each reporting USB revision `0120`.

| Area | Verification |
| --- | --- |
| Panel connection and OLEDs | All four physical modules connected. Resolve returned native display data. A live sweep checked 16 menu views and 83 populated label rows. |
| Navigation | Injected button reports in live Resolve exercised A/B page changes, Log, node navigation and the Bt Last Tool route. |
| Mf Base Mem, Enable/Disable All and node navigation | In Nudge 1.2.12 on Windows, replayed Bt Previous and Mf Next selected separate graded and neutral nodes in Studio 20.3.1 build 6. Base Mem reset the selected grade and kept all three nodes. Enable/Disable All changed the exported frame, and the second press restored identical rendered pixels. These commands require a unique native label. |
| Grading and feedback | The live test read 26 supported values in both Primaries Color Wheels and Color Bars. Physical Kb and Tk movement produced live OLED readouts in Color Wheels. |
| Soft Clip | Both native banks reported master and RGB threshold and softness labels on Bt and Kb. Simulated Kb input in live Windows Resolve changed and reset all four master parameters. Legacy Linux Tangent routing passed simulated tests. Remote Panel does not currently expose these controls. |
| HDR Wheels button assignment | The Windows 21.0.4.5 helper opened HDR Wheels from Primaries, confirmed the visible Black Offset field, and left the palette open on a second invocation. Simulated Bt input covers both assignment banks and focus loss. Physical Bt acceptance and a live Linux Resolve check are open. |
| HDR Black Offset shortcut | On Windows Studio 21.0.4.5, the helper found the visible HDR field through accessibility. Direct value entry had no effect. The field-targeted drag changed one node from 0.000 to 0.015 and a second from 0.000 to −0.011. The first held its value while the second was edited, and both reset to 0.000. Automated tests cover Kb routing, OLED feedback and focus loss. Physical Kb use still needs verification. |
| Circle Window and Tracker | In Studio 20.3.1 build 6, replayed Bt buttons applied Circle Window with two presses and sent Tracker forward, stop and backward. The test node reported Power Windows and Tracking. Physical Bt acceptance remains open. |
| RGB LGG | The live Windows Color Bars test changed Red Lift from −0.03 to −0.02 and confirmed the other sampled channels held. A later per-channel reset returned Red Lift to 0.00. The assignment and display tests cover all nine channel positions. |
| OFX Knobs | Windows Studio 21.0.4.5 changed Gaussian Blur Strength from 0.400 to 0.420, and Resolve Undo returned it to 0.400. Two consecutive guarded drags also returned confirmed values. The previous bind was rejected after a mouse-driven switch to a different node with the same effect. |
| Mf Offset | Live tests verified the ring’s Master Offset and restore path on Primary B. A physical Mf ball test changed RGB Offset and updated the display. |
| Project and USB recovery | The bridge connected to the foreground project in follow mode. Tests simulate switching projects and unplugging and replugging individual modules. |
| OLED feedback and animations | Automated checks cover bank and readout priority, all 16 Windows patterns, sparse Code Rain updates, standby blanking, and restoring live labels on wake. The Tests verify the transition to idle without a version card on Windows 1.3.6. Physical timing still needs a visual check. |
| OLED write pace | On Windows with Tangent Hub closed, physical Mf, Kb and Bt modules accepted one row per 16 ms USB slot with no pause between writes. A full ten-row Mf repaint completed in 151 to 160 ms over five runs. Kb, Bt and Mf written together took the same 16 ms per row, and no write failed or timed out. A pause of 16 ms or more after each write doubled the time per row to about 32 ms. These are USB completion times. Clean rendering at this pace still needs a visual check, and Tk was not connected. |

Live switching between two projects, physical USB replug, and a full press and turn sweep of every physical button and knob are open checks. The Windows results apply to the tested Resolve Studio build and Element set.

Nudge controls tools available through the Element profile and reads values exposed by the visible Primaries view. On Windows, OFX Knobs pages through the sliders, checkboxes and dropdowns of any Resolve OFX effect. Resolve sets the minimum visible Gallery Wipe increment. Last Tool recalls a tool’s main page within the current project session.

<a id="resolve-edit-development"></a>

## Resolve Edit

Edit uses Resolve Studio’s Local scripting setting. The Windows test reached a live Edit page and read its enabled video tracks. Isolated tests cover clip and timeline markers, jog and navigation, selection changes, locked tracks, fractional reframing and reset. The Mf jog threshold and fast-turn curve were calibrated from physical ring samples. Live acceptance of the full Edit workflow, especially keyframes and Undo during reframing, remains open.

A Windows Resolve 20.3.1 report identified failures in clip markers, Kb transforms and Clip Ends. Automated checks cover the opt-in fallback when the selected-clip method is unavailable, including refusal to choose between overlapping clips. Live acceptance on 20.3.1 remains open.

Windows 1.2.6 routes Mf Reverse and Stop through the foreground project’s J and K shortcuts. Simulated Mf presses reversed a playing timeline and stopped on Color, and switched back from reverse to forward and stopped on Edit in Resolve Studio 21.0.4.5. Automated tests cover the native fallback, queued-seek cancellation and foreground checks. Physical Mf playback and live Linux transport tests remain open. See the 1.2.12 results below for the Resolve 20.3.1 replay.

Windows 1.2.8 targets the verified focused control within Resolve. Replayed Mf button input through the new route moved and stopped the live playhead on Color and switched direction during playback and stopped on Edit in Studio 21.0.4.5. Automated tests cover child-window delivery, menu and modifier guards, failed key-down fallback and avoiding double dispatch after a queued key-down. Physical Mf playback remains open. See the 1.2.12 results below for the Resolve 20.3.1 replay.

In Nudge 1.2.12 on Windows, replayed Mf reports passed all eight Resolve Studio 20.3.1 build 6 playback cases. The playhead stopped from forward and reverse, and changed direction during playback both ways on both Edit and Color. The disposable Edit clip also reported the expected inverse Resolve Rotation value after a clockwise input and returned to zero on reset. These checks used replayed input and a native Resolve session. Physical panel playback on 20.3.1 remains open.

## Settings

The Settings screenshots were rendered from the release code (Home, Displays, Nearby readouts, Edit and OFX from 1.3.1, the rest from 1.3.0) on an isolated virtual display with sample Element and Ripple profiles and the Windows-only options shown. They use the Inter font, where Windows uses Segoe UI. The Linux Ripple screenshot shows the 1.2.13 window that Linux still uses. Windows and Linux tests cover assignment routing, resets and profile validation. [Settings screenshots and walkthrough](SETTINGS.md)

Windows 1.2.2 tests simulate the Warp button press, release of the panel handles, Tangent Hub exit, and Nudge reclaiming the connection. A live round trip with Resolve, Tangent Hub and the physical panels is pending. [Warp setup](SETUP.md#switch-between-nudge-and-tangent-hub)

Windows and Rocky Linux tests simulate the Baselight-style Tk preset, including Color routing and resets, Edit clip selection and bounds, and returning to the standard layout. Windows Resolve 21.2.1 also received replayed Tk reports. A physical Tk session with this preset remains open. [Preset control map](CONTROLS.md#baselight-style-tk-preset)

On Windows, the updated launcher found the official Python **3.15.2** x64 runtime in its default per-user location with neither the Python launcher nor Python on PATH. The startup check loaded Tcl and Nudge's modules and reported missing Python, Tcl/Tk and the Resolve helper separately. [Startup troubleshooting](TROUBLESHOOTING.md)

## Linux

**[Linux 1.3.10 experimental](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/PARITY.md)** targets x86-64 RPM desktops. Replayed inputs drove Studio 21.2.1 on Rocky 8.10 under WSLg. Native desktop, physical panel and sustained playback checks are still open.

The 1.2.3 RPM passed package and extracted Settings checks on Rocky 8.10. The 1.2.0 RPM passed an upgrade check and an isolated X11 focus test. Earlier checks covered a physical Mf over USB-forwarded WSL and a separate Fedora KDE Wayland focus test. A Fedora 44 KDE Wayland tester verified Ripple timeline seeking and grading on a native Linux Resolve desktop. A comparable physical run with the full Element set remains open. [Linux evidence and setup](../linux/README.md)

<a id="capture-one-development"></a>

## Capture One

The stock connection targets Windows x64 Capture One **16.4.6.2414** and **16.9.1.3943**. Full live stock Capture One verification with the four physical Element modules remains open.

| Route | Verified scope |
| --- | --- |
| Stock Capture One | Both installed versions have matching definitions for the 36 mapped adjustments and 11 commands. Local loopback tests covered registration, routing to the foreground process, readback, resets and commands. |
| Spektrafilm development bridge | This route requires a separate adapter. Separate bridges compiled against Spektrafilm source `bca8819` for 16.4 (.NET 8) and 16.9 (.NET 10). Launcher preflight passed on both. Isolated routing tests covered switching a docked or floating tool, discarding stale replies and restoring the previous Capture One bank. |

Live Tangent input, display feedback and Undo with the integration’s 1.0 build remain open checks.

On **Capture One 16.4.6.2414**, the integration reproduced severe darkening in both the Viewer and native TIFF export with Lens active on an edited Fuji RAW.

## Element OLED graphics (live probe, Dec 8 2026, HomeDesktop, Hub closed)

Evidence level: physical (owner photos). Not used by Nudge yet.

- The custom character command (0x04, Hub's Wave path) does nothing on Element. Codes 0x00-0x07 show one fixed junk character. Codes 20-7E are ASCII, 80-FF are the same characters inverted, and 00-1F and 7F are junk. Glyph visuals are hidden behind `element_glyphs.CUSTOM_GLYPHS_WORK = False`.
- The firmware has a cell/graphics mode that Hub uses. Each write is a 65-byte report, report ID 00:
  - `0B disp attr v1 v2` draws a firmware pixel meter (outlined bar, fill, end tick). On the Bt, attr 0-3 all landed in the top-left cell, so attr does not choose the cell.
  - `0A b attr len text` writes cell text. Attribute 7 gives a grey half-brightness highlight with a square marker, so the panel has at least 2 brightness levels. Other attributes give bold, large or underlined text. Byte `b` (0-8) chooses the cell in a 3x3 grid, filling across then down (0 1 2 / 3 4 5 / 6 7 8). `0B disp ...` probably uses the same cell numbering, but that is untested.
  - `0C line flag len text` (Mf) writes lines 0-2 above a firmware ruler (a dashed line with 2 ticks). Line 3 is hidden. The flag did not change the text size in the re-run. Large text was seen once.
  - Once the cell mode is drawn (Bt: 3 columns and 3 row dividers; Mf: the ruler), a 0x01 text clear does not remove the grid.
- Tk time-lapse sweep (Dec 9, 81 frames, physical):
  - Any 0x0A/0x0B write switches the display to a 3x3 cell grid. Cells are numbered 0-8, across then down.
  - The attribute byte uses only 2 bits. 0x02 = grey background (on 0x0B, a grey fill). 0x04 = a small square marker at the top-left of the cell. Every other bit from 0 to 255 changes nothing, so there are 4 looks.
  - 0x0B fills value/max solid and hatches the rest. Values from 10 to 80 out of 100 step cleanly.
  - No zero-length or out-of-range cell write left grid mode. The screen briefly went dark right after 0x01 row clears, so 0x01 is the likely exit. This is not yet confirmed.
- Open: confirm that 0x01 exits grid mode, the 0x0C sweep, and Tk displays 1-2.
- Script and logs on HomeDesktop: `nudge-next-test-shots\re\hubcmd_*.py` and `*.json`.
- Mf garble lab (Dec 9, two filmed runs, physical; analysis in HomeDesktop `nudge-next-test-shots\re\garble\analysis`):
  - `0B cell attr v1 v2` fills between the lower and higher value on a 0-100 scale (above 100 clamps), with the end tick at v2. Two-ended meters work. Equal values draw an empty bar, except 0,0, which fills it.
  - Every 0x0A/0x0B write replaces its cell. Nothing accumulates.
  - Grid mode covers the whole Mf: 9 cells on the left screen and the 0x0C ruler area on the right. A 0x01 write clears the grid on both screens, and a grid write clears the text. Cells 9-11 draw in a bottom strip; 12 and up are ignored.
  - Cell text clips at about 10 characters. Bytes 0x80 and up are not inverted in cells (A0 is blank). The attribute only shades.
  - 0x01 accepts counts 4-31. Counts 33-64 and 255 reject the whole write.
  - Once, a 40-byte 0x0A write of 0x80+ bytes into cell 8 switched off all Mf cell graphics until the panel was unplugged; 0x01 text kept working. It did not happen again in the second run. Nudge caps cell text at 9 printable ASCII characters.
- Nudge uses grid mode only in the **Meter Wave** screensaver, on the Bt, Mf and Tk. The Kb has not been seen in grid mode.
