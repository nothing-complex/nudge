# Nudge controls

These are the default layouts. Use **Settings → Assignments** to change the functions available on a panel, page and bank. [Assignment walkthrough](SETTINGS.md#assignments)

Nudge 1.3.10 for Windows keeps these layouts. You can [assign your own Resolve keys](SETTINGS.md#custom-keyboard-shortcuts) or [calibrate the response](SETTINGS.md#calibrate-your-controls) without changing the other controls.

- [DaVinci Resolve Color](#resolve-color)
- [DaVinci Resolve Edit](#resolve-edit)
- [Baselight-style Tk preset](#baselight-style-tk-preset)
- [Tangent Ripple](#tangent-ripple)
- [Stock Capture One](#stock-capture-one)

## Tangent Ripple

[Open the Ripple map](nudge-ripple-controls.png) to match the controls to the panel.

On **Color**, the left, middle and right wheels adjust Lift, Gamma and Gain. The filled dot resets color and the hollow dot resets level. **A** keeps Resolve’s native alternate control. Tap **B** for grade bypass or hold **B** while moving a ball or dial for finer adjustment.

On **Edit**, roll the left ball horizontally to jog. The dials jump between cuts, markers and the selected clip’s edges. Tap **A** to cycle the cut track and **B** to cycle the marker filter. Tap any of the six dot buttons to add a timeline marker. Hold **A** while pressing the same button to mark the selected clip. Holding **A** also makes the jog faster.

Hold **B** on **Edit** to adjust one selected video clip on an unlocked track. Release **B** to resume navigation.

| Wheel | Trackball | Dial | Filled dot | Hollow dot |
| --- | --- | --- | --- | --- |
| Left | Position X/Y | Zoom | Reset position | Reset zoom |
| Middle | Crop left/top | Rotation | Reset left/top crop | Reset rotation |
| Right | Crop right/bottom | Opacity | Reset right/bottom crop | Reset opacity |

Edit features require Resolve Studio’s Local scripting. **Grading → Ripple fine adjustment** changes the Color multiplier. On **Edit**, adjust the timeline jog, the Ripple navigation dial curve and the Ripple reframe speed. [Setup](SETUP.md#tangent-ripple-preview)

## Resolve Color

[Open the control map](nudge-resolve-color-controls.png) for the button and knob positions on all four panels.

The custom OLED layout lines up boxed labels with the three columns of physical controls. An asterisk marks a selected native item. Use the tables from left to right as you face each panel.

### Tk wheels

The three trackballs, rings and resets keep Resolve’s native Lift, Gamma and Gain mappings. Tk A and B keep the alternate control and grade bypass actions supplied by Resolve.

On Windows, **Settings → Home → Tk A** changes what **A** does with the Nudge default layout. **Offset** switches every ball to RGB Offset and every ring to Master Offset until you press A again; the reset dots reset Offset. It needs a connected Kb. **Cursor** turns the Tk balls and the Mf ball into a mouse: the rings scroll, the left reset dots left-click and the right ones right-click, until you press A again. **Resolve** is the default. [Tk A setting](SETTINGS.md#assignments)

On Windows, **Settings → Home → Mf cursor** makes the Mf a mouse while Tk keeps grading. The ball moves the pointer, the ball dot left-clicks and the ring dot right-clicks. **Outside Resolve** only uses the mouse in other apps. **Always** keeps the ring’s Resolve assignment, while **Always + scroll** uses it as a mouse wheel everywhere. [Mf cursor](SETTINGS.md#mf-cursor)

On Windows, choose **Assignments → Edit or Color → Mf → Reset buttons** to give the ball and ring dots their own clicks or keyboard shortcuts. Hold the dot to hold the button or key, then lift to release. Choose **Default** to restore the usual reset or mouse action.

### Kb knobs

Tap **A** for Primary A or **B** for Primary B. Hold **A** while turning a control to adjust it more finely. Push a knob to reset the mapped control. Both Primary pages adjust the same grade and put different controls within reach.

| Primary A, left | Middle | Right |
| --- | --- | --- |
| Contrast | Pivot | Saturation |
| Hue | Luma Mix | Master Offset |
| Lift Y | Gamma Y | Gain Y |
| Red Offset | Green Offset | Blue Offset |

| Primary B, left | Middle | Right |
| --- | --- | --- |
| Highlights | Color Boost | Temperature |
| Shadows | Midtone Detail | Tint |
| Contrast | Pivot | Saturation |
| Master Offset | | |

The last two Primary B rows borrow Contrast, Pivot, Saturation and Master Offset from Primary A (new in 1.3.2), so Temperature work needs no flip. Nudge hops to the native Primary bank for those turns and back.

Use **Log** on Bt Tools for the Log controls. Other Bt tools put their native knobs on the Kb.

### Mf transport and Offset

The Mf’s dedicated **Reverse**, **Stop** and **Forward** buttons control playback on Edit and Color. On Windows, Nudge sends Resolve’s **J**, **K** and **L** shortcuts to the focused project. Hold Stop and tap Reverse or Forward to step a frame. Hold the direction too to move slowly. On Linux, the experimental Local scripting and Remote Panel routes send the same shortcuts to Resolve’s focused X11 or XWayland window. The legacy Tangent route passes through the native buttons. [Mf transport settings](SETTINGS.md#mf-transport)

Use **Settings → Assignments → Color → Element Mf → Offset → Resolve jog/shuttle** to give the Mf ring and its reset to Resolve. **Master Offset** is Nudge’s default. The default left display has these shortcuts.

| Left | Middle | Right |
| --- | --- | --- |
| Previous Frame | Next Frame | Grab Still |
| Previous Node | Next Node | Play Still |
| Undo | Redo | Node On/Off |
| Add Serial | Add Parallel | Loop |

Press **Mf A** for the full timeline bank or **Mf B** for the full node and still bank. Press the active bank button again to return to shortcuts.

In the default **Master Offset** assignment, the Mf ring and its reset work in Primary A, Primary B and Log. On Primary B, Nudge briefly opens the native Primary bank while the ring is moving and then restores Primary B. The Kb and Bt labels stay in place during that switch. The Mf’s right display shows the current Offset values when Resolve exposes them.

Enable **Mf RGB Offset** from the tray or in Settings to use the Mf ball for red, green and blue Offset. The ball can adjust RGB Offset with either ring assignment. Hold **Kb A** for finer changes. With the ring assigned to **Master Offset**, its reset restores Master Offset. Use the individual Kb push resets for RGB Offset. [Offset tuning](SETTINGS.md#mf-offset)

### Bt tools

**Bt A** returns to Primary A. **Bt B** switches between the shortcut grid and the current tool’s native buttons. Selecting Primary A or B from the Kb keeps the current Bt view.

| Left | Middle | Right |
| --- | --- | --- |
| Curves | Qualifier | Windows |
| Sizing | Key | Last Tool |
| Nodes | Gallery | Log |
| Blur | Version | HSL Fine |

From Primary A or B, **Last Tool** reopens the last confirmed tool in the current project session. For example, open Windows, tap Kb A to adjust contrast, then press Last Tool to return to Windows.

#### Soft Clip

With Element Bt and Kb connected, open **Settings → Assignments** and select **Color**, **Element Bt**, then **Tools** or **Keys**. Assign **High Clip** or **Low Clip** to a button and save. High Clip opens the clip and softness controls for highlights. Low Clip opens the same controls for shadows. Turn the knobs shown on Kb to adjust the values on the selected node. Hold Kb A for finer movement, or push a knob to reset its value.

| Kb row | Left | Middle | Right |
| --- | --- | --- | --- |
| 1 | Red clip | Green clip | Blue clip |
| 2 | Master clip | | |
| 3 | | | Master softness |
| 4 | Red softness | Green softness | Blue softness |

You can assign both shortcuts or use **Bt B** to open the native **Keys** view and switch sides when Resolve shows **Low Clip >** or **High Clip >**. **Last Tool** returns to the last confirmed side from Primary A or B. These shortcuts depend on Resolve exposing the native Element Soft Clip banks.

Gallery **Wipe Position** collects small turns into visible steps. Reversing direction clears queued steps. Resolve determines the minimum movement you can see. Power Window Pan, Tilt and Rotate and HSL Qualifier Centre, Width and Symmetry use half-speed defaults. Hold **Kb A** to slow the adjustment further.

<a id="hdr-black-offset"></a>

### HDR Wheels and Black Offset

In **Assignments → Color → Element Bt → Tools** or **Keys**, assign **HDR Wheels** to a button and save. On the Color page, press that button to open the palette for the selected node. Pressing it again leaves the palette open. The assignment is optional. Bt shows **HDR unavailable** if Nudge cannot confirm the palette.

To adjust **B/Ofs**, choose **Assignments → Color → Element Kb → HDR shortcut** and assign **HDR Black Offset** to any Kb knob. It takes over that slot in every Color bank. Open HDR Wheels with your Bt assignment or Resolve’s toolbar. Turn the knob to adjust, hold **Kb A** for finer movement, or press the knob to reset to zero. Nudge displays the value it reads back from Resolve.

The shortcut needs a visible Black Offset field. On Windows the knob works like a mouse dial: Nudge presses on the field when you start turning, streams each step as pointer movement, lets go about 0.3 s after the knob rests and puts the cursor back. Touch the mouse and it lets go at once (**Mouse moved**). With **Open palettes for knobs** on (Home → Quick, default), turning Black Offset while Primaries is showing opens HDR Wheels for you. Otherwise Kb shows **Open HDR**.

With **Follow palettes** set to **HDR** or **All**, opening HDR Wheels (from Bt, the toolbar or the mouse) gives Kb an **HDR Wheels** page with the palette's sliders: Black Offset keeps the knob it has in the HDR shortcut bank, or knob 1, and the rest follow in palette order. Tap **Kb A** or **B** to go back; closing HDR hands Kb back too. **Read only** means Nudge could not safely adjust the field. Select **Default · Normal knob action** in the HDR shortcut bank to return the knob to its usual assignments.

On Windows, an RGB LGG bank with its own Black Offset assignment stays in place when HDR opens. Tap **Kb A** or **B** to leave that bank.

Both HDR assignments are experimental on Linux. They require Nudge’s Remote Panel mode, Resolve running in X11 or XWayland, and desktop accessibility that exposes the corresponding toolbar button or field. [Linux requirements and verification](../linux/INSTALL.md#experimental-mf-transport-and-hdr-black-offset)

### Circle Window and Tracker

On Windows, tap **Windows** on Bt to open Power Windows. Once Resolve confirms the Windows bank, press the same button again to add a Circle Window. A quick double tap (under 0.4 s) doesn't add one. For one-button access, assign **Circle Window** to a Bt button in **Color → Element Bt → Tools** or **Keys**.

Assign **Tracker** in either Bt bank to open Resolve’s Tracker and show **Track Back**, **Track Stop** and **Track Fwd** along the top row. Use these with the intended trackable window selected. **Bt B** returns to the previous Bt bank. You can also assign the three commands individually for use while the Tracker palette is open. The native Power Windows keys may also show tracking shortcuts when you press **Bt B** from the Windows tool.

In **Nodes → Bt B**, **Prev Node** and **Next Node** use Resolve’s confirmed Mf commands when Mf is connected. If Resolve leaves those Bt slots empty, look on the bottom row. Both commands can also be assigned in Bt Tools or Keys. On Mf, **Base Mem** clears the selected node’s grade. **Base Mem** and **En/Dis All** require Resolve to show the matching command in its native bank.

### RGB Lift, Gamma and Gain

On Windows, assign **RGB LGG** to a Bt button. Press it on the Color page to open Primaries and switch Kb to individual channels. The first three rows hold Lift, Gamma and Gain, each ordered red, green, blue. Turn a knob and watch the number on Kb: one held drag per turn, like Black Offset. If HDR has the palette slot, the first turn opens Primaries again. Press the knob to reset a channel when Resolve exposes its reset. Hold **Kb A** for finer movement, or tap **Kb A** or **B** to return to the regular Primary banks. Reassign channels in **Color → Element Kb → RGB LGG**. To tune the knobs independently, use [Grading → RGB LGG](SETTINGS.md#rgb-lift-gamma-and-gain).

In **Assignments → Color → Kb → RGB LGG** you can fill the three spare positions with controls from either Primary bank or **HDR Black Offset**. Try Saturation, Black Offset and Pivot along the bottom. Push a knob to reset its assigned control. Leave **Home → Open palettes for knobs** on so Resolve can open HDR Wheels for Black Offset and return to Primaries for RGB adjustments.

### OFX Knobs

In Nudge 1.3.10 for Windows, **Settings → Resolve OFX** lets you [pin controls from any page](OFX-EFFECTS.md#pin-favourite-controls) to the first eleven Kb positions. Use the arrows above the Kb drawing to browse the pages. [Tune slider speed or dropdown steps](OFX-EFFECTS.md#tune-a-control) separately for each control, including Blend.

You can also [assign a checkbox to Bt Tools](OFX-EFFECTS.md#put-a-switch-on-bt). A plus means on and a minus means off. The switch stays put across that effect’s Kb pages. Tap Kb A or B to get your usual Tools back.

On Windows, assign **OFX Knobs** to a Bt button and select a node with a Resolve OFX effect. Press the button: the Kb takes the effect’s sliders, checkboxes and dropdowns. Press it again for the next page; it reads **Next Page** while there are more. Push a knob to toggle a checkbox, turn it to step through a dropdown. Blend stays on knob 12 unless you turn off **Resolve OFX → Blend on knob 12**. Known effects start with a hand-picked first page; turn off **Curated first page** to list every control in Resolve’s order. A saved Gaussian Blur Strength knob stays where the profile put it. Turn on **Resolve OFX → Auto-load** to have the Kb switch to an effect's pages when you select its node with Resolve's Effects panel open. [OFX effects](OFX-EFFECTS.md)

Nudge 1.3.10 for Windows rechecks the visible effect after a refused turn. Let the labels return and start a fresh turn. **Turn knob to retry** requests a new read. You can also press your OFX Knobs button to load the effect manually.

### OLED feedback

Nudge reads the displayed values from Resolve’s Primaries Color Wheels and Color Bars. A moved Kb knob shows its value in its normal label box. Tk rings show luminance and Tk trackballs show RGB values. The Kb Master Offset uses the top row, and the Mf Offset uses the bottom row of its right display. Values stay up for four seconds by default. Change the hold time in **Settings → Displays**.

In Windows 1.3, the panels beside the moving control show its value too, using the Element firmware’s own meters and labels: each RGB channel, master, warm/cool and green/magenta for the wheels, contrast and pivot, saturation and hue rotation. Lift, Gamma, Gain and Contrast also draw a text tone curve. Numbers go on the panel next to the control and graphics one panel further out, on either side when the panel sits mid-desk, or on panels you fix under **Placement** (1.3.1). Edit reframes and OFX Knobs dials get the same treatment. Bt, Mf and Tk draw meters; the Kb shows numbers and curves as text. Drag the panels on **Settings → Home** into your desk order, and shape or turn off the readouts under **Displays → Nearby readouts**. [Nearby readouts](SETTINGS.md#nearby-readouts)

Primaries numeric overlays use the Windows feedback helper. On both platforms, the display writer prioritizes new bank titles and confirmed values and can replace a pending row with newer content. [Display verification](COMPATIBILITY.md)

With **Startup pass** on, the NUDGE logo appears once when you launch Nudge. The last display shows the version if you have multiple screens. You can show your own name instead under **Displays → Signature**. On Windows 1.3.10, **Classic Nudge** goes straight to the pattern, and the falling version title is gone from both styles.

![The NUDGE startup logo decoding on one Element screen, drawn by the OLED emulator](startup-logo.gif)

**Tide (text)** is the default startup and idle animation for new settings in Windows 1.3.0, and **Split Pulse** on Linux 1.2.13. Saved settings keep their pattern. You can pick another of the 16 Windows patterns in **Settings → Displays**, including **Meter Wave**, which runs one wave through the firmware meters, and the original **Travelling Square**. By default the idle pass starts after two minutes and the displays go dark after 15 minutes. Hold **Bt A and B together for two seconds** with Resolve in front to toggle the screensaver. Nudge remembers that choice. [Display settings](SETTINGS.md#displays)

## Resolve Edit

Nudge changes layouts when the Edit page comes forward. Enable Local scripting in Resolve Studio as described in [Setup](SETUP.md#davinci-resolve).

**Custom buttons on Windows.** All 12 Bt and 12 Mf marker buttons can also take a [key combination and a label](SETTINGS.md#custom-keyboard-shortcuts). The map shows the default assignments.

**Edit displays.** Bt and Mf both show **Edit - Shortcuts** between status messages. Choosing **Disabled** leaves the corresponding Edit label blank. Neighbouring controls stay in place.

[Open the Edit control map](nudge-resolve-edit-controls.png) for the physical positions on all four panels.

### Add timeline and clip markers

The **top two rows** of the Bt and Mf softkeys add timeline markers at the playhead. The **bottom two rows** add clip markers using the same colours. For a clip marker, put the playhead over the clip and select that clip. Confirm the result on Bt or Mf. If there is already a marker on that frame for the same target, the existing marker stays in place. Retime or source timing that the app cannot verify can make clip marking unavailable.

| Panel and rows | Left | Middle | Right |
| --- | --- | --- | --- |
| Bt rows 1 and 3 | Blue | Green | Red |
| Bt rows 2 and 4 | Yellow | Cyan | Pink |
| Mf rows 1 and 3 | Purple | Fuchsia | Rose |
| Mf rows 2 and 4 | Sky | Mint | Sand |

### Move through an Edit timeline

- **Mf ring** moves frame by frame on small turns and farther on long or fast turns. Hold **Mf A** for coarse scrubbing. The right Mf display shows the last confirmed jog timecode.
- **Tk left ring** jumps between cuts. Tap **Tk A** to cycle between all enabled video tracks and individual tracks.
- **Tk middle ring** jumps between timeline markers. Tap **Tk B** to cycle between all colours and colours present in that timeline.
- **Tk right ring** jumps to the first or last frame of the selected clip. Turn left for the start and right for the end.

[Jog and navigation settings](SETTINGS.md#edit)

**Settings → Assignments → Edit → Element Mf → Ring → Resolve jog/shuttle** passes the ring and its reset through to Resolve. Choose **Frame jog** to return to Nudge's curve and held-A coarse scrubbing.

### Reframe a clip with Kb

Select one video clip on an unlocked track, or select nothing and Nudge uses the clip under the playhead on the top enabled video track. Turn a knob to adjust it, hold **Kb A** for finer movement, or push a knob to reset it. Zoom moves both axes together to preserve the clip’s existing proportions while you turn. The display shows the clip name and the confirmed value where available.

| Left | Middle | Right |
| --- | --- | --- |
| Zoom | Position X | Position Y |
| Rotation | Opacity | · |
| Crop Left | Crop Top | Crop Right |
| · | Crop Bottom | · |

### Baselight-style Tk preset

In **Settings → Assignments**, set **Element Tk layout** to **Baselight-style** and apply the change. The preset replaces the listed Tk controls while it is active and keeps your saved assignments for when you switch back to **Nudge default**.

| Page | Left | Middle | Right |
| --- | --- | --- | --- |
| **Edit** | Ring navigates cuts or its assigned destination | Ring rotates. Ball adjusts Yaw and Pitch | Ring zooms. Ball adjusts Position X/Y |
| **Color · Primary A** | Ring adjusts Contrast. Ball adjusts Lift color | Ring adjusts Pivot. Ball adjusts Gamma color | Ring adjusts Master Offset. Ball adjusts RGB Offset |

On Edit, select one video clip on an unlocked track. Yaw and Pitch tilt the clip in perspective. The filled dots reset ball adjustments and the hollow dots reset ring adjustments on the middle and right wheels. Normal Kb reframing remains available.

On Color, select Primary A. The native Tangent route requires a connected Kb. The right ring uses Master Offset to raise or lower the image. The right ball shifts the overall RGB balance. Press **Tk A** on Primary A to switch between the preset and the regular Lift, Gamma and Gain wheels. This gets you back to the preset on the next press and keeps the Edit layout. Other Color banks use their usual Tk controls. The preset is for Element Tk.

## Stock Capture One

This layout uses the Windows stock Capture One connection.

Use the first four Bt bank buttons to choose a layout. Kb follows that bank. Press a knob to reset a value and hold **Kb A** for finer Kb adjustments.

| Bank | Kb knobs | Mf ball and ring |
| --- | --- | --- |
| **Exposure** | Exposure, contrast, brightness, white balance, saturation, HDR, clarity and structure | Ring adjusts Exposure |
| **3-Way** | Same knobs as Exposure | Ball adjusts Master Color Balance; ring adjusts Exposure |
| **Skin Tone** | Viewer Zoom and layer opacity | Ring adjusts Viewer Zoom |
| **Finishing** | Vignette, sharpening, noise reduction, grain and layer opacity | Ring adjusts Exposure |

Tk’s three trackballs and rings adjust Capture One’s Shadows, Midtones and Highlights in Color Balance. The Mf softkeys include Previous Photo, Next Photo, Zoom Fit, Compare and Redo. Bt also offers Curve Pick, Luma Pick, Luma Range, Crop and Keystone.

To sample skin, open **Skin Tone** from Bt, press **Pick Skin**, then click the area you want in Capture One’s Viewer. A label marked with an asterisk is unavailable in the current Capture One context. [Capture One control map](nudge-capture-one-controls.png) · [Capture One settings](SETTINGS.md#capture-one) · [Setup](SETUP.md#stock-capture-one)
