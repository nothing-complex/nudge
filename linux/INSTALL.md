# Install Nudge for Linux

Nudge lets Tangent Element panels and the Ripple control the **Color** and **Edit** pages in DaVinci Resolve Studio. The installer targets 64-bit Intel and AMD PCs. Start on a computer where Resolve Studio already opens a project. Use an **X11 desktop** or a **KDE Plasma 6 Wayland desktop**.

**What has been tested?** Rocky 8.10 tests covered simulated Color and Edit routing, including Soft Clip. Earlier checks covered an RPM upgrade, a private X11 desktop, and a physical Mf under WSL. End-to-end grading and editing on a native Linux Resolve desktop remain open checks. [Detailed test results](README.md)

## 1. Install the RPM

[Download the Linux installer (.x86_64.rpm)](https://github.com/nothing-complex/nudge/releases/download/v1.2.6/nudge-element-1.2.6-1.x86_64.rpm) and save it in **Downloads**. The file ending in `.src.rpm` is for people rebuilding the installer.

Open **Terminal** from your applications menu. If you saved the installer in Downloads, paste this line and press Enter.

```sh
sudo dnf install ~/Downloads/nudge-element-1.2.6-1.x86_64.rpm
```

Enter your usual administrator password if asked. Review the package list and confirm the installation. Your computer may download Python and its windowing tools. The RPM includes Nudge, its desktop libraries, two menu entries and a USB permission rule for Ripple and the four Element models. Resolve Studio is a separate installation.

The RPM is unsigned. The [release page](https://github.com/nothing-complex/nudge/releases/tag/v1.2.6) includes SHA-256 checksums for anyone who wants to verify the download.

## 2. Check your panels

1. Plug in the panels. If they were plugged in during installation, unplug and reconnect them. Quit Tangent Hub and any other software controlling the set.
2. In Terminal, run `nudge-element doctor` **as your usual desktop user**. Look for each panel by name and **read/write allowed**. A missing panel appears as **absent**.
3. For a quick physical check, run `nudge-element identify mf`. The two Mf screens should show **Display 1 of 2** and **Display 2 of 2** for four seconds. This works before opening Resolve.

## 3. Connect to Resolve Studio

1. Open Resolve Studio. In **Preferences → System → Control Panels**, choose **Tangent Devices Element**. In **System → General**, set **External Scripting Using** to **Local**. Save the settings and close Resolve.
2. From your applications menu, open **Nudge for Resolve**. It opens a terminal. Leave that terminal open while you work. You can also start it by running `nudge-element run`.
3. Open Resolve Studio normally and bring a test project to the front. On **Edit**, try the Mf jog ring. On **Color**, try a small turn on a Tk ring. Switching pages selects the corresponding layout. Switch to another application to check that the panels pause.
4. To stop and release the panels, click the Nudge terminal and press **Ctrl+C**.

The Linux build covers Resolve Color and Edit. Numeric Color readouts from the Windows helper, the Windows tray and Capture One are available in the Windows release.

## Try the Tangent Ripple preview

If **monitor** sees the Ripple and **run** never reports a Resolve registration, see the [Linux Ripple connection preview](RIPPLE-PREVIEW.md). The 1.2.6 RPM waits for a Tangent connection that some Linux Resolve builds do not open.

Nudge automatically uses Ripple in the Tk slot. A connected Element Tk takes priority. Ripple can be the only panel connected. A Fedora 44 KDE tester confirmed input in Nudge after reloading the USB rules. Live grading and navigation with the Ripple in Resolve are still open checks.

1. Reconnect the Ripple after installation and run `nudge-element doctor` in your usual terminal. Look for **Tangent Ripple**, **read allowed** and **11/64 bytes**.
2. With Resolve Studio set to **Tangent Devices Element** and local scripting as above, open **Nudge for Resolve** or run `nudge-element run`. The terminal reports when Ripple connects.
3. Open a disposable project. On **Color**, check Lift, Gamma and Gain and try both resets for each wheel. Hold **B** for fine adjustment. On **Edit**, use the left ball to jog or the dials to navigate. The six dot buttons add timeline markers. Hold **A** for clip markers and **B** for clip adjustments. Switch away from Resolve to confirm that control pauses.
4. Open **Nudge Settings** while Nudge is stopped. **Grading** shows **Trackballs**, **Dials** and the fine multiplier. **Edit** shows the jog, navigation and reframe settings. See **If something doesn’t respond** below if run or device access fails.

Ripple has no hardware display. Nudge reports the connection in the terminal. [Ripple map and control descriptions](https://github.com/nothing-complex/nudge/blob/main/docs/CONTROLS.md#tangent-ripple)

## Adjust the controls

The Mf’s dedicated Reverse, Stop and Forward buttons send native commands to Resolve. They clear earlier queued jogs and jumps when pressed. [Mf transport and jog](../docs/CONTROLS.md#mf-transport-and-offset)

Stop Nudge with **Ctrl+C** in its terminal. Open **Nudge Settings** from your applications menu, or run `nudge-element settings`. Use **Grading** or **Edit** to tune movement, **Assignments** to choose button and dial functions by page and bank, or **Displays** to pick an Element screensaver and adjust its timing. **Split Pulse** is the default.

Click **Apply changes**, close Settings and open **Nudge for Resolve** again. In Assignments, **Default** restores one control, **Reset to defaults** restores the current bank, and **Reset all assignments…** restores every bank and the default Tk layout. [Illustrated walkthrough](https://github.com/nothing-complex/nudge/blob/main/docs/SETTINGS.md)

For the optional Baselight-style preset, choose **Assignments → Element Tk layout → Baselight-style**. It adds clip transforms to the Tk on Edit and Contrast, Pivot and Offset on Color Primary A. Color requires a connected Kb. [Tk preset control map](https://github.com/nothing-complex/nudge/blob/main/docs/CONTROLS.md#baselight-style-tk-preset)

For Soft Clip, connect Bt and Kb and choose **Assignments → Color → Element Bt → Tools** or **Keys**. Assign **High Clip** or **Low Clip** to a button, apply, and reopen Nudge. Press the Bt button to open the bank and turn a Kb knob to adjust it. [Soft Clip positions](../docs/CONTROLS.md#soft-clip)

## If something doesn’t respond

| What you see | What to try |
| --- | --- |
| The terminal reports **check USB permissions** | Run `sudo udevadm control --reload-rules`, reconnect the panel and repeat `nudge-element doctor` as your usual user. |
| The terminal stays at **Waiting for Resolve** | Leave Nudge running. Restart Resolve, open the test project and check the two Resolve preferences in step 3. |
| A ring works in diagnostics but the project stays paused | Stop Nudge and run `nudge-element focus`. Bring the open Resolve project to the front. Its title should appear. Switch away and look for **Paused**. Run this from an X11 desktop or Plasma 6 Wayland session. |
| Nudge Settings closes immediately | Stop the running Nudge session, then type `nudge-element settings` in Terminal to see the reason. |
| Resolve itself cannot open a project | Check Resolve and the graphics driver first. Confirm Resolve can open a project before testing Nudge. |

[Report a test result](https://github.com/nothing-complex/nudge/issues) with your Linux version, desktop, Resolve version, panel model and which step worked or failed. Remove project names from any output you share.

## Remove Nudge

Stop Nudge, close Settings and run:

```sh
sudo dnf remove nudge-element
```

Confirm the removal, then reconnect your panels. This removes the program, menu entries and packaged USB rule. Your personal settings are kept in `~/.config/nudge` (or under your custom `XDG_CONFIG_HOME`).
