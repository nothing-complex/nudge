# Resolve OFX effects on the Element panels (experimental, Windows)

Evidence levels follow docs/COMPATIBILITY.md. Nothing here has been run with panels yet.

## How it works on the panels

1. Select a node that has an effect, then press **OFX Knobs** on Bt.
2. Kb shows `FX <effect>` and up to 11 parameters. Knob 12 (bottom right) is the effect's **Blend** on every page.
3. Press **OFX Knobs** again to turn to the next page (`FX Glow 2/3`). After the last page it wraps to page 1.
4. **Kb A** (tap) or **Kb B** returns to normal grading on the same node. A node with no effect drops back on its own.
5. Hold **Kb A** for fine turns, as on the grading pages.

**Load effects automatically** (Settings → Resolve OFX → Pages, off by default): Kb switches to the
effect's pages by itself when the selected node has an effect and Resolve's Effects panel is open.
Nudge looks once your mouse and keyboard go quiet (after clicking a node or dropping an effect) or a
panel press settles (Prev/Next Node), never on a timer. It only switches for an effect it hasn't seen
on that node yet, so leaving the pages with Kb A or B keeps them closed until you pick another node or
effect. It doesn't open the Effects panel; pressing OFX Knobs still does. While the pages are up, a
node without an effect drops back to normal grading, and mouse use no longer needs a re-arm.

Under **Settings → Resolve OFX → Pages**, **Curated first page** (on by default) starts known effects with their most used controls, and **Blend on knob 12** (on by default) keeps Blend on the last knob. Turn it off to give every page twelve controls.

| Row kind | Turn | Press |
|---|---|---|
| Slider | Drags the value (Resolve's own drag rate) | Resets the row (its reset button) |
| Checkbox | Shows "Press" | Toggles, then re-reads the effect |
| Dropdown | One option per 6 steps, then re-reads the effect | Shows the current option |

Colour pickers, push buttons and 2D points (on-screen position controls) are not driven.

Collapsed groups are opened by the helper when a row inside one is turned. A row scrolled out of the
inspector is scrolled into view when Resolve allows it, otherwise the knob shows "Scroll FX".

## Which effects have a curated first page

A curated map puts the most useful rows of an effect on page 1 in a fixed order. Every row a map
leaves out still follows on later pages, so nothing in an effect is out of reach. Any other effect,
including every third-party plug-in, gets all its rows in inspector order.

| Effect | Rows from | Pages |
|---|---|---|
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
