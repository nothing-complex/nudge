# Nudge controls

- [DaVinci Resolve Color](#resolve-color)
- [DaVinci Resolve Edit](#resolve-edit)
- [Stock Capture One](#stock-capture-one)

## Resolve Color

[Open the control map](panel-beater-controls.png) for the button and knob positions on all four panels.

The custom OLED layout lines up boxed labels with the three columns of physical controls. An asterisk marks a selected native item. Use the tables from left to right as you face each panel.

### Tk wheels

The three trackballs, rings and resets keep Resolve’s native Lift, Gamma and Gain mappings. Tk A and B keep the alternate control and grade bypass actions supplied by Resolve.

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

Use **Log** on Bt Tools for the Log controls. Other Bt tools put their native knobs on the Kb.

### Mf transport and Offset

The dedicated transport buttons use Resolve’s native assignments. The default left display has these shortcuts.

| Left | Middle | Right |
| --- | --- | --- |
| Previous Frame | Next Frame | Grab Still |
| Previous Node | Next Node | Play Still |
| Undo | Redo | Node On/Off |
| Add Serial | Add Parallel | Loop |

Press **Mf A** for the full timeline bank or **Mf B** for the full node and still bank. Press the active bank button again to return to shortcuts.

The Mf ring and its reset control **Master Offset** in Primary A, Primary B and Log. On Primary B, Nudge briefly opens the native Primary bank while the ring is moving and then restores Primary B. The Kb and Bt labels stay in place during that switch. The Mf’s right display shows the current Offset values when Resolve exposes them.

Enable **Mf RGB Offset** from the tray or in Settings to use the Mf ball for red, green and blue Offset. The ring still controls Master Offset. Hold **Kb A** for finer changes.

### Bt tools

**Bt A** returns to Primary A. **Bt B** switches between the shortcut grid and the current tool’s native buttons. Selecting Primary A or B from the Kb keeps the current Bt view.

| Left | Middle | Right |
| --- | --- | --- |
| Curves | Qualifier | Windows |
| Sizing | Key | Last Tool |
| Nodes | Gallery | Log |
| Blur | Version | HSL Fine |

From Primary A or B, **Last Tool** reopens the last confirmed tool in the current project session. For example, open Windows, tap Kb A to adjust contrast, then press Last Tool to return to Windows.

Gallery **Wipe Position** collects small turns into visible steps. Reversing direction clears queued steps. Resolve determines the minimum movement you can see. Power Window Pan, Tilt and Rotate and HSL Qualifier Centre, Width and Symmetry use half-speed defaults. Hold **Kb A** to slow the adjustment further.

### OLED feedback

Nudge reads the displayed values from Resolve’s Primaries Color Wheels and Color Bars. A moved Kb knob shows its value in its normal label box. Tk rings show luminance and Tk trackballs show RGB values. The Kb Master Offset uses the top row, and the Mf Offset uses the bottom row of its right display. Values stay up for four seconds by default. Change the hold time in **Settings → Displays**.

The startup and idle animations move a bright square across the panels. With the default settings, the idle animation travels in both directions after two minutes and the displays go dark after 15 minutes. The square pauses over the gaps between Mf and Tk and between Tk and Kb. Hold **Bt A and B together for two seconds** with Resolve in front to switch both animations on or off. Nudge remembers that choice.

## Resolve Edit

Nudge changes layouts when the Edit page comes forward. Enable Local scripting in Resolve Studio as described in [Setup](SETUP.md#davinci-resolve).

| Panel | Controls |
| --- | --- |
| Bt and Mf buttons | Top two rows add timeline markers. Bottom two rows add clip markers. The two panels supply twelve colours per target. To mark a clip, select a clip that spans the playhead. |
| Mf ring | Scrub one frame with a small turn. Longer or faster turns move farther. Hold Mf A for coarse movement. |
| Tk rings | Jump between cuts, timeline markers or the selected clip’s boundaries. Use Tk A to filter cuts by track and Tk B to filter markers by colour. |
| Kb knobs | Reframe a selected video clip using zoom, position, rotation, opacity and crop. Hold Kb A for fine adjustment and push a knob to reset. |

## Stock Capture One

Open [the Capture One control map](nudge-capture-one-controls.png). Select **Exposure**, **3-Way**, **Skin Tone** or **Finishing** on Bt. Kb follows that bank. Tk handles three-way Color Balance, while Mf follows the bank with Exposure, Viewer Zoom or Master Color Balance. In Skin Tone, **Pick Skin** starts Capture One’s picker. Click the Viewer to sample. [Setup](SETUP.md#stock-capture-one)
