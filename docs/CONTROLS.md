# Controls

[Open the control map](panel-beater-controls.png) for the button and knob positions on all four panels.

The custom OLED layout lines up boxed labels with the three columns of physical controls. An asterisk marks a selected native item. Use the tables from left to right as you face each panel.

## Tk wheels

The three trackballs, rings and resets keep Resolve’s native Lift, Gamma and Gain mappings. Tk A and B keep the alternate control and grade bypass actions supplied by Resolve.

## Kb knobs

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

## Mf transport and Offset

The dedicated transport buttons use Resolve’s native assignments. The default left display has these shortcuts.

| Left | Middle | Right |
| --- | --- | --- |
| Previous Frame | Next Frame | Grab Still |
| Previous Node | Next Node | Play Still |
| Undo | Redo | Node On/Off |
| Add Serial | Add Parallel | Loop |

Press **Mf A** for the full timeline bank or **Mf B** for the full node and still bank. Press the active bank button again to return to shortcuts.

The Mf ring and its reset control **Master Offset** in Primary A, Primary B and Log. On Primary B, Panel Beater briefly opens the native Primary bank while the ring is moving and then restores Primary B. The Kb and Bt labels stay in place during that switch. The Mf’s right display shows the current Offset values when Resolve exposes them.

If you launch with `--mf-color-offset`, the Mf ball adjusts red, green and blue Offset, and the ring still controls Master Offset. Hold **Kb A** for finer changes. The ball’s reset button has no assignment in this mode.

## Bt tools

**Bt A** returns to Primary A. **Bt B** switches between the shortcut grid and the current tool’s native buttons. Selecting Primary A or B from the Kb keeps the current Bt view.

| Left | Middle | Right |
| --- | --- | --- |
| Curves | Qualifier | Windows |
| Sizing | Key | Last Tool |
| Nodes | Gallery | Log |
| Blur | Version | HSL Fine |

From Primary A or B, **Last Tool** reopens the last confirmed tool in the current project session. For example, open Windows, tap Kb A to adjust contrast, then press Last Tool to return to Windows.

Gallery **Wipe Position** collects small turns into visible steps. Reversing direction clears queued steps. Resolve determines the minimum movement you can see. Power Window Pan, Tilt and Rotate and HSL Qualifier Centre, Width and Symmetry use half-speed defaults. Hold **Kb A** to slow the adjustment further.

## OLED feedback

Panel Beater reads the displayed values from Resolve’s Primaries Color Wheels and Color Bars. A moved Kb knob shows its value in its normal label box. Tk rings show luminance and Tk trackballs show RGB values. The Kb Master Offset uses the top row, and the Mf Offset uses the bottom row of its right display. Values stay up for about four seconds after the last movement. Other controls keep their labels.

The startup and idle animations move a bright square across the panels. In the idle animation the square travels in both directions after two minutes without input. It goes dark briefly over the gaps between Mf and Tk and between Tk and Kb. Hold **Bt A and B together for two seconds** with Resolve in front to switch both animations on or off. Panel Beater saves that choice for the next launch.
