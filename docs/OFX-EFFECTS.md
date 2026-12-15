# Resolve OFX effects on the Element panels (experimental, Windows)

See [compatibility and verification](COMPATIBILITY.md) for what has been tested. The development changes still need a live panel check.

**Linux testers** · See [Linux 1.3.10 experimental OFX controls and requirements](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/PARITY.md#resolve-ofx).

## Customise with Resolve closed

Go to **Assignments → Color → Kb → OFX** or **Plug-ins → Resolve OFX**. Choose an effect at the top. Click the destination knob, choose a control and click **Apply**. [See the Blur example](SETTINGS.md#resolve-ofx). Windows 1.3.10 includes ten offline layouts, including Color Compressor.

**Color Compressor** uses the first row for Hue, Saturation and Luminance. Pick the target colour in Resolve. Turn a knob to adjust compression or push it to reset. Blend stays on knob 12 by default.

## Learn another effect

Nudge picks up other effects automatically with **Auto-load** on. With Bt and Kb connected, select the effect node on Color and open **Effects → Settings** in Resolve. Once the effect name appears on Kb, its layout is available in Settings. **Missing effect?** opens a visual guide.

For manual loading or paging, choose **Assign FX page button** in the editor, pick a Bt Tools position and click **Apply**. The menu shows which tool you’ll replace. Press **OFX Knobs** on Bt in Resolve. To put an individual checkbox on Bt, [select its switch instead](#put-a-switch-on-bt).

Nudge remembers the control names and types for up to 64 additional effects locally in `ofx-layouts.json` beside your settings. It saves when you open or close Settings or quit Nudge normally. This cache excludes project details, grade values, selections and live targets. It stays on this computer when you export a profile.

## How it works on the panels

1. Select an effect node with **Effects → Settings** open. If Auto-load is off, press **OFX Knobs** on Bt.
2. Kb shows the effect name and controls. Knob 12 (bottom right) is the effect's **Blend** on every page by default.
3. If a page number appears, press **Next Page** on Bt to switch pages. After the last page it wraps to page 1.
4. **Kb A** (tap) or **Kb B** returns to normal grading on the same node. A node with no effect drops back on its own.
5. Hold **Kb A** for fine turns, as on the grading pages.

**Settings → Resolve OFX → Auto-load** is on for a new installation.
Older profiles without this setting keep it off. With it on, leave **Effects → Settings** open
in Resolve. Kb follows the effect after your mouse or keyboard goes quiet or a panel command settles.
Press **Kb A** or **Kb B** to leave. Press **OFX Knobs** to open the inspector and load controls manually.

**Checking effect** means Nudge is verifying the visible controls again. It drops the interrupted turn to protect the new selection. Once the labels return, start a fresh turn. If **Turn knob to retry** appears, the next turn only requests a read. Resolve can reuse inspector controls across nodes, so confirm the node in Resolve before continuing.

Under **Settings → Resolve OFX**, **Curated first page** (on by default) starts known effects with their most used controls, and **Blend on knob 12** (on by default) keeps Blend on the last knob. Turn it off to give every page twelve controls.

| Row kind | Turn | Press |
|---|---|---|
| Slider | Drags the value (Resolve's own drag rate) | Resets the row (its reset button) |
| Checkbox | Shows "Press" | Toggles, then re-reads the effect |
| Dropdown | One option per 6 steps by default, then re-reads the effect | Shows the current option |

Colour pickers, push buttons and 2D points (on-screen position controls) are not driven.

Collapsed groups are opened by the helper when a row inside one is turned. A row scrolled out of the
inspector is scrolled into view when Resolve allows it, otherwise the knob shows "Scroll FX".

## Pin favourite controls

In **Nudge 1.3.10 for Windows**, you can put a frequently used control on page one of the Element Kb. For example, you can keep Glow’s **Source Recovery** on the top-left knob even though it normally appears on a later page. [See the Glow layout in Settings](SETTINGS.md#resolve-ofx).

1. Open **Nudge Settings → Resolve OFX** and choose the effect in the top left.
2. Check the effect name above the knobs. If the effect is missing, [learn it once](#learn-another-effect).
3. On page one, click one of the first eleven knobs. Search for the full control name, check its group, then click it. Alternatively, use the arrows above the Kb drawing to find the control on a later page, click it and choose **Pin to page 1**. A displaced control swaps places with your choice.
4. Click **Apply**, return to Resolve and press **OFX Knobs** to reload if needed. Check the labels before you turn. Knob 12 follows the Blend setting.

**Default** removes the selected pin. **Clear pins** restores automatic placement for just this effect. Neither removes your older Gaussian Blur Strength assignment. Moving a pin to another knob removes it from the previous one.

Pins apply wherever Resolve reports the same effect name, full group and control name, and control type. If two rows share a key or the control disappears in a different mode, its knob stays blank. Check the inspector view and reload. With **Blend on knob 12** enabled, Blend takes priority over an earlier custom pin for that same row.

The picker lists the last eight distinct effects from this Nudge session first. Selecting an effect, knob or page holds the layout while you edit. Click the effect name and choose **Latest** to catch up. Choosing a layout cannot change a grade or arm an effect. Entries marked **Saved** have assignments but no matching control list on this computer. Load that effect once in Resolve to fill in the layout.

## Tune a control

In Nudge 1.3.10 for Windows, select a knob on any page of the drawing. Browsing in Settings leaves the physical Kb on its current page.

- **Slider speed** multiplies your usual grading knob response. Try **0.5×** on Glow’s Source Recovery for smaller changes, or **2×** to cover a wide range quickly. Choices run from **0.1×** to **4×**. **1×** keeps the original response. Fine mode still works and pressing the knob still resets the value in Resolve.
- **Steps per choice** appears for dropdowns. Try **12** for more deliberate movement or **3** for faster selection. The default is **6**. Steps are measured after your grading sensitivity and fine mode. A pause of more than 0.3 seconds, a press or a reversal clears a partial step. After a successful dropdown or checkbox change, wait for the labels to refresh. Nudge discards pending turns made under the old layout.
- **Reset tuning** lists saved adjustments for the selected effect, including controls that Resolve currently hides. Select one to restore its usual response. **Clear pins** only changes placement.

Click **Apply**. The response follows the exact effect, group, control name and type wherever that control moves. Other effects and regular grading controls keep their own response.

## Put a switch on Bt

Nudge 1.3.10 for Windows lets you keep a checkbox within reach as you turn through an effect’s Kb pages. Your Kb press still works. No Bt buttons change until you assign one.

1. In **Nudge Settings → Resolve OFX**, choose **Glow**.
2. Select **2nd Glow** in the drawing. On the standard Glow layout that’s knob 10, bottom left.
3. Choose **Assign Bt button**. Each entry names its physical position and the tool it would replace. For example, Bt 12 temporarily takes the place of HSL Fine on the default layout. Click **Apply**.
4. Return to Resolve. If needed, press **OFX Knobs** again to reload. With Bt on **Tools**, look for **− 2nd Glow** (off) or **+ 2nd Glow** (on). Press once and wait for the refreshed labels. **Labels only** hides the state sign.

![Glow’s secondary glow checkbox assigned to Bt 12 in Windows 1.3.7.](settings-ofx-switches.png)

*Recorded Glow controls and simulated panel connections. This example leaves Source Recovery pinned to Kb 1.*

The switch stays in place on every Kb page of Glow. Bt **Keys**, **Tracker** and Edit keep their normal controls. Tap **Kb A** or **Kb B** to leave OFX. Another effect can use the same Bt position for a different switch. **Warp** and **OFX Knobs** always take priority.

**Missing**, **Disabled**, **Keyframed** or **FX off** means the switch is unavailable. Nudge keeps the button reserved to prevent an accidental tool press. For **Re-arm FX**, check the inspector and press **OFX Knobs** to reload. Verify the selected node before pressing again.

To move a switch, pick a different Bt button in the same menu. To remove it, choose **Remove from Bt**, or use **Bt switches** at the top even if the effect is offline. Click **Apply**. **Clear pins** and **Reset tuning** leave Bt switches alone. Saved switches travel with your profile. Earlier versions may discard them when saving.

## Which effects have a curated first page

A curated map puts the most useful rows of an effect on page 1 in a fixed order. Every row a map
leaves out still follows on later pages, so nothing in an effect is out of reach. Any other effect,
including every third-party plug-in, gets all its rows in inspector order.

| Effect | Rows from | Pages |
|---|---|---|
| Color Compressor | Field recording and simulated control names. The live inspector takes precedence. | 1 |
| Gaussian Blur (keeps a profile's saved Strength knob), Vignette, Film Grain, Sharpen, Glow, Halation, Lens Blur, Mosaic Blur, Color Space Transform | Live inspector dump, Resolve Studio 21.0.4.5 (fixture_ofx_rows.py) | 1 to 3 |
| Canopy Chroma, Canopy Cohesion, CanopyForm, Canopy Turn, CanopyPivot, Petal, PetalSpin, Petalhue | Plug-in source (Dec 2026), not read live | varies with Simple or Advanced view |
| Spektrafilm (0.3.12, upstream) and all other Resolve FX | Generic: inspector order | varies |

Labels that Simple view hides are skipped and the rest close up. Switching Inspector View to
Advanced from its knob re-reads the effect and adds the extra knobs.

## Resolve FX in the Color page library (21.0.4.5, 118 effects)

Blur: Box Blur, CineFocus, Directional Blur, Gaussian Blur, Lens Blur, Mosaic Blur, Radial Blur, Zoom Blur.
Color: ACES Transform, Chromatic Adaptation, Color Compressor, Color Space Transform, Color Stabilizer, Contrast Pop, DCTL, Dehaze, Despill, False Color, Gamut Limiter, Gamut Mapping, Invert Color, NVIDIA RTX Video HDR.
Film Emulation: Camera Shake, ColorTone Diffuser, Film Damage, Film Grain, Film Look Creator, Flicker Addition, Halation, Split Tone, Vignette.
Generate: Color Generator, Color Palette, Grid. Key: 3D Keyer, Alpha Matte Shrink and Grow, HSL Keyer, Luma Keyer.
Light: Aperture Diffraction, Cinematic Haze, Glow, Lens Flare, Lens Reflections, Light Rays.
OpenColorIO: OCIO CDL Transform, OCIO Color Space, OCIO Display, OCIO File Transform.
Refine: Beauty, Blemish Removal, Custom Mixer, Depth Map, Face Age Transformer, Face Refinement, Face Reshaper, Relight.
Revival: Automatic Dirt Removal, Chromatic Aberration Removal, Dead Pixel Fixer, Deband, Deflicker, Dust Buster, Frame Replacer, Noise Reduction, Object Removal, Patch Replacer.
Sharpen: Sharpen, Sharpen Edges, Soften and Sharpen, UltraSharpen.
Stylize: Abstraction, Blanking Fill, Defocus Background, Drop Shadow, Edge Detect, Emboss, Mirrors, Pencil Sketch, Prism Blur, Scanlines, Sky Replacement, Stylize, Tilt-Shift Blur, Watercolor.
Temporal: Motion Blur, Motion Trails, Smear, Stop Motion. Texture: Analog Damage, Detail Recovery, Fast Noise, JPEG Damage, Texture Pop.
Transform: Match Move, Picture In Picture, Surface Tracker, Transform, Video Collage. Warp: Lens Distortion, Warper.

## Still to check live (needs Luka at the desk)

- Build the helper (.NET 10) and run the full loop with panels: arm, turn, reset, pages, Kb A exit.
- Load effects automatically: whether the inspector identity changes when two nodes carry the same
  effect (if it doesn't, moving between them keeps the pages but doesn't re-enter after leaving), and
  how often the look runs during normal grading (one helper read per pause in mouse use).
- Checkbox clicks and dropdown stepping (the popup must be an owned window of Resolve; virtualised
  colour-space lists step only to on-screen neighbours).
- Opening a collapsed group: the helper clicks the header's single button and never a header check box.
- Drag feel on wide-range sliders (Mosaic Pixel Frequency 100, CST nits 100, Lens Blur Rotation).
- Sweep: probe every effect in the library once and add the rows to fixture_ofx_rows.py, so more
  curated maps can be checked by the tests. tools/render_ofx_preview.py renders the Kb pages.
