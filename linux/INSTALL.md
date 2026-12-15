# Install Nudge for Linux

Nudge lets Tangent Element panels and the Ripple control the **Color** and **Edit** pages in DaVinci Resolve Studio. The installer targets 64-bit Intel and AMD PCs. Start on a computer where Resolve Studio already opens a project. Use an **X11 desktop** or a **KDE Plasma 6 Wayland desktop**.

**[Linux 1.3.10 experimental](https://github.com/nothing-complex/nudge/releases/tag/v1.3.10-linux.1).** Try it on a disposable project. Before upgrading, exit Nudge and back up your settings folder (normally `~/.config/nudge`). [Previous 1.2.13 release](https://github.com/nothing-complex/nudge/releases/tag/v1.2.13). [New controls and remaining differences](PARITY.md)

**What has been tested?** Replayed panel input drove Resolve Studio 21.2.1 on Rocky 8.10 under WSLg. A physical Ripple worked on Fedora 44 KDE Wayland with an earlier release. We need native Linux feedback on this build. [Detailed test results](PARITY.md)

## 1. Install the RPM

Save [**nudge-element-1.3.10-1.x86_64.rpm**](https://github.com/nothing-complex/nudge/releases/download/v1.3.10-linux.1/nudge-element-1.3.10-1.x86_64.rpm) in **Downloads**. The file ending in `.src.rpm` is for people rebuilding the installer. [All assets for this release](https://github.com/nothing-complex/nudge/releases/tag/v1.3.10-linux.1)

Open **Terminal** from your applications menu. If you saved the installer in Downloads, paste this line and press Enter.

```sh
sudo dnf install ~/Downloads/nudge-element-1.3.10-1.x86_64.rpm
```

Enter your usual administrator password if asked. Review the package list and confirm the installation. Your computer may download Python and its windowing tools. The RPM includes Nudge, its desktop libraries, two menu entries and a USB permission rule for Ripple and the four Element models. Resolve Studio is a separate installation. The local inspector reader uses Tesseract. Check that `tesseract --list-langs` includes `eng`. Rocky 8 AppStream includes it in the main package. On Fedora, install `tesseract-langpack-eng` if missing. [Using OFX on Kb](PARITY.md#resolve-ofx)

The RPM is unsigned. Compare `sha256sum ~/Downloads/nudge-element-1.3.10-1.x86_64.rpm` with [the published checksum](https://github.com/nothing-complex/nudge/releases/download/v1.3.10-linux.1/SHA256SUMS.txt) before installing.

## 2. Check your panels

1. Plug in the panels. If they were plugged in during installation, unplug and reconnect them. Quit Tangent Hub and any other software controlling the set.
2. In Terminal, run `nudge-element doctor` **as your usual desktop user**. Look for each panel by name and **read/write allowed**. A missing panel appears as **absent**.
3. For a quick physical check, run `nudge-element identify mf`. The two Mf screens should show **Display 1 of 2** and **Display 2 of 2** for four seconds. This works before opening Resolve.

## 3. Connect to Resolve Studio

1. Open Resolve Studio. In **Preferences → System → General**, set **External Scripting Using** to **Local**. This enables Edit.
2. To enable Color too, choose **DaVinci Resolve Advanced Panel** under **System → Control Panels**. Add this line under **System → Advanced**, then save Preferences and close Resolve.

   ~~~text
   Local.Panel.Remote.Address = 127.0.0.1:20323
   ~~~

3. Open **Nudge for Resolve** from your applications menu. Look for the blue grid icon by the clock, then start Resolve Studio. If you only set up Edit, you can start Nudge with Resolve already open.
4. Bring a test project to the front. On **Edit**, try the Mf jog ring or Ripple’s left ball. On **Color**, show **Primaries Color Wheels** and try a small turn on a Tk or Ripple ring. Switch to another application to check that the panels pause.
5. To release the panels, right-click the Nudge icon and choose **Exit Nudge**.

## Tray and Settings

Click the icon for **Settings**. You can also launch **Nudge Settings** or open **Nudge for Resolve** again to bring Settings forward. **Apply** saves changes. Closing Settings leaves the panels connected.

Right-click for the connection status, **Settings**, **Screensaver**, **Mf cursor**, **Mf RGB Offset**, **Offset speed** and **Exit Nudge**. Close Settings to use the quick switches. A standalone Ripple hides the Element controls.

On KDE, check the tray overflow if the icon is hidden. Nudge supports StatusNotifierItem and classic X11 trays. Without a tray host, a small Nudge window provides **Settings** and **Menu**. Closing that small window exits Nudge.

For diagnostic output, run `nudge-element run` in a terminal and keep it open. Use `--no-tray` for terminal-only operation. Press **Ctrl+C** to exit.

Color follows the selected node and shows confirmed values for the supported controls. Edit stays available through Local scripting while Color waits for its connection. [Linux control coverage and legacy mode](RIPPLE-PREVIEW.md)

## Try the Tangent Ripple preview

If you’re upgrading from 1.2.6 or earlier, follow the Resolve preferences above. Those builds expected stock Tangent registration.

Nudge automatically uses Ripple in the Tk slot. A connected Element Tk takes priority. Ripple can be the only panel connected. On Fedora 44 KDE, reloading the USB rules resolved the tester’s permission issue.

1. Reconnect the Ripple after installation and run `nudge-element doctor` in your usual terminal. Look for **Tangent Ripple**, **read allowed** and **11/64 bytes**.
2. With Resolve Studio set up as above, open **Nudge for Resolve** or run `nudge-element run`. The terminal reports when Ripple connects.
3. Open a disposable project. On **Color**, check Lift, Gamma and Gain and try both resets for each wheel. Hold **B** for fine adjustment. On **Edit**, use the left ball to jog or the dials to navigate. The six dot buttons add timeline markers. Hold **A** for clip markers and **B** for clip adjustments. Switch away from Resolve to confirm that control pauses.
4. Open **Nudge Settings** while Nudge is stopped. **Grading** shows **Trackballs**, **Dials** and the fine multiplier. **Edit** shows the jog, navigation and reframe settings. See **If something doesn’t respond** below if run or device access fails.

Ripple has no hardware display. Check **Connected** in the menu or the terminal output. If you’re upgrading from 1.2.10, exit and reopen Nudge after installing the RPM, then roll each ball left and right on **Color** to try the direction correction. To adjust how fast the balls move, open **Settings → Grading → Trackballs**. [Ripple map and control descriptions](../docs/CONTROLS.md#tangent-ripple)

## Adjust the controls

### Experimental Mf transport and HDR Black Offset

Nudge 1.3.10 for Linux sends stock **J**, **K** and **L** from the Mf’s dedicated Reverse, Stop and Forward buttons on Edit and Color. Resolve must have focus in X11 or XWayland. The buttons clear pending jogs and jumps first. [Mf transport and jog](../docs/CONTROLS.md#mf-transport-and-offset) Hold Stop and tap Forward or Reverse to step one frame.

For HDR Wheels and Black Offset, use the normal Remote Panel mode. In **Nudge Settings → Assignments → Color**, choose **Element Bt → Tools** or **Keys** and assign **HDR Wheels** to a button. To adjust Black Offset, choose **Element Kb → HDR shortcut** and assign **HDR Black Offset** to a knob. Save and press the Bt button on the Resolve Color page. Turn the Kb knob to adjust the selected node, or press it to reset.

The preview first checks for a matching visible palette. For an unrecognized HDR field it can also use the desktop’s AT-SPI accessibility service to find the HDR button and field. It can click the verified toolbar button and restore the cursor when the tool only exposes a generic toggle action. If Resolve does not appear on the bus, enable desktop accessibility before launching Resolve. Qt builds that support `QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1` can also enable accessibility for the Resolve process. If Bt displays **HDR unavailable**, open HDR Wheels in Resolve manually. [Qt accessibility documentation](https://doc.qt.io/qt-6/qaccessible.html)

Leave the preview running. Open **Nudge Settings** from your applications menu, or run `nudge-element settings`. Use **Grading** or **Edit** to tune movement, **Assignments** to choose button and dial functions by page and bank, or **Displays** to pick an Element screensaver and adjust its timing. **Split Pulse** is the default.

Save the changes and return to Resolve. In Assignments, **Default** restores one control and **Bank** restores the bank. [Illustrated walkthrough](../docs/SETTINGS.md)

For the optional Baselight-style preset, choose **Assignments → Element Tk layout → Baselight-style**. It adds clip transforms to the Tk on Edit and Contrast, Pivot and Offset on Color Primary A. Tap **Tk A** on Primary A to switch between the preset and the regular wheels. Remote Panel requires no Kb for the preset itself. [Tk preset control map](../docs/CONTROLS.md#baselight-style-tk-preset)

## If something doesn’t respond

| What you see | What to try |
| --- | --- |
| The terminal reports **check USB permissions** | Run `sudo udevadm control --reload-rules`, reconnect the panel and repeat `nudge-element doctor` as your usual user. |
| The OLED shows **Waiting for Remote Panel** | Edit can still work. Check **DaVinci Resolve Advanced Panel** and the exact loopback address in step 3, then start Nudge before reopening Resolve. |
| The OLED shows **Waiting for panel values** | Color has connected. Open **Primaries Color Wheels** in the foreground project so Resolve sends the current wheel state. |
| The terminal reports that the socket owner could not be verified | Run both apps as your usual user. The Color route pauses if it cannot verify that Resolve owns the local connection. See [Protected Resolve process](#protected-resolve-process). |
| A ring works in diagnostics but the project stays paused | Stop Nudge and run `nudge-element focus`. Bring the open Resolve project to the front. Its title should appear. Switch away and look for **Paused**. Run this from an X11 desktop or Plasma 6 Wayland session. |
| Nudge Settings closes immediately | Stop the running Nudge session, then type `nudge-element settings` in Terminal to see the reason. |
| Resolve itself cannot open a project | Check Resolve and the graphics driver first. Confirm Resolve can open a project before testing Nudge. |

[Report a test result](https://github.com/nothing-complex/nudge/issues) with your Linux version, desktop, Resolve version, panel model and which step worked or failed. Remove project names from any output you share.

## Protected Resolve process

Skip this on a normal desktop. If you have confirmed that Linux blocks access to your running Studio process, the RPM includes an optional read-only check. Only use it with a trusted, root-owned installation. Keep Nudge and Resolve running as your usual user.

Find the main Studio PID in your system monitor. In a separate terminal replace `12345` with that number. Use the installed Python 3.12 or newer interpreter.

```sh
sudo /usr/bin/python3.12 -ISB /usr/share/nudge-element/nudge_verify.py 12345
```

On systems with a newer default Python, use `/usr/bin/python3` if it is at least 3.12. This one command needs permission to read protected process information. It does not launch Resolve or install a service. It sends a fresh identity and local panel socket check only to the same desktop account. It accepts no commands. Start Nudge again if the connection was refused. Press **Ctrl+C** in the verifier terminal to end the check. It also stops when that process exits. An unsupported desktop or missing screen locker can still keep control paused.

## Remove Nudge

Stop Nudge, close Settings and run:

```sh
sudo dnf remove nudge-element
```

Confirm the removal, then reconnect your panels. This removes the program, menu entries and packaged USB rule. Your personal settings are kept in `~/.config/nudge` (or under your custom `XDG_CONFIG_HOME`).
