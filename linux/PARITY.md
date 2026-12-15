# Linux 1.3.10 local preview

This is a local build from the Windows 1.3.10 source. The existing public Linux release is 1.2.13. Use [the installation guide](INSTALL.md) with the RPM that you actually have.

## Start here

1. Keep **Local scripting** enabled in Studio. Use **Advanced Remote Panel** with the loopback address in [the Color setup](RIPPLE-PREVIEW.md#color-via-remote-panel). Start Nudge before Studio.
2. Click the Nudge tray icon or launch **Nudge Settings**. Right-click for [quick controls and Exit](INSTALL.md#tray-and-settings). It opens the live session for your user account. Save changes and bring your Resolve project forward. You can also configure a profile with Nudge closed.
3. In **Assignments**, choose the page, module and bank. Select a physical button, record a shortcut and enter a label of up to ten characters. A held key releases when you lift your finger. Profile changes apply to the live session. Disabled slots are empty.
4. In **Displays**, arrange your panels and choose the readouts and idle pattern. Try the dark labels option in a dark room. Use the calibration view in the running session to check raw movement before adjusting sensitivity.

| Area | How to use it |
| --- | --- |
| Edit | Use the same jog, navigation, reframing, marker and custom button settings as Windows. Hold Mf Stop and tap Forward or Reverse to step with K+L or K+J. Use the standard Resolve shortcuts. The saved Resolve jog/shuttle assignment uses timeline jog via Local scripting on Linux. |
| Pointer | Try the Mf cursor, ring scroll override and reset buttons on X11. The XTEST extension is required. Native Wayland windows are outside the X11 pointer backend. |
| Color | Use Tk or Ripple on the selected node. The optional Baselight-style layout, Mf Offset, fine control and individual RGB LGG adjustments use Remote Panel. The RGB bank accepts saved Primary or Black Offset assignments in its remaining positions. |
| Bt | Open Nodes, Gallery, Version or Tracker for shortcuts. Use B to return. A returns to Primary A. Select Windows twice for a circle. Select Log manually in Resolve if the wheels do not change. |
| Kb | Keep the matching palette visible for the additional on-screen controls. Home → Follow palettes can follow HDR alone or switch with recognized palettes. This includes Saturation, Hue, Luma Mix, HDR, master and RGB Soft Clip, Curves, Qualifier, Blur, Window, Key and the extra sizing fields. Some controls are only visible for a compatible selection. |
| OFX | Show **Effects → Settings** and the selected node in the node graph. Auto-load or assign **OFX Knobs** on Bt. In **Settings → Resolve OFX**, pin Strength for Gaussian Blur or Hue, Saturation and Luminance for Color Compressor. These four sliders support value feedback and press to reset. Other effect layouts can be edited for Windows. |

### Soft Clip

Assign **High Clip** or **Low Clip** under **Assignments → Color → Element Bt → Tools**. Open that bank and keep the Custom Curves panel visible. Nudge checks the Soft Clip channel buttons before moving the slider. It leaves the chosen channel selected. Use either master knob to link the channels again.

| Kb row | Left | Centre | Right |
| --- | --- | --- | --- |
| 1 | Red clip | Green clip | Blue clip |
| 2 | Master clip | | |
| 3 | | | Master softness |
| 4 | Red softness | Green softness | Blue softness |

Press a knob to return its handle to neutral. If the panel cannot identify the active channel, the adjustment stops.

## Where the builds differ

- Remote Panel reads values from Resolve. The supplemental on-screen route matches the visible controls in English Studio 21.2.1 at 100% scaling. The inspected lab desktop was 3840 × 2160. It will refuse other appearances it cannot identify. Leave the Color inspector docked, the node graph at normal scale and a single node selected for OFX. A keyframed or unrecognized row can make the whole effect unavailable. A failed match does not fall back to another knob.
- The on-screen palette route generally reports a changed field, not a numerical measurement. Unverified reset targets remain unavailable. The complete Windows tool palettes, general OFX discovery, effect switches and lists still require work.
- Resolve must own the verified foreground window and the localhost connection. If Linux hides the process information, Nudge pauses control. Keep the application unprivileged. The WSL laboratory owner check was separate from the product.
- Capture One and the Hub/Warp handoff are Windows integrations.

## Desktop menu

The desktop launcher runs without a terminal. The Nudge icon supports the StatusNotifierItem protocol and classic X11 docking. If neither host is available, a small window exposes the same menu. Automated tests use a private bus and a test X11 tray manager. An installed Plasma or Rocky desktop shell still needs a visual check.

## Evidence from 15 December 2026

Rocky Linux 8.10 under WSLg, Studio 21.2.1 build 7, one disposable timeline and two existing serial nodes. These checks used replayed reports or direct adapter calls. Studio stayed open. A separate read-only lab helper checked the executable, UID and socket while WSL restricted access to the Studio process. The shipping checks were left intact.

- Native RGB Lift, Gamma and Gain changed and reset on all nine channels. The selection highlight moved with Previous and Next Node.
- On both Edit and Color, K+L moved the timeline from frame 00 to 01 and K+J returned it to 00.
- Saturation, Hue, Luma Mix and Black Offset changed and reset. The linked High Clip handle moved. All twelve separate RGB High and Low Clip threshold and softness handles moved by eight screen pixels and returned to neutral. A neighbouring channel was checked on each turn and stayed at neutral. Opening an individual palette does not confirm every control in it.
- Each Color Compressor control moved from 0.000 to 0.013 to 0.014 and reset to 0.000. Gaussian Blur Strength moved from 0.400 to 0.413 to 0.414 and reset to 0.400. An additional replay through the Linux bridge changed Strength to 0.412 and the simulated Kb display matched both 0.412 and the 0.400 reset. An outdated Compressor command was rejected on the Blur node. Replayed Mf navigation switched the simulated Kb between both effects. The displayed Hue value changed to 0.007 and reset to 0.000.
- The WSL GPU reported memory errors. These checks establish field and timeline behavior only. They do not establish Viewer rendering, playback performance or a physical end-to-end pass. A native Rocky X11 and Fedora/Nobara KDE session with the actual Element and Ripple hardware remain acceptance checks.
