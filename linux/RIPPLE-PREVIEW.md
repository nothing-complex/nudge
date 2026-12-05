# Ripple preview for Linux

If `nudge-element monitor ripple` shows motion but Resolve stays at **Waiting for Resolve**, the USB side is working. Nudge 1.2.6 waits for Resolve’s Tangent registration. In the inspected Linux Resolve 21.0.4 and 21.2.1 builds, the panel preference can appear even though Resolve does not open that connection. A Fedora 44 KDE report from Resolve Studio 21.0 build 47 showed the same missing registration.

The 1.2.7 Linux preview adds two opt-in routes. For Fedora, Nobara, AlmaLinux or Rocky Linux on x86-64, save the preview RPM to Downloads and install it:

```bash
sudo dnf install ~/Downloads/nudge-element-1.2.7-0.1.ripple_preview.x86_64.rpm
```

Use a test project for the first check. Close any existing Nudge window and use your regular terminal for the commands below.

## Edit via Local scripting

1. In Resolve Studio, enable **Preferences → System → General → External Scripting Using → Local**. Set **Control Panels** to **None** if you are testing Edit alone.
2. Run `nudge-element run --script-edit --ripple`. For a source checkout, use `python3.12 nudge_linux.py run --script-edit --ripple`.
3. Open an **Edit** timeline and bring it forward. The left ball jogs, the rings navigate, and the dot buttons make markers. The [Ripple Edit map](../docs/nudge-ripple-controls.png) shows the assignments.

This route requires a single verified Resolve process with an open Edit timeline. You can check the Local scripting connection without opening the panels with `nudge-element doctor --resolve-script`.

## Color via Remote Panel

1. Leave Local scripting enabled. In **Preferences → System → Control Panels**, choose the **DaVinci Resolve Advanced Panel**. In **System → Advanced**, add:

   ~~~text
   Local.Panel.Remote.Address = 127.0.0.1:20323
   ~~~

2. Save and quit Resolve. Start `nudge-element run --remote-panel --ripple` in your regular terminal, then reopen Resolve. The source equivalent is `python3.12 nudge_linux.py run --remote-panel --ripple`.
3. Open a test clip on **Color**, show **Primaries**, and try a small turn on the left ring. The three wheels and reset pairs control Resolve’s Lift, Gamma and Gain on the selected node. Hold **B** for finer movement. Switch to a second serial node and check that its wheel responds independently.
4. To go back to Edit-only testing, remove the advanced address, set **Control Panels** back to **None**, and restart Resolve and Nudge.

Remote Panel listens only on localhost. Nudge verifies the Resolve executable, socket owner, foreground project and current page before forwarding input. If it says the owner could not be verified, leave it paused. When no Color state has arrived, show **Primaries** in the foreground project. To use a non-default port, set the same loopback port in Resolve and pass it with `--remote-port`.

The prior Rocky WSL lab verified native grading and returned values on two unnamed nodes in Resolve Studio 21.2.1, and Edit jog and markers with replayed Ripple reports. The current preview also passed simulated Ripple-to-Remote Panel routing, reset and focus-pause checks. A physical Ripple on a native Linux desktop and the tester’s exact Studio 21.0 build 47 still await verification.
