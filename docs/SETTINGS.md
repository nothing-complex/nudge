# Customise Nudge

On **Windows**, open Nudge, then right-click its dot-tile icon near the clock and choose **Settings…**. The arrow beside the clock opens the hidden icons. Double-clicking the Nudge icon also opens Settings.

On the **Linux 1.3.10 preview**, open **Nudge Settings** or run `nudge-element settings` with Nudge running. Save and return to the project. On the published Linux 1.2.13 release, stop Nudge before Settings and restart it afterwards. [Linux preview details](../linux/PARITY.md)

Windows screenshots use simulated panels in 1.3.8 and earlier builds. Jump to [OFX pins](#resolve-ofx), [calibration](#calibrate-your-controls) and [custom keyboard shortcuts](#custom-keyboard-shortcuts). Linux 1.2.13 uses the earlier Settings window with **Apply changes**, **Reset page**, **Export profile…** and **Import profile…** along the bottom. [Linux with Ripple](#linux-with-ripple)

[Find a setting](#find-a-setting) · [Home](#home) · [Grading](#grading) · [Edit](#edit) · [Assignments](#assignments) · [Capture One](#capture-one) · [Displays](#displays) · [Resolve OFX](#resolve-ofx) · [Linux with Ripple](#linux-with-ripple) · [Save, reset and share profiles](#save-reset-and-share-profiles)

Settings opens to fit Home and grows for taller tabs when there’s room above the taskbar. Move or resize it to keep your preferred size for the rest of the session. Longer pages scroll when needed.

**Windows 1.3.8.** Scroll anywhere over a setting to move the page. To change a number, drag its slider, type a value or use the up and down arrows in the number field. Long lists in Assignments scroll separately.

On Windows, Settings follows **Accessibility → Visual effects → Animation effects** when it opens. Turn that off and reopen Settings for instant transitions. Panel response and screensavers are independent of these effects.

The sidebar lists **Home**, **Grading**, **Edit** and **Assignments**, then **Capture One** and **Displays**, then **Resolve OFX** under **Plug-ins**. The chips at the top right show which panels are connected. Set `NUDGE_NATIVE_FRAME=1` before starting Nudge if you prefer the standard Windows title bar.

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

Hover over a label or icon for help. **Import** and **Export** are at the top right of Home. [Profiles](#save-reset-and-share-profiles)

- **Your desk.** Each Element panel and Ripple, with a green dot when it’s connected. Drag the panels sideways into the order they sit on your desk. Nearby readouts and screensavers follow that order. [Nearby readouts](#nearby-readouts)
- **Knobs, Trackballs and Rings.** A small response curve and the **Balanced**, **Precision** and **Fast sweep** presets for each group. The arrow opens the full group on **Grading**.
- **Changed.** Every setting that differs from its default, with its old and new value. Click one to go to it. **All** shows the full list.
- **Quick.** **Tk layout** (Nudge or Baselight), **Tk A** (Resolve or Offset; Cursor stays for anyone already using it), **Mf cursor** (Off, Outside Resolve, Always or Always + scroll on Windows), **Auto-load OFX**, **Follow palettes** and **Open palettes for knobs** (Windows), **J / K / L** for Mf playback, the **Screensaver** switch and the **Warp** shortcut.
- **Extras** (Windows). Small circles show the Kb knobs and squares show the Bt buttons. Click the map beside **Black Offset**, **RGB LGG** or **OFX Knobs** to jump to that exact position. The switch changes the draft assignment. Check which tool it replaces before clicking **Apply**. Turning a shortcut off restores the default for its position.

**Follow palettes** decides how the panels follow Resolve's Color page palettes, looked at once the mouse and keyboard go quiet, never during a turn:

| Choice | What happens |
| --- | --- |
| **Off** | The panels change only when you press something. Default for settings saved before 1.3.2. |
| **HDR** | Opening HDR Wheels puts its sliders on Kb (Black Offset on the knob it has in **HDR shortcut**, otherwise knob 1). Kb A or B goes back; closing HDR hands Kb back. Default for new installs. |
| **All** | As HDR, and clicking Curves, Qualifier, Window, Sizing, Key, Blur or Primaries switches Bt and Kb to that tool, as its Bt key would. |

**Open palettes for knobs** (on by default) lets a knob open the palette it needs: HDR and Primaries share Resolve's left palette slot, so Black Offset opens HDR Wheels and an RGB LGG knob opens Primaries.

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

### Calibrate your controls

**Windows.** Connect the panel and open Settings from the tray. Resolve can stay closed.

1. For grading, choose **Grading**, select a group and click **Calibrate…** beside **Motion**. For a one-frame jog or one navigation jump, choose **Edit** and click **Calibrate…** on the relevant card.
2. Use the control named in the window. Make one small turn or roll, then wait for **Ready**. Repeat twice. The three bars show how many movements Nudge has measured. Nudge pauses panel input to your apps while you measure.
3. Check the suggested change. On Grading, **Fine**, **Normal** and **Bold** give progressively more adjustment for the same movement. Choose **Start again** to retake the samples or **Cancel** to leave your draft alone.
4. Choose **Use setting** to put the value in your draft. Select **Apply** to save or **Discard** to undo unsaved changes.

Grading uses the middle response of the three samples and changes only the group's **Sensitivity**. The amount you see in Resolve varies by parameter. For Edit, Nudge looks for a **First step** that gives a single frame or jump on at least two tries. Your sweep, acceleration, rolloff and direction settings stay put. Ripple uses the left ball for jog and its left dial for navigation. Element uses the Mf ring and left Tk ring.

### RGB Lift, Gamma and Gain

On Windows with Element Kb, select **Grading → RGB LGG** to tune sensitivity, acceleration, rolloff, dead zone and direction for the RGB bank. The regular **Knobs** group keeps its own curve. Existing profiles start with the curve you had under **Knobs**. **Kb A** still applies the Color fine multiplier.

For a lighter touch, try **0.05** under **Grading → RGB LGG → Sensitivity**. You can type values down to **0.01** here and under **Grading → Knobs**. Small movements accumulate during a turn. A direction change discards any leftover fraction of a drag.

In **Assignments → Color → Kb → RGB LGG**, select any of the twelve knobs. Try **Saturation** on 10, **HDR Black Offset** on 11 and **Pivot** on 12. The last row stays empty until you assign it. With **Open palettes for knobs** on, switching between Black Offset and RGB can change the visible Resolve palette while Kb keeps your layout.

![Nudge Settings showing the separate RGB LGG response curve](settings-rgb-response.png)

[Open the RGB LGG bank](CONTROLS.md#rgb-lift-gamma-and-gain)

### Mf Offset

On Windows or the Linux 1.3.10 preview, right-click the Nudge tray icon and choose **Mf cursor → Outside Resolve** to use the ball as a mouse in other apps and for Offset in Resolve. Enable **Mf RGB Offset** too. Both **Always** and **Always + scroll** keep the ball in mouse mode even when RGB Offset is enabled. Both settings are independent.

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

On Windows, keep **Edit → Playback and clips → J / K / L** on for Resolve’s keyboard transport on Edit and Color. You can also find it under **Home → Quick**. Turn it off and click **Apply** to use the native Element buttons.

| Mf gesture | Resolve action in 1.3.10 |
| --- | --- |
| Tap Reverse, Stop or Forward | J, K or L |
| Hold Stop and tap Reverse or Forward | Step one frame per tap |
| Hold Stop, then hold a direction for about a third of a second | Move slowly until you release the direction |
| Tap the same direction again during playback | Increase playback speed |
| Tap the opposite direction | Reverse playback |

Use Resolve’s standard J/K/L bindings with your project in front. Release held buttons before switching pages or apps. Nudge releases its keys if the target changes or the Mf disconnects.

On Windows and Linux, pressing a dedicated playback button clears queued jogs and jumps so an earlier ring movement won’t move the playhead afterwards.

On Linux, the experimental desktop route needs Resolve’s stock **J/K/L** bindings and a verified X11 or XWayland window. If the Mf shows **Transport unavailable**, bring the Resolve project forward and dismiss any open dialog.

## Assignments

![Nudge Settings on Assignments, with Edit, Ripple and Buttons selected. The left hollow dot is assigned to a purple timeline marker.](settings-assignments.png)

1. Choose **Assignments**, then pick a page at the top left (**Color**, **Edit**, **Capture One** or **Warp**), a panel (**Bt**, **Mf**, **Tk**, **Kb** or **Ripple**) and a bank under the panel’s name. You can set up all five supported panel types before plugging them in.
2. Click the button, knob or dial on the panel drawing. Pick its function from the list on the right, or type to filter it. **Disabled** prevents input from that position. From Windows 1.3.9, the corresponding Edit label is blank on the panel. **Default** restores the original action and label. Hover over a changed slot to see its default.
3. Click **Apply** and return to the editor. The assignments follow the selected page and bank.

While Assignments is open, press a button, knob or dot on the desk to select it in the drawing. The press doesn't act in Resolve until you leave Assignments. A blue outline marks the selection. Orange marks changes. Hover over a numbered position to see its row and column. In a narrow window, scroll below the diagram to see the choices.

Add **HDR Wheels** to any **Color → Element Bt → Tools** or **Keys** button to open the palette. To reserve a Kb knob for **B/Ofs**, choose **Color → Element Kb → HDR shortcut** and select **HDR Black Offset**. Keep HDR Wheels visible while adjusting the value. Linux support for both assignments is experimental. [HDR controls](CONTROLS.md#hdr-wheels-and-black-offset)

On Windows, the same Bt banks offer **Circle Window**, **Tracker**, **Track Back**, **Track Stop**, **Track Fwd**, **RGB LGG** and **OFX Knobs**. **Tracker** opens a three-button bank. The individual choices act on the open Tracker palette. **Prev Node** and **Next Node** use a connected Mf on the native Element route. Bt Tools and Keys and Mf Shortcuts also offer **Key ·** actions that press Resolve's default keyboard shortcut: Highlight, Split Screen, Bypass All Grades, Cinema Viewer, Add Outside Node, Reset Grades and Nodes, Next and Previous Version, and Enable/Disable Current Node. They only fire with Resolve in front and no key held, and they follow Resolve's default keyboard, not a customised one. Choose **Color → Element Kb → RGB LGG** or **OFX** to move the individual knobs. Tap Kb A or B to return to the regular layout. [RGB and OFX use](CONTROLS.md#rgb-lift-gamma-and-gain)

On the [Linux 1.3.10 preview](../linux/PARITY.md#soft-clip), use the same positions and keep Custom Curves visible. Selecting a master knob links the channels again.

![Nudge Assignments with Color, Element Bt and Tools selected. The first four buttons are assigned to Circle Window, Tracker, RGB LGG and OFX Knobs.](settings-color-shortcuts.png)

[See the RGB LGG assignments](settings-rgb-lgg.png) · [OFX effects](OFX-EFFECTS.md)

On Windows and Linux, the Tk layout defaults to **Nudge default**. Choose **Assignments → Tk → Tk layout → Baselight-style** (or **Tk layout** on Home) and apply the change to use the Tk wheels for clip transforms on Edit and Contrast, Pivot and Offset on Color Primary A. The Tangent route requires a connected Kb for the Color preset. Linux Remote Panel sends those adjustments directly. Select **Nudge default** again to restore your usual assignments. [Baselight-style control map](CONTROLS.md#baselight-style-tk-preset)

![Nudge Assignments with Color and Element Tk selected and Baselight-style chosen for the Tk layout.](settings-tk-preset.png)

On Windows with the Nudge default Tk layout, **Tk A** (on Home, and on the Tk Color page of Assignments) chooses what Tk **A** does on Color. **Resolve** keeps Resolve’s own A action and is the default. **Offset** makes A switch every Tk ball to RGB Offset and every ring to Master Offset, with the reset dots resetting Offset, until you press A again. It goes through the Kb Offset route, so connect a Kb. **Cursor** turns the Tk balls and the Mf ball into a mouse until you press A again: the rings scroll, the left reset dots left-click and the right ones right-click. Cursor works without Resolve in front. From 1.3.2 it is only offered if you already use it; **Mf cursor** covers mouse work without a latched mode on the grading balls. [Tk controls](CONTROLS.md#tk-wheels)

### Mf cursor

On Windows or the Linux 1.3.10 preview, use **Home → Quick → Mf cursor** and click **Apply**, or right-click the Nudge tray icon and choose **Mf cursor** for an immediate switch.

| Mode | In Resolve | Outside Resolve |
| --- | --- | --- |
| **Off** (default) | Assigned ball and ring | Mouse off |
| **Outside Resolve** | Assigned ball and ring | Mouse and scroll |
| **Always** | Mouse ball and assigned ring | Mouse and scroll |
| **Always + scroll** | Mouse ball and scroll wheel | Mouse and scroll |

In mouse mode the ball dot left-clicks and the ring dot right-clicks. When the display says **Ring scrolls**, point at the area to scroll and turn the ring. Jog, shuttle and Master Offset stay assigned but receive no ring movement. Return to **Always** to resume them. The Tk wheels keep their own controls.

On Windows, use **Assignments → Edit or Color → Mf → Reset buttons** to change either dot for that page. Choose a keyboard shortcut, **Left click**, **Right click** or **Disabled**. **Default** follows your cursor and reset settings. Click **Apply**, then leave Assignments. Hold a dot while moving the ball to drag, or hold a shortcut until you lift your finger. Outside Resolve, the regular mouse controls still follow **Mf cursor**.

Under **Cursor feel**, choose a response and click **Apply**.

- **Precision** (default in 1.3.6) sends small ball movements one-to-one and accelerates larger rolls. Scrolling eases in and out with the ring and stops when you stop.
- **Classic** uses the 1.3.5 ball acceleration and scroll rate.

This changes only the Mf mouse response. Windows pointer settings, panel hardware, RGB Offset, jog and grading sensitivity stay as they are.

| Page | What you can assign |
| --- | --- |
| **Resolve Color** | Bt Tools and Keys, Mf Shortcuts, Timeline and Nodes & Stills, Kb Primary A/B knobs, and the Tk/Ripple rings or dials and their reset buttons. Under **Mf → Offset**, choose **Master Offset**, **Resolve jog/shuttle** or **Disabled**. |
| **Resolve Edit** | Bt/Mf markers and filters, Mf jog or navigation, Tk buttons and navigation rings, and Kb reframing. The Mf ring can pass through **Resolve jog/shuttle**. Ripple has separate assignments for regular buttons and dials, A/B taps, held-A marker buttons, and held-B framing dials and resets. |
| **Stock Capture One** | On Windows, assign native buttons and bank shortcuts, Kb adjustments per bank, Mf ring adjustments, and Tk/Ripple dials and resets. An asterisk marks a control that is unavailable on the active target. |

For example, choose **Edit → Ripple → Buttons** and set the left hollow dot to **Timeline · Purple**. Hold **A** to use that button’s separate clip assignment. On Kb, turning and pushing an assigned knob adjust and reset the same value. On Tk and Ripple, the default dial reset follows its dial. You can set a different reset explicitly.

For a mixed Color layout, choose a bank and assign controls from the other bank. For example, put Temperature next to Contrast on Kb Primary A, or put Add Layer beside Undo on Mf Timeline. Kb needs Bt connected to reach the other Primary bank. On Bt, both Tools and Keys can open tools from Resolve’s two native menus. Unassigned slots in Keys follow the current Resolve tool.

With the native Tangent route, choose **Color → Element Bt → Tools** or **Keys** and set a button to **High Clip** or **Low Clip**. Apply the change, then use that button on the Resolve Color page. Turn the matching knobs on Kb for master or RGB clip thresholds and softness. [Kb control positions](CONTROLS.md#soft-clip)

On the [Linux 1.3.10 preview](../linux/PARITY.md#soft-clip), use the same positions and keep Custom Curves visible. Selecting a master knob links the channels again.

![Nudge Assignments with Color, Element Bt and Tools selected. The first button is set to High Clip.](settings-soft-clip.png)

On Windows, select **Warp** at the top of **Assignments**, then your panel. Assign **Switch to Tangent Hub / Warp** to a button, a Tk reset dot or Tk **A**, or a Kb knob press. This takes over the press on every page and bank. Bt and Mf show **Warp** in the assigned button’s slot, and Tk shows **A Warp** in its button legend. Kb knob turns keep their existing assignments. Apply the change and close Settings before using the shortcut. Select **Default · Normal button action** to give the press back to its normal bank. **Warp → Set** on Home jumps to the same place. [Switching between Nudge and Warp](SETUP.md#switch-between-nudge-and-tangent-hub)

![Nudge Assignments with Warp and Element Bt selected. Button 1 is assigned to Switch to Tangent Hub / Warp.](settings-warp.png)

**Bank** (below the list) or the reset arrow at the top right restores the selected panel bank. **Reset all** restores every panel and bank and returns the Tk layout to **Nudge default**. Both create a draft that takes effect when you click **Apply**. Profile exports include assignments, the Tk layout and response settings.

Modifier holds and Resolve’s native tool menus still use their original controls. Choose from the functions shown for each bank. The Spektrafilm development bridge has its own layout.

### Custom keyboard shortcuts

**Windows, from 1.3.5.** On Edit, any of the twelve grid buttons on Bt and any of the twelve on Mf can replace its marker with a shortcut. Keep the others as markers if you like. Check the keys in Resolve’s Keyboard Customization first.

1. In **Assignments**, choose the page, panel, bank and button. On **Color**, use the Bt Tools or Keys bank or any Mf grid bank. On **Edit**, use Bt, Mf or Tk Buttons, or Ripple Buttons, hold A buttons or A/B taps.
2. Choose **Shortcut…**, select the box and press one key with any combination of Ctrl, Alt and Shift. Give it a label of up to ten plain ASCII characters, including spaces. **Prev Frame** and **Next Frame** both fit.
3. Select **Use shortcut** and check the recorded keys. **Apply**, leave Assignments and bring the Resolve project forward. To restore a button later, choose **Default** and **Apply**.

![Mf button 1 on Edit with C labelled Pointer. Choose Shortcut at the bottom of the right-hand panel to record your own keys.](settings-edit-shortcut.png)

For example, if you use **Ctrl+B** to split a clip, record **Ctrl+B** and type **Blade**. The chosen label appears on the panel’s screen. This assigns one key or key combination per button. Macros, the Windows key and reserved system combinations such as Alt+Tab are unavailable. The fixed Mf transport keys keep their functions.

**Held shortcuts in Windows 1.3.8.** If **Playback → Go To → Mouse Pointer** is **C** in your Resolve preset, assign **C** to an Edit button on Mf. Hold the button to hold **C**, then let go to release it. Existing assignments pick this up automatically. Nudge releases held shortcuts if you switch pages, leave the project or disconnect that panel. Ripple’s **A/B taps** fire on release because holding A or B also selects a bank.

The shortcut follows the focused control in Resolve. Click out of text fields before using it. Nudge skips stale presses and refuses to send while you hold a modifier or the assigned key. A global Warp shortcut still takes priority, as do the Tk reset controls used by the Baselight-style Edit layout. Custom Color shortcuts can change nodes, so Nudge clears the previous effect binding as a precaution. With automatic loading off, select your effect again.

**Home → Export** saves each button’s key, modifiers and label. **Home → Import** loads the whole layout into a draft. Review the keys and click **Apply** to keep it after restarting Nudge. This does not change Resolve’s own keyboard preset.

Existing 1.3.5 and 1.3.6 shortcuts load as saved. If you share a profile with someone on either version, use labels of nine characters or fewer. Those builds drop the entire assignment for a ten-character label. Older builds without custom keys may drop all custom shortcuts.

## Capture One

This page is available on Windows.

![Nudge Settings on Capture One with Stock Capture One selected, and its own Knobs response chart and Motion settings.](settings-capture-one.png)

1. Choose **Stock Capture One** under **Connection**. Click **Apply**, then choose **Exit Nudge** from the tray and reopen Nudge. Enable **Tangent device support** in Capture One’s preferences and launch Capture One normally. [Full connection steps](SETUP.md#stock-capture-one)
2. Choose **Knobs**, **Trackballs** or **Rings** to tune Capture One independently of Resolve. The chart, presets and **Motion** settings work the same way as on [Grading](#grading).
3. **Fine · Kb A** controls Kb movement while you hold **Kb A** in a regular Capture One bank. It defaults to **0.25**. Curve and multiplier edits take effect on Apply. Restart Nudge when changing the connection mode.

**Resolve only** is the default connection mode. **Spektrafilm bridge** expects a separate development adapter. For a normal Capture One installation, choose **Stock Capture One**. [Supported builds and verification](COMPATIBILITY.md#capture-one)

## Displays

![Nudge Settings on Displays with the idle timeline, Feedback, Nearby readouts and the screensaver picker with Tide (text) selected.](settings-displays.png)

In **Desk preview**, click **Lift**, **Gain** or **Contrast**. The blue tile shows the panel you would move. The others show where values, bars and curves would appear. Try changing **Desk order** or **Placement**. The preview uses a full four-panel example, even with no hardware attached. It sends nothing to Resolve or the panels.

Click a screensaver tile, then **Apply**. The choice applies to idle and startup playback. Under **Idle**, the blue line shows when the pattern plays. A blank time at or before the start skips the animation, except **0**, which keeps it looping.

In Windows 1.3.6, the launch logo or your custom startup name plays once. Idle goes straight to your pattern unless you chose to show a custom name on screensavers. The screens go straight to black at standby. Move any panel control to bring back the live labels immediately.

| Setting | What it changes |
| --- | --- |
| **Screensaver** | Turns the selected animation on or off. This switch also controls startup playback and idle blanking. The tray’s **Screensaver** item and holding **Bt A + B** for two seconds with Resolve in front change the same switch. |
| **Start · min** | Inactivity before the selected pattern starts. Default **2 minutes**. |
| **Blank · min** | Total inactivity before the screens go dark. Default **15 minutes**. Set **0** to keep animating while idle. |
| **Startup pass** | Play one pass when Nudge starts. Reconnecting to Resolve or returning from Warp keeps your controls available. |
| **Labels only** | New in 1.3.3, off by default. The panels show control names only: no values, numbers, meters or nearby pictures. Nudge also stops reading values back from Resolve and closes its readout helper, so your knob and ball moves are the only thing it sends. Status words such as **Open HDR** still show. **Value hold**, **Nearby panels** and **Nearby readouts** are hidden while it is on and come back with your earlier choices when you turn it off. |
| **Value hold · s** | How long live values replace labels after you move a control. Default **4 seconds**. **0** shows labels only, but **Labels only** also stops the value reads. |
| **Nearby panels** | While a value changes, the panels beside the control show it with the panels’ own meters and labels. On by default. |
| **Desk order** | Your Element panels from left to right. Drag them on the **Home** page, or click a chip here to move it one place left. Readouts and screensavers follow it. Default **Bt, Mf, Tk, Kb**. |
| **Style** (under **Look**) | **Classic Nudge** keeps the panels as they looked in 1.2.13: no nearby readouts and no name in the screensaver. |
| **Theatre mode** (under **Look**) | Light text on black for live labels and values. Leaves OLED brightness, nearby graphics and animations alone. Turn off **Nearby panels**, **Startup pass** and the screensaver separately for a darker room. |
| **Pattern** | Select a tile on the right and click **Apply**. **Tide (text)** stays the default. Windows 1.3.6 adds **Node Run**, **RGB Parade** and **Print Wipe**. Other choices include **Split Pulse**, **Signal Sweep**, **Shutters**, **Code Rain**, **Cipher Rail**, **Glyph Relay**, **Travelling Square**, **Static**, **Fog**, **Static Rain**, **Decode** and **Meter Wave**. |
| **Speed** · **Gap pause** | How quickly the pattern moves, and the pause at the wide gaps either side of the Tk, wherever it sits in your desk order. |
| **Name in corner** | Show NUDGE and the version in the bottom right corner of the last screen during screensavers. With your name on the screensavers, your name takes the corner. |

### Grading screensavers

The first three tiles on **Displays** use the Element screens in your desk order. Nudge generates the animation locally. Your footage and grade stay untouched.

- **Node Run** sends a pulse through a chain of serial and parallel nodes from Input to Output.
- **RGB Parade** simulates three scope traces on each display. The signals drift in and out of alignment.
- **Print Wipe** moves a comparison line across the desk, turning a film negative into a moonlit mountain scene and back.

### Your name on the panels

![Six styles for your name on the panels, each drawn on one panel screen.](brand-styles.png)

Under **Displays → Signature**, type your name or studio and an optional tagline. Pick where it shows and how it looks, then click **Test** to see it on the panels. Flip through styles during the preview and the panels show your latest choice after a brief pause. **Test** replays the reveal. **Apply** saves your changes.

| Setting | What it changes |
| --- | --- |
| **Your name** · **Tagline** | Up to 32 characters each. Big letters draw A–Z, 0–9 and & - . ! ' + / : ? #; text lettering takes anything the panels' font has. |
| **Show it** | **Off** (default), **Startup**, **Screensavers** (opens each screensaver, comes back every minute and takes the corner) or **Both**. |
| **Lettering** | **Big** draws each letter dot as one character cell, like the NUDGE logo. **Text** uses the panels' font. A name too long for big letters on your desk switches to text. |
| **Style** | **Solid**, **Junk** (letters filled with the panels' junk characters), **Static** (solid letters on a speckled background), **Invert** (dark speckled letters on lit screens), **Shimmer** (keeps twinkling) or **Wide** (double-width letters, for short names). |
| **Layout** | **Desk** keeps words together where possible. **Every** repeats your name on each screen. **Fill all** divides it across all five displays, one letter per screen for a five-letter name. Shorter names repeat. **Custom** lets you write on each display separately. |
| **Reveal** | **Decode** out of junk like the NUDGE logo, **Type** along the desk, **Sweep** with a band of static that crosses the gaps, or **None**. |
| **At startup** | **After** the NUDGE logo, or **Instead** of it. |

![Custom layout with one letter of NUDGE on each display. Kb is selected for editing.](settings-signature.png)

For **Custom**, click **Bt**, **Mf left**, **Mf right**, **Tk** or **Kb** in the preview. Type up to 32 characters on each of the two lines. Short names can use big letters. Adding a second line switches that screen to small text. Clear both lines to leave a screen dark during the logo. Your words stay with that screen if you change desk order.

Use **Test** to preview the whole desk. Pick **Startup**, **Savers** or **Both** under **Show it** and click **Apply**. Switching layouts keeps your custom text and your shared name separate.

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

On the [Linux 1.3.10 preview](../linux/PARITY.md#resolve-ofx), keep the effect and the selected node visible. The same editor can assign recognized sliders, switches and lists. Press **OFX Knobs** on Bt to reveal recognized groups on a single-page effect or to cycle through multiple pages. Expand any remaining groups by hand.

In Windows 1.3.10, **Assignments → Color → Kb → OFX** and **Plug-ins → Resolve OFX** open the same editor. You can set up knobs with Resolve closed.

**To move Blur Strength to knob 2**, choose **Gaussian Blur** at the top, click **knob 2**, choose **Strength** and click **Apply**. **Default** restores the old position.

![Gaussian Blur Strength moved to the second knob without opening Resolve.](settings-ofx-blur.png)

The effect picker includes Gaussian Blur, Glow, Film Grain, Vignette, Sharpen, Halation, Lens Blur, Mosaic Blur and Color Space Transform. Windows 1.3.8 also includes **Color Compressor**. The latest detected effect opens automatically. Choose a different effect or select a knob to keep editing that layout.

![Color Compressor with Hue, Saturation and Luminance on the top row, and Blend on knob 12.](settings-ofx-compressor.png)

*Windows 1.3.7 with simulated panels. Set the target colour in Resolve.*

Nudge remembers other plug-ins after seeing their controls in Resolve once. **Missing effect?** opens a [visual guide](OFX-EFFECTS.md#learn-another-effect). For manual loading and paging, select **Assign FX page button**, choose a Bt Tools position and click **Apply**.

![Nudge Settings showing Glow with Source Recovery pinned to Kb knob 1 at half speed.](settings-ofx-pins.png)

*Windows 1.3.7 with simulated panel connections and recorded effect controls.*

The list uses a dial for sliders, a power symbol for switches and steps for dropdowns. Hover for the full control path. You can search by group name. Controls that share a name keep their group in the list.

| Setting | What it changes |
| --- | --- |
| **Auto-load** | On for new installs (also on Home → Quick as **Auto-load OFX**); settings saved before 1.3.2 keep it off. When the selected node has an effect and Resolve’s Effects panel is open, the Kb shows its pages without pressing **OFX Knobs**, and drops back when you pick a node without one. Leaving the pages with Kb A or B keeps them closed until you pick another node or effect. |
| **Curated first page** | On by default. Known effects such as Glow, Film Grain and Vignette start with their most used controls. Off lists every control in Resolve’s order. |
| **Blend on knob 12** | On by default. Keeps the effect’s Blend on the last knob of every page. Off gives every page twelve controls. |

Use the arrows above the Kb drawing to preview other pages without changing the physical panel. Pick a knob from 1–11 on page one and search for a control, or select a control on a later page and choose **Pin to page 1**. **Default** removes a pin and **Clear pins** removes all pins for this effect.

Select a slider on any page and choose **Slider speed**. For example, 0.5× gives Glow’s Source Recovery a finer response while keeping Spread at normal speed. For a dropdown, increase **Steps per choice** if you skip options. **Reset tuning** lets you restore a control to its default even when the effect is offline. Click **Apply** to save. [Walk through the Glow example](OFX-EFFECTS.md#tune-a-control)

Choose a knob that represents a checkbox, then **Assign Bt button**. The menu shows which tool the switch temporarily replaces on Bt Tools. Use **Bt switches** to remove individual switches, even after a restart. **Clear pins** only resets Kb positions. [See how to put Secondary Glow on Bt 12](OFX-EFFECTS.md#put-a-switch-on-bt).

Older Gaussian Blur Strength placements carry over. Clearing a new pin restores the previous placement. **FX pages** shows the assigned Bt bank and button when set.

## Linux with Ripple

![Nudge 1.2.13 Settings on Linux with Ripple connected, showing the Dials group and separate Ripple fine multiplier.](settings-ripple-linux.png)

Linux 1.2.13 uses the earlier Settings window shown here. Choose **Grading → Dials** to tune Ripple’s three grading dials. **Ripple fine adjustment** sets the multiplier for holding **B**. With Ripple alone, the sidebar shows **Grading**, **Edit** and **Assignments**. Connect an Element module to bring back **Displays**.

## Save, reset and share profiles

| Control | What happens |
| --- | --- |
| **Apply** (Ctrl+Enter) | Applies and saves all pending edits, including edits made on other pages. The bar at the bottom shows how many are unapplied, and when a Capture One mode change needs a restart. |
| **Discard** | Throws away every unapplied edit. |
| Reset arrow (top right) | Restores defaults for the current page’s controls, including tuning groups hidden behind tabs. On Assignments it resets the selected bank. With a selected effect on Resolve OFX it clears that effect’s pins and keeps its tuning. Click **Apply** to use those defaults. To reset the Capture One connection mode, choose **Resolve only**. |
| **Home → Export** | Saves the entire current draft as a JSON file, including edits you have yet to apply. Use this to back up your setup before experimenting. |
| **Home → Import** | Loads the file into the draft. Review it and click **Apply**. From 1.3.5, older files without **Auto-load OFX** or **Follow palettes** keep those features off, just as at startup. Explicit choices are preserved. |
| Close (× or Esc) | Closes Settings and discards unapplied edits. On Windows and Linux 1.3.10, Nudge keeps running. Choose **Exit Nudge** from the tray or [Linux fallback menu](../linux/INSTALL.md#tray-and-settings) to stop it. |

The panel order you drag on Home is saved in your profile as **Desk order**.

[Install and connect Nudge](SETUP.md) · [Control layouts](CONTROLS.md) · [Troubleshooting](TROUBLESHOOTING.md)
