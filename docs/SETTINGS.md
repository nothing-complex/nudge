# Customise Nudge

On **Windows**, open Nudge, then right-click its blue icon near the clock and choose **Settings…**. The arrow beside the clock opens the hidden icons. Double-clicking the Nudge icon also opens Settings.

On **Linux**, stop Nudge with **Ctrl+C** in its terminal, then open **Nudge Settings** from your applications menu or run `nudge-element settings`. Save your changes, close Settings and open **Nudge for Resolve** again. [Linux setup](../linux/INSTALL.md#adjust-the-controls)

[Grading](#grading) · [Edit](#edit) · [Assignments](#assignments) · [Capture One](#capture-one) · [Displays](#displays) · [Linux with Ripple](#linux-with-ripple) · [Save, reset and share profiles](#save-reset-and-share-profiles)

Settings follows the active hardware. With Ripple on its own, **Grading** shows **Trackballs**, **Dials** and the **B** fine multiplier. **Edit** shows the timeline jog, navigation dials and reframe speed. **Displays** appears when an Element module connects. Ripple and Element Tk keep separate grading and navigation curves. [Ripple control map](nudge-ripple-controls.png)

## Make your first adjustment

1. Choose **Grading → Knobs → Precision** to try a gentler response for Resolve’s Color knobs. The solid line in the preview changes as soon as you adjust a setting.
2. Click **Apply changes** and try a small turn of the Kb Contrast knob in a Resolve Color project. On Windows you can leave Settings open. On Linux close Settings and restart Nudge before testing.
3. Try **Balanced** to return that group to its default response, or keep tuning one slider at a time. Click **Apply changes** after each change you want to test on the panels.

You can drag a slider or type in its number field. Scroll over the settings area if part of the page sits below the window.

## Grading

![Nudge Settings with Grading, Knobs, and the Precision preset selected. The chart previews the new response and Apply changes is highlighted.](settings-grading.png)

Select **Knobs**, **Trackballs**, **Rings** or **Mf Offset** at the top. Each group has its own motion settings.

| Setting | What changing it does |
| --- | --- |
| **Sensitivity** | Higher values move the host control farther for the same motion at any speed. Start here if every turn feels too strong or too weak. |
| **Acceleration** | Higher values give fast turns more reach. Raise this if slow moves feel right and quick turns run out of range. |
| **Rolloff** | Higher values soften the fastest movements. Raise this if quick turns overshoot. |
| **Start dead zone** | Higher values ignore more of the first movement of a gesture. This can prevent accidental changes. Leave it low if a tiny deliberate movement should register. |
| **Reverse direction** | Flips the selected group. On a trackball it reverses both axes. |

The solid blue **Response** line shows the selected group’s proposed output from slow input on the left to fast input on the right. The dashed line is a linear reference. **Balanced** uses a linear response, **Precision** lowers sensitivity and softens quick turns, and **Fast sweep** adds acceleration with some rolloff. A preset applies to the selected group and preserves its direction.

Under **Fine adjustments**, **Fine multiplier** controls how slowly adjustments move while you hold **Kb A**. The default **0.10** is one-tenth of normal movement on Color and for Kb reframing on Edit. **Gallery wipe** controls the divider speed. Resolve sets the smallest visible wipe step.

### RGB Lift, Gamma and Gain

On Windows with Element Kb, select **Grading → RGB LGG** to tune sensitivity, acceleration, rolloff, start dead zone and direction for the RGB bank. The regular **Knobs** group keeps its own curve. Existing profiles start with the curve you had under **Knobs**. **Kb A** still applies the Color fine multiplier.

![Nudge Settings showing the separate RGB LGG response curve](settings-rgb-response.png)

[Open the RGB LGG bank](CONTROLS.md#rgb-lift-gamma-and-gain)

### Mf Offset

![The Mf Offset group on the Grading page, with separate ring and ball speeds and the RGB Offset ball switch.](settings-mf-offset.png)

- **Ring speed** sets the base speed of the Master Offset ring. The default is **0.50**. You can also pick a quick value from **Offset speed** in the tray.
- Turn on **RGB Offset ball** to adjust Offset colour with the Mf trackball. **Ball speed** controls the base speed separately and defaults to **0.15**.
- The **Mf Offset** response curve shapes motion for both controls. For a gentler ring without changing the ball, lower **Ring speed** first. [Where Offset is available](CONTROLS.md#mf-transport-and-offset)

## Edit

![Nudge Edit Settings showing Mf jog, Tk navigation and playback options.](settings-edit.png)

Windows and Linux include **Maximum fast seek**, **Use clip at playhead**, and the Mf **Resolve jog/shuttle** assignment.

The **Mf jog ring** steps through frames. The **Tk navigation rings** jump to cuts, timeline markers or the boundaries of a selected clip. Both groups have independent response settings.

| Setting | How to tune it |
| --- | --- |
| **First step (counts)** | How much the ring must move for the first step. Raise it if tiny movements trigger too easily. Lower it if a deliberate nudge feels unresponsive. |
| **Sweep step (counts)** | How far a longer turn travels. Lower it for more movement per sweep. Raise it to make long turns gentler. |
| **Acceleration** / **Rolloff** | Raise acceleration to make quick, sustained turns cover more ground. Raise rolloff to soften the strongest part of that response. |
| **Reverse direction** | Make clockwise movement go backward for that group. |
| **Fast step (seconds)** | Sets the seconds per input count for coarse scrubbing. Hold **Mf A** while turning the Mf ring, or hold **Ripple A** while moving the left ball. |
| **Maximum fast seek (seconds)** | Caps each coarse scrub when you hold A. Raise it if long turns still cover too little ground. |
| **Maximum queued frames** | Caps how far the Mf or Ripple can seek from pending normal jog input while Resolve is busy. Lower it if a rapid turn can jump too far after a delay. |
| **Jump spacing** | Higher values spread out repeated cut and marker jumps from the Tk rings or Ripple dials. |
| **Reframe speed** | Sets how quickly Kb and the Baselight-style Tk preset adjust the selected clip. Hold **Kb A** for finer adjustments on Kb. |

To tune the Mf ring, try one small movement and one longer sweep after applying. If the small movement feels right, leave **First step** alone and tune **Sweep step** and **Acceleration** for distance. [Edit control positions and selection rules](CONTROLS.md#resolve-edit)

For older versions of Resolve, enable **Use clip at playhead** under **Older Resolve versions**. If the timeline selection API is unavailable, Edit transforms, clip markers and Clip Ends use the single video clip under the playhead on enabled tracks. An overlapping clip leaves the target unavailable. Clip markers and transforms require an unlocked track. Where Resolve supplies its selection, the selected-clip workflow still applies.

### Mf transport

On Windows, Mf Reverse, Stop and Forward use Resolve’s **J**, **K** and **L** shortcuts on Edit and Color. Turn off **Settings → Edit → Mf transport → Use Resolve shortcuts for playback** and click **Apply changes** to use the native Element buttons.

On Windows and Linux, pressing a dedicated playback button clears queued jogs and jumps so an earlier ring movement won’t move the playhead afterwards.

On Linux, the experimental desktop route needs Resolve’s stock **J/K/L** bindings and a verified X11 or XWayland window. If the Mf shows **Transport unavailable**, bring the Resolve project forward and dismiss any open dialog.

## Assignments

Add **HDR Wheels** to any **Color → Element Bt → Tools** or **Keys** button to open the palette. To reserve a Kb knob for **B/Ofs**, choose **Color → Element Kb → HDR shortcut** and select **HDR Black Offset**. Keep HDR Wheels visible while adjusting the value. Linux support for both assignments is experimental. [HDR controls](CONTROLS.md#hdr-wheels-and-black-offset)

On Windows, the same Bt banks offer **Circle Window**, **Tracker**, **Track Back**, **Track Stop**, **Track Fwd**, **RGB LGG** and **OFX Knobs**. **Tracker** opens a three-button bank. The individual choices act on the open Tracker palette. **Prev Node** and **Next Node** use a connected Mf on the native Element route. Choose **Color → Element Kb → RGB LGG** or **OFX** to move the individual knobs. Tap Kb A or B to return to the regular layout. [RGB and OFX use](CONTROLS.md#rgb-lift-gamma-and-gain)

![Nudge Assignments with Color, Element Bt and Tools selected. The first four buttons are assigned to Circle Window, Tracker, RGB LGG and OFX Knobs.](settings-color-shortcuts.png)

[See the RGB LGG assignments](settings-rgb-lgg.png) · [OFX effects](OFX-EFFECTS.md)

On Windows and Linux, **Element Tk layout** defaults to **Nudge default**. Choose **Baselight-style** and apply the change to use the Tk wheels for clip transforms on Edit and Contrast, Pivot and Offset on Color Primary A. The Tangent route requires a connected Kb for the Color preset. Linux Remote Panel sends those adjustments directly. Select **Nudge default** again to restore your usual assignments. [Baselight-style control map](CONTROLS.md#baselight-style-tk-preset)

![Nudge Assignments with the Baselight-style option selected in the Element Tk layout menu.](settings-tk-preset.png)

![Nudge Settings on Assignments, with Edit, Ripple and Buttons selected. The left hollow dot is assigned to a purple timeline marker.](settings-assignments.png)

1. Choose **Assignments**, then select a **Page**, **Panel** and **Bank**. You can set up all five supported panel types before plugging them in.
2. Find the button or dial by its physical position. Pick a function, **Disabled** to prevent input from that position, or **Default** to restore its original job.
3. Click **Apply changes** and return to the editor. On Linux, close Settings and start Nudge again. The assignments follow the selected page and bank.

| Page | What you can assign |
| --- | --- |
| **Resolve Color** | Bt Tools and Keys, Mf Shortcuts, Timeline and Nodes & Stills, Kb Primary A/B knobs, and the Tk/Ripple rings or dials and their reset buttons. Under **Mf → Offset**, choose **Master Offset**, **Resolve jog/shuttle** or **Disabled**. |
| **Resolve Edit** | Bt/Mf markers and filters, Mf jog or navigation, Tk buttons and navigation rings, and Kb reframing. The Mf ring can pass through **Resolve jog/shuttle**. Ripple has separate assignments for regular buttons and dials, A/B taps, held-A marker buttons, and held-B framing dials and resets. |
| **Stock Capture One** | On Windows, assign native buttons and bank shortcuts, Kb adjustments per bank, Mf ring adjustments, and Tk/Ripple dials and resets. An asterisk marks a control that is unavailable on the active target. |

For example, choose **Edit → Ripple → Buttons** and set the left hollow dot to **Timeline · Purple**. Hold **A** to use that button’s separate clip assignment. On Kb, turning and pushing an assigned knob adjust and reset the same value. On Tk and Ripple, the default dial reset follows its dial. You can set a different reset explicitly.

For a mixed Color layout, choose a bank and assign controls from the other bank. For example, put Temperature next to Contrast on Kb Primary A, or put Add Layer beside Undo on Mf Timeline. Kb needs Bt connected to reach the other Primary bank. On Bt, both Tools and Keys can open tools from Resolve’s two native menus. Unassigned slots in Keys follow the current Resolve tool.

With the native Tangent route, choose **Color → Element Bt → Tools** or **Keys** and set a button to **High Clip** or **Low Clip**. Apply the change, then use that button on the Resolve Color page. Turn the matching knobs on Kb for master or RGB clip thresholds and softness. [Kb control positions](CONTROLS.md#soft-clip)

![Nudge Assignments with Color, Element Bt and Tools selected. The first button is set to High Clip.](settings-soft-clip.png)

On Windows, select **Warp shortcut** at the top of **Assignments**, or choose **Global → your panel → Warp shortcut**. Assign **Switch to Tangent Hub / Warp** to a button, a Tk reset dot or Tk **A**, or a Kb knob press. This takes over the press on every page and bank. Bt and Mf show **Warp** in the assigned button’s slot, and Tk shows **A Warp** in its button legend. Kb knob turns keep their existing assignments. Apply the change and close Settings before using the shortcut. Select **Default · Normal button action** to give the press back to its normal bank. [Switching between Nudge and Warp](SETUP.md#switch-between-nudge-and-tangent-hub)

![Nudge Assignments with Global, Element Bt and Warp shortcut selected. Button 1 is assigned to Switch to Tangent Hub / Warp.](settings-warp.png)

**Reset to defaults** restores the selected panel bank. **Reset all assignments…** restores every panel and bank and returns the Tk layout to **Nudge default**. Both create a draft that takes effect when you click **Apply changes**. Profile exports include assignments, the Tk layout and response settings.

Modifier holds and Resolve’s native tool menus still use their original controls. Choose from the functions shown for each bank. The Spektrafilm development bridge has its own layout.

## Capture One

This page is available on Windows.

![Nudge Settings on Capture One with Stock Capture One selected, its own motion controls, and Apply changes ready.](settings-capture-one.png)

1. Choose **Stock Capture One** under **Connection mode**. Click **Apply changes**, then choose **Exit Nudge** from the tray and reopen Nudge. Enable **Tangent device support** in Capture One’s preferences and launch Capture One normally. [Full connection steps](SETUP.md#stock-capture-one)
2. Choose **Knobs**, **Trackballs** or **Rings** to tune Capture One independently of Resolve. The controls and presets work the same way as on [Grading](#grading).
3. **Fine multiplier** controls Kb movement while you hold **Kb A** in a regular Capture One bank. It defaults to **0.25**. Curve and multiplier edits take effect on Apply. Restart Nudge when changing the connection mode.

**Resolve only** is the default connection mode. **Spektrafilm bridge** expects a separate development adapter. For a normal Capture One installation, choose **Stock Capture One**. [Supported builds and verification](COMPATIBILITY.md#capture-one)

## Displays

![Nudge Settings on Displays with the idle timeline, Feedback, Nearby readouts and the screensaver picker with Tide (text) selected.](settings-displays.png)

Choose a screensaver on the right of **Displays**, then click **Apply**. The choice applies to both idle and startup playback. **Reset page** returns the Displays settings to their defaults.

The Element displays show **Nudge** and the installed version before and after startup playback. Move any panel control to bring back the live labels immediately.

| Setting | What it changes |
| --- | --- |
| **Screensaver** | Turns the selected animation on or off. This switch also controls startup playback and idle blanking. The tray’s **Screensaver** item and holding **Bt A + B** for two seconds with Resolve in front change the same switch. |
| **Start · min** | Inactivity before the selected pattern starts. Default **2 minutes**. |
| **Blank · min** | Total inactivity before the screens go dark. Default **15 minutes**. Set **0** to keep animating while idle. |
| **Startup pass** | Play one pass when Nudge starts or Resolve connects. |
| **Value hold · s** | How long live values replace labels after you move a control. Default **4 seconds**. **0** shows labels only. |
| **Nearby panels** | While a value changes, the panels beside the control show it with the panels’ own meters and labels. On by default. |
| **Desk order** | Your Element panels from left to right. Drag them on the **Home** page, or click a chip here to move it one place left. Readouts and screensavers follow it. Default **Bt, Mf, Tk, Kb**. |
| **Style** | **Classic Nudge** keeps the panels as they looked in 1.2.13: no nearby readouts and no name in the screensaver. |
| **Pattern** | **Tide (text)** is the default for new settings; saved settings keep theirs. Also **Split Pulse**, **Signal Sweep**, **Shutters**, **Code Rain**, **Cipher Rail**, **Glyph Relay**, **Travelling Square**, **Static**, **Fog**, **Static Rain**, **Decode** and **Meter Wave**. |
| **Speed** · **Gap pause** | How quickly the pattern moves, and the pause at the Mf to Tk and Tk to Kb gaps. |
| **Name in corner** | Show NUDGE and the version in the bottom right corner of the last screen during screensavers. |

### Nearby readouts

![Settings Home with the Element panels in desk order. Drag one sideways to reorder them.](settings-home.png)

Numbers go on the panel next to the control and graphics one panel further out, on either side when the control’s panel sits mid-desk. Bt, Mf and Tk draw meters with their built-in cell grid; the Kb shows the same readouts as text. Every option below starts at that behaviour.

| Setting | What it changes |
| --- | --- |
| **Show for** | Which controls borrow nearby panels: **Wheels**, **Contrast**, **Saturation**, **Hue**, **Reframe** (Edit) and **OFX**. |
| **Draw** | **Tone curves** for Lift, Gamma, Gain and Contrast, **Balance bars** (warm/cool, green/magenta), **Hue directions** (< RED-MAG, RED-YEL >) and **Kb as text**. |
| **Reach** | **Numbers + graphics**, or **Numbers only** on the next panel. |
| **Sides** | **Both sides**, **Left only** or **Right only** of the control’s panel. |
| **Name highlight** | **Grey**, **Marker** or **Plain** for the moving control’s name. |
| **Meter fill** | **Solid** or **Grey** meters. |

While Capture One is in front, its controls and status occupy the OLEDs. **Value hold** affects confirmed Capture One values there. The screensaver and standby blanking use Nudge’s Resolve or waiting display path.

On Resolve Color, numeric readback from Primaries uses the Windows feedback helper. On Edit, Nudge shows confirmed feedback such as the Mf jog timecode on both platforms. [Platform compatibility](COMPATIBILITY.md)

[Run the Windows display test](DISPLAY-PREVIEW.md)

## Linux with Ripple

![Nudge Settings on Linux with Ripple connected, showing the Dials group and separate Ripple fine multiplier.](settings-ripple-linux.png)

Choose **Grading → Dials** to tune Ripple’s three grading dials. **Ripple fine adjustment** sets the multiplier for holding **B**. With Ripple alone, the sidebar shows **Grading**, **Edit** and **Assignments**. Connect an Element module to bring back **Displays**.

## Save, reset and share profiles

| Button | What happens |
| --- | --- |
| **Apply changes** | Applies and saves all pending edits, including edits made on other pages. The status shows when settings are applied or a mode change needs a restart. |
| **Reset page** | Restores defaults for the current page’s controls, including tuning groups hidden behind tabs. Click **Apply changes** to use those defaults. To reset the Capture One connection mode, choose **Resolve only** in the connection picker. |
| **Export profile…** | Saves the entire current draft as a JSON file, including edits you have yet to apply. Use this to back up your setup before experimenting. |
| **Import profile…** | Loads the file into the draft across all pages. Fields missing from the file take their defaults. Review it and click **Apply changes** to start using it. |
| **Close** | Closes Settings and discards unapplied edits. On Windows, Nudge keeps running in the tray. Choose **Exit Nudge** there to stop it. On Linux, reopen **Nudge for Resolve** after closing Settings. |

[Install and connect Nudge](SETUP.md) · [Control layouts](CONTROLS.md) · [Troubleshooting](TROUBLESHOOTING.md)
