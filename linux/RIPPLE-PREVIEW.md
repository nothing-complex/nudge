# Ripple preview for Linux

> **[Linux 1.3.10 experimental](https://github.com/nothing-complex/nudge/releases/tag/v1.3.10-linux.1)** · [Download the x86-64 RPM](https://github.com/nothing-complex/nudge/releases/download/v1.3.10-linux.1/nudge-element-1.3.10-1.x86_64.rpm) · [Setup](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/INSTALL.md) · [Controls and test results](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/PARITY.md)
>
> The instructions below are for the previous Linux 1.2.13 build. For the new tray and live Settings, follow the [experimental guide](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/INSTALL.md#tray-and-settings).

If `nudge-element monitor ripple` shows motion but Resolve stays at **Waiting for Resolve**, the USB side is working. Nudge 1.2.6 waits for Resolve’s Tangent registration. In the inspected Linux Resolve 21.0.4 and 21.2.1 builds, the panel preference can appear even though Resolve does not open that connection. A Fedora 44 KDE report from Resolve Studio 21.0 build 47 showed the same missing registration.

Nudge 1.2.13 uses Local scripting for Edit and Remote Panel for Color. For Fedora, Nobara, AlmaLinux or Rocky Linux on x86-64, save the RPM to Downloads and install it.

```bash
sudo dnf install ~/Downloads/nudge-element-1.2.13-1.x86_64.rpm
```

Use a test project for the first check. Close any existing Nudge window and use your regular terminal for the commands below.

## Edit via Local scripting

1. In Resolve Studio, enable **Preferences → System → General → External Scripting Using → Local**.
2. Open **Nudge for Resolve** or run `nudge-element run`. To start Edit without opening a Color listener, use `nudge-element run --script-edit`.
3. Open an **Edit** timeline and bring it forward. The left ball jogs, the rings navigate, and the dot buttons make markers. The [Ripple Edit map](../docs/nudge-ripple-controls.png) shows the assignments.

This route requires a single verified Resolve process with an open Edit timeline. You can check the Local scripting connection without opening the panels with `nudge-element doctor --resolve-script`.

A Ripple tester confirmed real Edit timeline navigation with the left dial and trackball on Fedora 44 KDE Wayland. The same 1.2.9 report showed Resolve connecting for Color and repeatedly advertising a state frame of 73,050 bytes. Nudge rejected that frame at its 65,536-byte limit. Version 1.2.10 passes fragmented replay at the reported size while retaining a bounded limit.

## Color via Remote Panel

1. Leave Local scripting enabled. In **Preferences → System → Control Panels**, choose the **DaVinci Resolve Advanced Panel**. In **System → Advanced**, add:

   ~~~text
   Local.Panel.Remote.Address = 127.0.0.1:20323
   ~~~

2. Save and quit Resolve. Open **Nudge for Resolve** or run `nudge-element run` in your regular terminal, then reopen Resolve. The source equivalent is `python3.12 nudge_linux.py run`. Add `--ripple` to choose Ripple explicitly when a Tk is also connected.
3. Open a test clip on **Color**, show **Primaries**, and try a small turn on the left ring. The three wheels and reset pairs control Resolve’s Lift, Gamma and Gain on the selected node. Hold **B** for finer movement. Switch to a second serial node and check that its wheel responds independently.
4. To go back to Edit-only testing, remove the advanced address, set **Control Panels** back to **None**, and restart Resolve and Nudge.

Remote Panel listens only on localhost. Nudge verifies the Resolve executable, socket owner, foreground project and current page before forwarding input. If it says the owner could not be verified, leave Color paused. Edit remains available even when Remote Panel has disconnected. When no Color state has arrived, show **Primaries** in the foreground project. To use a non-default port, set the same loopback port in Resolve and pass it with `--remote-port`. Hosts with working stock Tangent registration can opt in using `nudge-element run --native-tangent`.

| Panel | Controls in Remote Panel Color |
| --- | --- |
| Tk or Ripple | Lift, Gamma and Gain on the balls and rings, with their reset pairs. Hold **Tk A** or **Ripple B** for finer movement in the standard layout. The optional Element Tk preset gives the rings Contrast, Pivot and Master Offset and puts RGB Offset on the right ball. Tap **Tk A** on Primary A to switch back. The wheels follow Resolve into Log. |
| Kb | **Primary A** has Contrast, Pivot, Y levels and Offset. **Primary B** has Highlights, Shadows, Color Boost, Temperature, Tint and Midtone Detail. Press a supported knob to reset it. |
| Bt | **Sizing** opens Pan, Tilt, Zoom, Rotate and Pitch. **Log** opens Shadow, Midtone, Highlight, Low Range, High Range and Offset once Resolve confirms Log Wheels. **Last Tool** recalls Sizing or Log. **B** opens the saved Keys assignments for supported tools. **HDR Wheels** can be assigned in Tools or Keys and uses desktop accessibility. |
| Mf | Master Offset ring and reset, plus optional RGB Offset on the ball. The Shortcuts, Timeline and Nodes & Stills banks expose assigned Previous/Next Frame and Grab Still through Local scripting. |

Element displays show values returned by Resolve. Saved assignments apply wherever the route supports the action. If Bt does not switch Resolve into Log, select **Log Wheels** in Resolve. Grab Still still needs a live check.

### Recent releases on Linux

| Change | Linux coverage |
| --- | --- |
| 1.2.10 Remote Panel connection | Accepts the 73,050-byte Color state reported by the Fedora tester. Physical Ripple Edit navigation and Color grading were confirmed on that release. |
| 1.2.11 Ripple direction | The Remote Panel route flips Ripple's three horizontal ball axes and preserves vertical motion. Automated replay passed. The corrected direction still needs a physical retest. |
| 1.2.12 Edit Rotation and Baselight-style Tk | The shared Edit Rotation direction correction is in the RPM. Linux Remote Panel also carries the Tk preset's right-ball hue direction correction. Automated routing passed. |
| 1.2.12–1.2.13 Mf playback | Linux keeps its experimental J/K/L delivery through X11 or XWayland. Automated tests cover clearing queued seeks and forwarding the shortcut. Windows uses a separate transport path. Live Linux Stop and direction changes still need verification. |
| 1.2.13 RGB LGG | The separate nine-channel Kb bank, faster adjustment helper and tuning page are Windows features. Linux Remote Panel supports the standard Lift/Gamma/Gain wheels, the Y knobs and RGB Offset. |
| Other Color shortcuts | The default Linux route has no verified mappings for the Windows Bt Tracker commands, two-press Circle Window, Previous/Next Node, Base Mem, Enable/Disable All, or Gaussian Blur Strength. Saturation, Hue, Luma Mix and Soft Clip are also outside this route. Warp handoff is Windows-only. |

The binary 1.2.13 RPM passed integrity and launcher checks on Rocky 8.10. The full Rocky test suite passed with 238 checks run and three platform checks skipped. These results cover the packaged connection defaults and automated behavior. Native Linux and physical checks are tracked separately.

The Fedora tester confirmed that their physical Ripple’s dials and trackballs graded in Resolve with 1.2.10. Raising sensitivity and acceleration improved the response for their setup. They reported that the horizontal axis was reversed and Resolve’s wheel dots moved slightly after the Viewer reacted. Version 1.2.11 corrects the horizontal trackball direction on this route. The new direction passed replay and still needs a physical check. The cause of the wheel-dot delay remains open.

Linux 1.2.8 adds desktop routes for Mf playback and an opt-in Kb HDR Black Offset shortcut. X11 event delivery, reset gestures and routing were verified on an isolated Rocky display. Recurring GPU-memory dialogs blocked the live Rocky/WSL Resolve checks for these new features. Live Resolve, KDE XWayland and physical-panel checks remain open for both additions. [Requirements](INSTALL.md#experimental-mf-transport-and-hdr-black-offset)

The 1.2.9 HDR Wheels button passed simulated Bt routing. On an isolated Rocky X11 desktop, both the AT-SPI action and the pointer route activated a real GTK test button once and left it selected on a repeat press. The WSL GPU-memory dialog still blocked a live Resolve check. Native KDE XWayland and physical-panel testing remain open. [HDR setup](INSTALL.md#experimental-mf-transport-and-hdr-black-offset)

## Linux scanning

The bridge batches X11 queries and checks the desktop once per input report or idle tick. A single HID inventory selects and opens Tk or Ripple, then Nudge verifies the opened descriptor. Pending Edit results are polled every 10 ms, with a 50 ms default idle wait for Edit alone. On the same Rocky test fixtures, the 1,200-entry process scan took 0.75 ms versus 5.55 ms in the previous preview. The 96-entry HID scan took 0.28 ms versus 0.84 ms. These are scan timings.

The prior Rocky WSL lab verified native grading and returned values on two unnamed nodes in Resolve Studio 21.2.1 build 7. A replay changed Contrast from 1.000 to 1.013, showed 1.013 on simulated Kb output and reset to 1.000. Replayed Mf input moved one frame each way on Color. A separate Edit replay jogged a timeline and added a marker. The lab attested the Resolve process and socket separately because WSL restricted access to its process information.

The Rocky 1.2.7 run connected the preview to the same Resolve version. Replayed Mf input moved the real Edit playhead from 01:00:00:05 to 01:00:00:06, then the test restored it. Recurring WSL GPU warnings interrupted that Color acceptance check. The later Fedora trial verified physical Ripple grading on a native Linux desktop. Automated tests cover resumed wheel mode, cleared value feedback, Ripple routing, resets and focus loss.
