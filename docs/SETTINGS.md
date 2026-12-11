# Customise Nudge

On **Windows**, open Nudge, then right-click its dot-tile icon near the clock and choose **Settings…**. The arrow beside the clock opens the hidden icons. Double-clicking the Nudge icon also opens Settings.

On **Linux**, stop Nudge with **Ctrl+C** in its terminal, then open **Nudge Settings** from your applications menu or run `nudge-element settings`. Save your changes, close Settings and open **Nudge for Resolve** again. [Linux setup](../linux/INSTALL.md#adjust-the-controls)

This guide shows the **Nudge 1.3.4** Settings window on Windows. Linux stays on 1.2.13 for now, with the earlier Settings window: the same settings, with **Apply changes**, **Reset page**, **Export profile…** and **Import profile…** buttons along the bottom. [Linux with Ripple](#linux-with-ripple)

[Find a setting](#find-a-setting) · [Home](#home) · [Grading](#grading) · [Edit](#edit) · [Assignments](#assignments) · [Capture One](#capture-one) · [Displays](#displays) · [Resolve OFX](#resolve-ofx) · [Linux with Ripple](#linux-with-ripple) · [Save, reset and share profiles](#save-reset-and-share-profiles)

Settings is one dark window with its own minimise and close buttons. The sidebar lists **Home**, **Grading**, **Edit** and **Assignments**, then **Capture One** and **Displays**, then **Resolve OFX** under **Plug-ins**. The chips at the top right show which panels are connected. Set `NUDGE_NATIVE_FRAME=1` before starting Nudge if you prefer the standard Windows title bar.

Settings follows the active hardware. With Ripple on its own, **Grading** shows **Trackballs**, **Dials** and the **B** fine multiplier. **Edit** shows the timeline jog, navigation dials and reframe speed. **Displays** appears when an Element module connects. Ripple and Element Tk keep separate grading and navigation curves. [Ripple control map](nudge-ripple-controls.png)

## Make your first adjustment

1. Choose **Grading → Knobs → Precision** to try a gentler response for Resolve’s Color knobs. The solid **Draft** line in the chart changes as soon as you adjust a setting, and the dashed **Applied** line shows what the panels use now.
2. A bar at the bottom counts your unapplied changes. Click **Apply** (or press **Ctrl+Enter**) and try a small turn of the Kb Contrast knob in a Resolve Color project. You can leave Settings open. **Discard** throws the draft away.
3. Try **Balanced** to return that group to its default response, or keep tuning one slider at a time. Apply after each change you want to test on the panels.

You can drag a slider or type in its number field. A changed setting gets an orange dot and a small reset arrow that returns it to its default. Scroll over the settings area if part of the page sits below the window.

## Find a setting

![Settings search open over the Home page, listing every setting that matches speed and the page each one lives on.](settings-search.png)

Press **Ctrl+K** (or **Ctrl+F**), or click **Search** at the top, and type part of a setting’s name. Pick a result with the arrow keys and **Enter** to jump to its page and highlight it. Search also finds the pages themselves and profile import and export. **Esc** closes search.

## Home

![Settings Home with the Element panels in desk order, the Knobs, Trackballs and Rings feel cards, the Changed list and the Quick settings.](settings-home.png)

Home opens first and puts the everyday settings on one page.

- **Your desk.** Each Element panel and Ripple, with a green dot when it’s connected. Drag the panels sideways into the order they sit on your desk. Nearby readouts and screensavers follow that order. [Nearby readouts](#nearby-readouts)
- **Knobs, Trackballs and Rings.** A small response curve and the **Balanced**, **Precision** and **Fast sweep** presets for each group. The arrow opens the full group on **Grading**.
- **Changed.** Every setting that differs from its default, with its old and new value. Click one to go to it. **All** shows the full list.
- **Quick.** **Tk layout** (Nudge or Baselight), **Tk A** (Resolve or Offset; Cursor stays for anyone already using it), **Mf cursor** (Off, Outside Resolve or Always, Windows), **Load effects automatically**, **Follow palettes** and **Open palettes for knobs** (Windows), **J / K / L** for Mf playback, the **Screensaver** switch and the **Warp** shortcut.
- **Extras** (Windows). One switch each for **Black Offset on Kb**, **RGB LGG on Bt** and **OFX Knobs on Bt**, with where each lands (and what it replaces) shown before you click **Apply**. Switch one off to give the control back its old job.

**Follow palettes** decides how the panels follow Resolve's Color page palettes, looked at once the mouse and keyboard go quiet, never during a turn:

| Choice | What happens |
| --- | --- |
| **Off** | The panels change only when you press something. Default for settings saved before 1.3.2. |
| **HDR** | Opening HDR Wheels puts its sliders on Kb (Black Offset on the knob it has in **HDR shortcut**, otherwise knob 1). Kb A or B goes back; closing HDR hands Kb back. Default for new installs. |
| **All** | As HDR, and clicking Curves, Qualifier, Window, Sizing, Key, Blur or Primaries switches Bt and Kb to that tool, as its Bt key would. |

**Open palettes for knobs** (on by default) lets a knob open the palette it needs: HDR and Primaries share Resolve's left palette slot, so Black Offset opens HDR Wheels and an RGB LGG knob opens Primaries.
- **Profile.** **Import** and **Export** your settings as a JSON file. [Profiles](#save-reset-and-share-profiles)

## Grading

![Nudge Settings with Grading, Knobs, and the Precision preset selected. The chart shows the draft beside the applied curve and the bar at the bottom offers Apply.](settings-grading.png)

Select **Knobs**, **RGB LGG**, **Trackballs**, **Rings** or **Mf Offset** at the top. Each group has its own **Motion** settings and chart.

| Setting | What changing it does |
| --- | --- |
| **Sensitivity** | Higher values move the host control farther for the same motion at any speed. Start here if every turn feels too strong or too weak. |
| **Acceleration** | Higher values give fast turns more reach. Raise this if slow moves feel right and quick turns run out of range. |
| **Rolloff** | Higher values soften the fastest movements. Raise this if quick turns overshoot. |
| **Dead zone** | Higher values ignore more of the first movement of a gesture. This can prevent accidental changes. Leave it low if a tiny deliberate movement should register. |
| **Reverse** | Flips the selected group. On a trackball it reverses both axes. |

The solid blue **Draft** line shows the selected group’s proposed output from slow input on the left to fast input on the right. The dashed orange **Applied** line is what the panels use now, and the dotted line is a linear reference. **Balanced** uses a linear response, **Precision** lowers sensitivity and softens quick turns, and **Fast sweep** adds acceleration with some rolloff. **Custom** lights up when your values match no preset. A preset applies to the selected group and preserves its direction.

**Fine · Kb A** controls how slowly adjustments move while you hold **Kb A**. The default **0.10** is one-tenth of normal movement on Color and for Kb reframing on Edit. **Gallery wipe** controls the divider speed. Resolve sets the smallest visible wipe step.

### RGB Lift, Gamma and Gain

On Windows with Element Kb, select **Grading → RGB LGG** to tune sensitivity, acceleration, rolloff, dead zone and direction for the RGB bank. The regular **Knobs** group keeps its own curve. Existing profiles start with the curve you had under **Knobs**. **Kb A** still applies the Color fine multiplier.

![Nudge Settings showing the separate RGB LGG response curve](settings-rgb-response.png)

[Open the RGB LGG bank](CONTROLS.md#rgb-lift-gamma-and-gain)

### Mf Offset

![The Mf Offset group on the Grading page, with separate ring and ball speeds and the RGB ball switch turned on.](settings-mf-offset.png)

- **Ring speed** sets the base speed of the Master Offset ring. The default is **0.50**. You can also pick a quick value from **Offset speed** in the tray.
- Turn on **RGB ball** to adjust Offset colour with the Mf trackball. **Ball speed** controls the base speed separately and defaults to **0.15**.
- The **Mf Offset** response curve shapes motion for both controls. For a gentler ring without changing the ball, lower **Ring speed** first. [Where Offset is available](CONTROLS.md#mf-transport-and-offset)

## Edit

![Nudge Edit Settings showing Mf jog, Tk navigation, and Playback and clips.](settings-edit.png)

Windows and Linux include **Max fast seek**, **Clip at playhead**, and the Mf **Resolve jog/shuttle** assignment.

The **Mf jog ring** steps through frames. The **Tk navigation rings** jump to cuts, timeline markers or the boundaries of a selected clip. Both groups have independent response settings.

| Setting | How to tune it |
| --- | --- |
| **First step** | How much the ring must move for the first step. Raise it if tiny movements trigger too easily. Lower it if a deliberate nudge feels unresponsive. |
| **Sweep step** | How far a longer turn travels. Lower it for more movement per sweep. Raise it to make long turns gentler. |
| **Acceleration** / **Rolloff** | Raise acceleration to make quick, sustained turns cover more ground. Raise rolloff to soften the strongest part of that response. |
| **Reverse** | Make clockwise movement go backward for that group. |
| **Fast step · A** | Sets the seconds per input count for coarse scrubbing. Hold **Mf A** while turning the Mf ring, or hold **Ripple A** while moving the left ball. |
| **Max fast seek** | Caps each coarse scrub when you hold A. Raise it if long turns still cover too little ground. |
| **Max queued** | Caps how far the Mf or Ripple can seek from pending normal jog input while Resolve is busy. Lower it if a rapid turn can jump too far after a delay. |
| **Jump spacing** | Higher values spread out repeated cut and marker jumps from the Tk rings or Ripple dials. |
| **Reframe · Element** | Sets how quickly Kb and the Baselight-style Tk preset adjust the selected clip. Hold **Kb A** for finer adjustments on Kb. |

To tune the Mf ring, try one small movement and one longer sweep after applying. If the small movement feels right, leave **First step** alone and tune **Sweep step** and **Acceleration** for distance. [Edit control positions and selection rules](CONTROLS.md#resolve-edit)

For older versions of Resolve, turn on **Playback and clips → Clip at playhead**. If the timeline selection API is unavailable, Edit transforms, clip markers and Clip Ends use the single video clip under the playhead on enabled tracks. An overlapping clip leaves the target unavailable. Clip markers and transforms require an unlocked track. Where Resolve supplies its selection, the selected-clip workflow still applies.

### Mf transport

On Windows, Mf Reverse, Stop and Forward use Resolve’s **J**, **K** and **L** shortcuts on Edit and Color. Turn off **Edit → Playback and clips → J / K / L** (also on Home under **Quick**) and apply to use the native Element buttons.

On Windows and Linux, pressing a dedicated playback button clears queued jogs and jumps so an earlier ring movement won’t move the playhead afterwards.

On Linux, the experimental desktop route needs Resolve’s stock **J/K/L** bindings and a verified X11 or XWayland window. If the Mf shows **Transport unavailable**, bring the Resolve project forward and dismiss any open dialog.

## Assignments

![Nudge Settings on Assignments, with Edit, Ripple and Buttons selected. The left hollow dot is assigned to a purple timeline marker.](settings-assignments.png)

1. Choose **Assignments**, then pick a page at the top left (**Color**, **Edit**, **Capture One** or **Warp**), a panel (**Bt**, **Mf**, **Tk**, **Kb** or **Ripple**) and a bank under the panel’s name. You can set up all five supported panel types before plugging them in.
2. Click the button, knob or dial on the panel drawing. Pick its function from the list on the right, or type to filter it. **Disabled** prevents input from that position, and the **Default** button restores its original job. A changed control shows what it **was**.
3. Click **Apply** and return to the editor. The assignments follow the selected page and bank.

While Assignments is open, press a button, knob or dot on the desk to select it in the drawing. The press doesn't act in Resolve until you leave Assignments.

Add **HDR Wheels** to any **Color → Element Bt → Tools** or **Keys** button to open the palette. To reserve a Kb knob for **B/Ofs**, choose **Color → Element Kb → HDR shortcut** and select **HDR Black Offset**. Keep HDR Wheels visible while adjusting the value. Linux support for both assignments is experimental. [HDR controls](CONTROLS.md#hdr-wheels-and-black-offset)

On Windows, the same Bt banks offer **Circle Window**, **Tracker**, **Track Back**, **Track Stop**, **Track Fwd**, **RGB LGG** and **OFX Knobs**. **Tracker** opens a three-button bank. The individual choices act on the open Tracker palette. **Prev Node** and **Next Node** use a connected Mf on the native Element route. Bt Tools and Keys and Mf Shortcuts also offer **Key ·** actions that press Resolve's default keyboard shortcut: Highlight, Split Screen, Bypass All Grades, Cinema Viewer, Add Outside Node, Reset Grades and Nodes, Next and Previous Version, and Enable/Disable Current Node. They only fire with Resolve in front and no key held, and they follow Resolve's default keyboard, not a customised one. Choose **Color → Element Kb → RGB LGG** or **OFX** to move the individual knobs. Tap Kb A or B to return to the regular layout. [RGB and OFX use](CONTROLS.md#rgb-lift-gamma-and-gain)

![Nudge Assignments with Color, Element Bt and Tools selected. The first four buttons are assigned to Circle Window, Tracker, RGB LGG and OFX Knobs.](settings-color-shortcuts.png)

[See the RGB LGG assignments](settings-rgb-lgg.png) · [OFX effects](OFX-EFFECTS.md)

On Windows and Linux, the Tk layout defaults to **Nudge default**. Choose **Assignments → Tk → Tk layout → Baselight-style** (or **Tk layout** on Home) and apply the change to use the Tk wheels for clip transforms on Edit and Contrast, Pivot and Offset on Color Primary A. The Tangent route requires a connected Kb for the Color preset. Linux Remote Panel sends those adjustments directly. Select **Nudge default** again to restore your usual assignments. [Baselight-style control map](CONTROLS.md#baselight-style-tk-preset)

![Nudge Assignments with Color and Element Tk selected and Baselight-style chosen for the Tk layout.](settings-tk-preset.png)

On Windows with the Nudge default Tk layout, **Tk A** (on Home, and on the Tk Color page of Assignments) chooses what Tk **A** does on Color. **Resolve** keeps Resolve’s own A action and is the default. **Offset** makes A switch every Tk ball to RGB Offset and every ring to Master Offset, with the reset dots resetting Offset, until you press A again. It goes through the Kb Offset route, so connect a Kb. **Cursor** turns the Tk balls and the Mf ball into a mouse until you press A again: the rings scroll, the left reset dots left-click and the right ones right-click. Cursor works without Resolve in front. From 1.3.2 it is only offered if you already use it; **Mf cursor** covers mouse work without a latched mode on the grading balls. [Tk controls](CONTROLS.md#tk-wheels)

**Mf cursor** (on Home under **Quick**, Windows) turns the Mf into a mouse on its own, whatever the Tk does: the ball moves the pointer, the ball reset dot left-clicks and the ring reset dot right-clicks. While Resolve is in front the ring keeps its own job (Master Offset or **Resolve jog/shuttle** from **Mf Offset**, or the Edit ring); in any other window it scrolls. The Mf’s other buttons keep their jobs and its right screen says it is a cursor and what the ring does. **Always** keeps it that way. **Outside Resolve** switches it on whenever Resolve isn’t the window in front and back to Offset when you return, with nothing to press. **Off** is the default.

| Page | What you can assign |
| --- | --- |
| **Resolve Color** | Bt Tools and Keys, Mf Shortcuts, Timeline and Nodes & Stills, Kb Primary A/B knobs, and the Tk/Ripple rings or dials and their reset buttons. Under **Mf → Offset**, choose **Master Offset**, **Resolve jog/shuttle** or **Disabled**. |
| **Resolve Edit** | Bt/Mf markers and filters, Mf jog or navigation, Tk buttons and navigation rings, and Kb reframing. The Mf ring can pass through **Resolve jog/shuttle**. Ripple has separate assignments for regular buttons and dials, A/B taps, held-A marker buttons, and held-B framing dials and resets. |
| **Stock Capture One** | On Windows, assign native buttons and bank shortcuts, Kb adjustments per bank, Mf ring adjustments, and Tk/Ripple dials and resets. An asterisk marks a control that is unavailable on the active target. |

For example, choose **Edit → Ripple → Buttons** and set the left hollow dot to **Timeline · Purple**. Hold **A** to use that button’s separate clip assignment. On Kb, turning and pushing an assigned knob adjust and reset the same value. On Tk and Ripple, the default dial reset follows its dial. You can set a different reset explicitly.

For a mixed Color layout, choose a bank and assign controls from the other bank. For example, put Temperature next to Contrast on Kb Primary A, or put Add Layer beside Undo on Mf Timeline. Kb needs Bt connected to reach the other Primary bank. On Bt, both Tools and Keys can open tools from Resolve’s two native menus. Unassigned slots in Keys follow the current Resolve tool.

With the native Tangent route, choose **Color → Element Bt → Tools** or **Keys** and set a button to **High Clip** or **Low Clip**. Apply the change, then use that button on the Resolve Color page. Turn the matching knobs on Kb for master or RGB clip thresholds and softness. [Kb control positions](CONTROLS.md#soft-clip)

![Nudge Assignments with Color, Element Bt and Tools selected. The first button is set to High Clip.](settings-soft-clip.png)

On Windows, select **Warp** at the top of **Assignments**, then your panel. Assign **Switch to Tangent Hub / Warp** to a button, a Tk reset dot or Tk **A**, or a Kb knob press. This takes over the press on every page and bank. Bt and Mf show **Warp** in the assigned button’s slot, and Tk shows **A Warp** in its button legend. Kb knob turns keep their existing assignments. Apply the change and close Settings before using the shortcut. Select **Default · Normal button action** to give the press back to its normal bank. **Warp → Set** on Home jumps to the same place. [Switching between Nudge and Warp](SETUP.md#switch-between-nudge-and-tangent-hub)

![Nudge Assignments with Warp and Element Bt selected. Button 1 is assigned to Switch to Tangent Hub / Warp.](settings-warp.png)

**Bank** (below the list) or the reset arrow at the top right restores the selected panel bank. **Reset all** restores every panel and bank and returns the Tk layout to **Nudge default**. Both create a draft that takes effect when you click **Apply**. Profile exports include assignments, the Tk layout and response settings.

Modifier holds and Resolve’s native tool menus still use their original controls. Choose from the functions shown for each bank. The Spektrafilm development bridge has its own layout.

## Capture One

This page is available on Windows.

![Nudge Settings on Capture One with Stock Capture One selected, and its own Knobs response chart and Motion settings.](settings-capture-one.png)

1. Choose **Stock Capture One** under **Connection**. Click **Apply**, then choose **Exit Nudge** from the tray and reopen Nudge. Enable **Tangent device support** in Capture One’s preferences and launch Capture One normally. [Full connection steps](SETUP.md#stock-capture-one)
2. Choose **Knobs**, **Trackballs** or **Rings** to tune Capture One independently of Resolve. The chart, presets and **Motion** settings work the same way as on [Grading](#grading).
3. **Fine · Kb A** controls Kb movement while you hold **Kb A** in a regular Capture One bank. It defaults to **0.25**. Curve and multiplier edits take effect on Apply. Restart Nudge when changing the connection mode.

**Resolve only** is the default connection mode. **Spektrafilm bridge** expects a separate development adapter. For a normal Capture One installation, choose **Stock Capture One**. [Supported builds and verification](COMPATIBILITY.md#capture-one)

## Displays

![Nudge Settings on Displays with the idle timeline, Feedback, Nearby readouts and the screensaver picker with Tide (text) selected.](settings-displays.png)

Click a screensaver tile on the right of **Displays**, then click **Apply**. The choice applies to both idle and startup playback. The reset arrow at the top right returns the Displays settings to their defaults.

The Element displays show **Nudge** and the installed version before and after startup playback. Move any panel control to bring back the live labels immediately.

| Setting | What it changes |
| --- | --- |
| **Screensaver** | Turns the selected animation on or off. This switch also controls startup playback and idle blanking. The tray’s **Screensaver** item and holding **Bt A + B** for two seconds with Resolve in front change the same switch. |
| **Start · min** | Inactivity before the selected pattern starts. Default **2 minutes**. |
| **Blank · min** | Total inactivity before the screens go dark. Default **15 minutes**. Set **0** to keep animating while idle. |
| **Startup pass** | Play one pass when Nudge starts or Resolve connects. |
| **Labels only** | New in 1.3.3, off by default. The panels show control names only: no values, numbers, meters or nearby pictures. Nudge also stops reading values back from Resolve and closes its readout helper, so your knob and ball moves are the only thing it sends. Status words such as **Open HDR** still show. **Value hold**, **Nearby panels** and **Nearby readouts** are hidden while it is on and come back with your earlier choices when you turn it off. |
| **Value hold · s** | How long live values replace labels after you move a control. Default **4 seconds**. **0** shows labels only, but **Labels only** also stops the value reads. |
| **Nearby panels** | While a value changes, the panels beside the control show it with the panels’ own meters and labels. On by default. |
| **Desk order** | Your Element panels from left to right. Drag them on the **Home** page, or click a chip here to move it one place left. Readouts and screensavers follow it. Default **Bt, Mf, Tk, Kb**. |
| **Style** (under **Look**) | **Classic Nudge** keeps the panels as they looked in 1.2.13: no nearby readouts and no name in the screensaver. |
| **Pattern** | The tiles on the right. **Tide (text)** is the default for new settings; saved settings keep theirs. Also **Split Pulse**, **Signal Sweep**, **Shutters**, **Code Rain**, **Cipher Rail**, **Glyph Relay**, **Travelling Square**, **Static**, **Fog**, **Static Rain**, **Decode** and **Meter Wave**. |
| **Speed** · **Gap pause** | How quickly the pattern moves, and the pause at the wide gaps either side of the Tk, wherever it sits in your desk order. |
| **Name in corner** | Show NUDGE and the version in the bottom right corner of the last screen during screensavers. With your name on the screensavers, your name takes the corner. |

### Your name on the panels

![Six styles for your name on the panels, each drawn on one panel screen.](brand-styles.png)

Type your name or studio (and an optional tagline), pick where it shows and how it looks, and click **Test** to see it on the panels now. While the test is showing, every change you make appears straight away. Click **Apply** to keep it.

| Setting | What it changes |
| --- | --- |
| **Your name** · **Tagline** | Up to 32 characters each. Big letters draw A–Z, 0–9 and & - . ! ' + / : ? #; text lettering takes anything the panels' font has. |
| **Show it** | **Off** (default), **Startup**, **Screensavers** (opens each screensaver, comes back every minute and takes the corner) or **Both**. |
| **Lettering** | **Big** draws each letter dot as one character cell, like the NUDGE logo. **Text** uses the panels' font. A name too long for big letters on your desk switches to text. |
| **Style** | **Solid**, **Junk** (letters filled with the panels' junk characters), **Static** (solid letters on a speckled background), **Invert** (dark speckled letters on lit screens), **Shimmer** (keeps twinkling) or **Wide** (double-width letters, for short names). |
| **Spread** | **Desk** flows the name over your panels in desk order, gaps included, a letter never split between screens. **Every** repeats it on each screen. |
| **Reveal** | **Decode** out of junk like the NUDGE logo, **Type** along the desk, **Sweep** with a band of static that crosses the gaps, or **None**. |
| **At startup** | **After** the NUDGE logo, or **Instead** of it. |

![Your name decoding across the desk.](brand-reveal.gif)

### Nearby readouts

Drag the panels on [Home](#home) into your desk order first. Numbers go on the panel next to the control and graphics one panel further out, on either side when the control’s panel sits mid-desk. When two panels are equally close, the side follows the ball: Gain, the Tk’s right ball, reads to the right, and Lift and Gamma to the left. Bt, Mf and Tk draw meters with their built-in cell grid; the Kb shows the same readouts as text. Every option below starts at that behaviour.

![Nearby readouts set to Fixed panels on a Kb, Bt, Tk, Mf desk: numbers on the Tk, graphics on the Mf.](settings-readouts.png)

| Setting | What it changes |
| --- | --- |
| **Show for** | Which controls borrow nearby panels: **Wheels**, **Contrast**, **Saturation**, **Hue**, **Reframe** (Edit) and **OFX**. |
| **Draw** | **Tone curves** for Lift, Gamma, Gain and Contrast, **Balance bars** (warm/cool, green/magenta), **Hue directions** (< RED-MAG, RED-YEL >) and **Kb for readouts** (off keeps the Kb’s labels when readouts would borrow it; the Kb’s own knob values always show). |
| **Placement** | **Nearby** follows the control as described above. **Fixed panels** always uses the same panels: **Numbers on** picks the panel for the numbers and **Graphics on** the panel for the curve or bars (or **Off**). A fixed picture is skipped while its panel’s own control moves. |
| **Ties** (Nearby) | **Follow the ball**, or always **Left** or **Right** when two panels are equally close. |
| **Reach** | **Numbers + graphics**, or **Numbers only** on the next panel. |
| **Sides** | **Both sides**, **Left only** or **Right only** of the control’s panel. |
| **Name highlight** | **Grey**, **Marker** or **Plain** for the moving control’s name. |
| **Meter fill** | **Solid** or **Grey** meters. |

While Capture One is in front, its controls and status occupy the OLEDs. **Value hold** affects confirmed Capture One values there. The screensaver and standby blanking use Nudge’s Resolve or waiting display path.

On Resolve Color, numeric readback from Primaries uses the Windows feedback helper. On Edit, Nudge shows confirmed feedback such as the Mf jog timecode on both platforms. [Platform compatibility](COMPATIBILITY.md)

[Run the Windows display test](DISPLAY-PREVIEW.md)

## Resolve OFX

![The Resolve OFX page with the Pages switches and the Kb OFX bank, where knob 1 keeps Gaussian Blur Strength.](settings-ofx.png)

This page is available on Windows, under **Plug-ins** in the sidebar. **Spektrafilm**, **Canopy** and **Petal** are listed as coming soon.

| Setting | What it changes |
| --- | --- |
| **Load effects automatically** | On for new installs (also on Home → Quick); settings saved before 1.3.2 keep it off. When the selected node has an effect and Resolve’s Effects panel is open, the Kb shows its pages without pressing **OFX Knobs**, and drops back when you pick a node without one. Leaving the pages with Kb A or B keeps them closed until you pick another node or effect. |
| **Curated first page** | On by default. Known effects such as Glow, Film Grain and Vignette start with their most used controls. Off lists every control in Resolve’s order. |
| **Blend on knob 12** | On by default. Keeps the effect’s Blend on the last knob of every page. Off gives every page twelve controls. |

Below the switches, the **Element Kb** drawing holds the saved Gaussian Blur Strength knob from earlier profiles. **Bt · OFX Knobs** at the top right jumps to the Bt assignment that opens the pages. [OFX effects on the panels](OFX-EFFECTS.md)

## Linux with Ripple

![Nudge 1.2.13 Settings on Linux with Ripple connected, showing the Dials group and separate Ripple fine multiplier.](settings-ripple-linux.png)

Linux 1.2.13 uses the earlier Settings window shown here. Choose **Grading → Dials** to tune Ripple’s three grading dials. **Ripple fine adjustment** sets the multiplier for holding **B**. With Ripple alone, the sidebar shows **Grading**, **Edit** and **Assignments**. Connect an Element module to bring back **Displays**.

## Save, reset and share profiles

| Control | What happens |
| --- | --- |
| **Apply** (Ctrl+Enter) | Applies and saves all pending edits, including edits made on other pages. The bar at the bottom shows how many are unapplied, and when a Capture One mode change needs a restart. |
| **Discard** | Throws away every unapplied edit. |
| Reset arrow (top right) | Restores defaults for the current page’s controls, including tuning groups hidden behind tabs. On Assignments and Resolve OFX it resets the selected bank. Click **Apply** to use those defaults. To reset the Capture One connection mode, choose **Resolve only**. |
| **Export** (Home → Profile) | Saves the entire current draft as a JSON file, including edits you have yet to apply. Use this to back up your setup before experimenting. |
| **Import** (Home → Profile) | Loads the file into the draft across all pages. Fields missing from the file take their defaults. Review it and click **Apply** to start using it. Profiles saved by earlier versions import unchanged. |
| Close (× or Esc) | Closes Settings and discards unapplied edits. On Windows, Nudge keeps running in the tray. Choose **Exit Nudge** there to stop it. On Linux, reopen **Nudge for Resolve** after closing Settings. |

The panel order you drag on Home is saved in your profile as **Desk order**.

[Install and connect Nudge](SETUP.md) · [Control layouts](CONTROLS.md) · [Troubleshooting](TROUBLESHOOTING.md)
