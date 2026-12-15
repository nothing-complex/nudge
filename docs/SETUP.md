# Set up Nudge on Windows

These steps are for Windows x64. Nudge works with the Tangent Element Bt, Mf, Tk and Kb over USB, individually or as a set. [Linux experimental setup](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/INSTALL.md) · [Compatibility](COMPATIBILITY.md)

## Install or use a portable copy

Before updating, choose **Exit Nudge** from the tray. Run the new installer or unpack the portable ZIP into its own folder. Check the bottom of Settings for **Nudge 1.3.10 · build 1**. Your saved settings and shortcuts carry over.

1. Install **Python 3.12 or newer** with Tcl/Tk support. For **Resolve Studio 20 on Windows**, use **Python 3.12** for Local scripting on Edit. Nudge prefers it when it’s installed alongside a newer interpreter. Tcl/Tk is selected by default in the standard Python installer. [Python for Windows](https://www.python.org/downloads/windows/)
2. Download the Windows **setup.exe** for your Nudge version and run it. Setup installs Nudge for your Windows account and adds it to Start. The installer is unsigned. For a portable copy, extract the **win-x64.zip** and keep the extracted files together. [Nudge Windows downloads](https://github.com/nothing-complex/nudge/releases)
3. Connect the panels and quit **Tangent Hub** from its tray icon. Open **Nudge** from Start or open the portable **Nudge.exe**.

Nudge runs in the Windows notification area. Check the hidden icons under the arrow near the clock if you do not see its dot-tile icon. Right-click it for status, **Settings**, and **Exit Nudge**. The Windows builds include the feedback helper and its .NET runtime.

## DaVinci Resolve

1. In Resolve, set **Preferences → System → Control Panels** to **Tangent Devices Element**. If you changed the setting, save it and restart Resolve.
2. Open or return to your Resolve project. **Either Resolve or Nudge can start first.** Nudge waits for the connection and activates when a project window comes to the front. If it stays on **Waiting for Resolve**, restart Resolve with Nudge already running.
3. On **Color**, open **Primaries → Color Wheels** or **Color Bars**. Turn the top-left Kb knob to check Contrast and its OLED value. Use Kb **A** and **B** for the two Primary banks.
4. To use the **Edit** layout, enable Resolve Studio’s **Preferences → System → General → External Scripting Using → Local**. Nudge switches when you bring the Edit or Color page to the front. [Control positions](CONTROLS.md)

## Tangent Ripple preview

Connect Ripple before or after opening Nudge. In Resolve, use **Tangent Devices Element**. **Tangent Ripple connected** appears in Nudge’s tray menu when Ripple is active. The Element Tk takes priority when connected.

Ripple can be the only panel connected. In **Color**, hold **B** while grading for fine movement. In **Edit**, the left ball jogs and the dials navigate. The six dot buttons place timeline markers. Hold **A** for clip markers or **B** for clip adjustments. Enable Local scripting as above for these Edit controls. The preview has been exercised with recorded USB reports and simulated routing. A live Ripple test in Resolve is pending. [Ripple controls and map](CONTROLS.md#tangent-ripple)

## Stock Capture One

1. In Capture One, enable **Edit → Preferences → General → Tangent Integration → Enable Tangent device support**. Restart Capture One if you changed the preference.
2. In Nudge’s tray menu, open **Settings → Capture One**. Choose **Stock Capture One**, apply the change, then exit and reopen Nudge.
3. Open Capture One from its usual shortcut and bring the main editor to the front. If Nudge stays on **Waiting for native Tangent**, reopen Capture One with Nudge running. Select a bank with the Bt buttons and use the panel displays to find the available controls. [Capture One control map](nudge-capture-one-controls.png)

Stock support targets Capture One **16.4.6.2414** and **16.9.1.3943**. The Spektrafilm connection in Settings is for use with a separate development adapter. [Capture One verification](COMPATIBILITY.md#capture-one)

## Settings and exit

On Windows, Mf Reverse, Stop and Forward use **J**, **K** and **L**. You can switch to the native Element buttons with **Settings → Edit → Playback and clips → J / K / L**. [Transport settings](SETTINGS.md#mf-transport)

Right-click the Nudge tray icon and choose **Settings…**. Settings opens on **Home**. Adjust a control, click **Apply** in the bar at the bottom (or press **Ctrl+Enter**), then bring your editor back to the front to test it. Edits carry across pages before you apply them. Press **Ctrl+K** to search for a setting. Changing the Capture One connection mode also requires a Nudge restart. [Screenshots and steps for each Settings page](SETTINGS.md)

Choose **Assignments** to change button and dial functions. Select a page, panel and bank, click a control on the panel drawing, pick its function, then click **Apply**. To undo your changes, click **Default** for one control, **Bank** for the selected bank, or **Reset all**. [Assignment walkthrough](SETTINGS.md#assignments)

To try the optional **Baselight-style** Tk preset, set **Tk layout** on Home or in **Assignments → Tk** and click **Apply**. Select one video clip on an unlocked track for the Edit transforms. For Color, connect the Kb and open Primary A. [Preset controls](CONTROLS.md#baselight-style-tk-preset)

To add Soft Clip, connect Bt and Kb. In **Assignments**, set **Page** to **Color**, **Panel** to **Element Bt** and **Bank** to **Tools** or **Keys**. Assign **High Clip** or **Low Clip** to a button, then apply. Tap the button in Resolve Color and use Kb for the master and RGB controls. [Soft Clip positions](CONTROLS.md#soft-clip)

Assign **HDR Wheels** from **Assignments → Color → Element Bt → Tools** or **Keys**. Press that Bt button from the Color page to open the palette. To adjust Black Offset, assign **HDR Black Offset** under **Color → Element Kb → HDR shortcut**. Turn that knob while HDR Wheels is visible, or press it to reset. [HDR controls](CONTROLS.md#hdr-wheels-and-black-offset)

The Bt Tools and Keys assignment lists also include **Circle Window**, **Tracker**, **RGB LGG**, and **OFX Knobs** on Windows. **OFX Knobs** loads the selected effect and steps through its pages. In 1.3.10, open **Assignments → Color → Kb → OFX** to [customise layouts offline](SETTINGS.md#resolve-ofx). [Color bank walkthrough](CONTROLS.md#circle-window-and-tracker)

The tray also has **Screensaver**, **Mf RGB Offset**, and **Offset speed** shortcuts. Quick changes from this menu apply immediately.

To pick a screensaver, open **Settings → Displays**, click a pattern tile, then click **Apply**. **Tide (text)** is the default for new settings in 1.3.0; saved settings keep their pattern. Under **Displays → Nearby readouts** you can shape how the panels beside a moving control show its value. [Display settings](SETTINGS.md#displays)

Choose **Exit Nudge** from the tray to release the panels. To uninstall an installed copy, use **Settings → Apps → Installed apps → Nudge → Uninstall**. Your preferences remain available for the next install.

## Switch between Nudge and Tangent Hub

With Tangent Hub installed in its standard Windows location, close the Nudge Settings window and choose **Switch to Tangent Hub / Warp** from the Nudge tray. Nudge releases the panels and starts Tangent Hub. Use your existing Warp map in Tangent Hub and reconnect Resolve if needed.

To make the switch from a panel, open **Settings → Assignments → Warp**, select your panel, and assign **Switch to Tangent Hub / Warp** to a button. Apply the change and close Settings. The shortcut replaces that button’s normal press in every bank. [Assignment walkthrough](SETTINGS.md#assignments)

To switch back, quit Tangent Hub from its tray icon. Nudge stays in the tray and takes the panels back once Tangent Hub releases the connection. If Resolve has stayed disconnected, reconnect it to the panels. **Exit Nudge** still works during the handoff and leaves Tangent Hub running.

## Run from source or diagnose a connection

Install the **.NET 10 SDK** and build the feedback helper from the repository root in PowerShell.

~~~powershell
dotnet build offset_feedback/ResolveOffsetFeedback.csproj -c Release
.\Run-Nudge.cmd
~~~

`Run-Nudge.cmd` opens the tray app without arguments. To see the bridge’s console output, run `Run-Nudge.cmd --follow-project` and use **Ctrl+C** to exit. If Nudge cannot start, run `Run-Nudge.cmd --check-startup` first.

| Option | Behavior |
| --- | --- |
| `--check-startup` | On Windows, check which Python Nudge can use, Tcl/Tk and the Resolve feedback helper without taking control of the panels. |
| `--check-edit` | In Nudge 1.3.10 for Windows, open a project and run `Run-Nudge.cmd --check-edit` from Command Prompt in the Nudge folder. It prints the Python version, path and the page Resolve reports. It does not claim the panels, move the playhead or edit your project. |
| `--follow-project` | Follow the verified foreground Resolve project. The tray uses this by default. |
| `--window-title "DaVinci Resolve Studio - My Project"` | Activate only for the exact foreground project title. Use this or `--follow-project`. |
| `--capture-one-stock` | Select stock Capture One for this launch. |
| `--mf-color-offset` / `--no-mf-color-offset` | Enable or disable the RGB Offset mapping on the Mf ball for this launch. |
| `--offset-speed 0.5` | Override the Mf Offset ring speed. The accepted range is 0.01 through 4. |
| `--stock-layout` | Use Resolve’s native display and control layout in the current diagnostic launch. |
| `--reader PATH` | Use an alternate feedback helper when running from source. |
| `--tray` | Add a notification-area icon to a command-line launch. |
| `--trace` | Print diagnostic details about controls, OLED activity and verified values. |
| `--seconds N` / `--stop-file PATH` | End a test after up to 3,600 seconds, or end it when a previously absent file appears. |

~~~powershell
.\Run-Nudge.cmd --follow-project --trace
~~~

For diagnostic layout overrides and the development adapter flag, see [Development](DEVELOPMENT.md#advanced-launch-options).

[More troubleshooting](TROUBLESHOOTING.md) · [Build and test](DEVELOPMENT.md)
