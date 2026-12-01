# Set up Nudge

Nudge 1.0 runs on a Windows x64 PC with a Tangent Element Bt, Mf, Tk or Kb connected by USB. The layout was designed for all four modules. See the tested host versions in [Compatibility](COMPATIBILITY.md).

## Install or use a portable copy

1. Install **Python 3.12 or newer** with Tcl/Tk support. Tcl/Tk is selected by default in the standard Python installer. [Python for Windows](https://www.python.org/downloads/windows/)
2. Download **Nudge-1.0.0-win-x64-setup.exe** and run it. Setup installs Nudge for your Windows account and adds it to Start. For a portable copy, extract **Nudge-1.0.0-win-x64.zip** and open **Nudge.exe** in the extracted folder. [Nudge Windows downloads](https://github.com/nothing-complex/nudge/releases/latest)
3. If an earlier copy is running, exit it from its tray icon before opening Nudge 1.0. Connect the panels and exit **Tangent Hub** from its tray icon. Open **Nudge** from Start or open the portable **Nudge.exe**.

Nudge runs in the Windows notification area. Check the hidden icons under the arrow near the clock if you do not see its blue icon. Right-click it for status, **Settings**, and **Exit Nudge**. The Windows builds include the feedback helper and its .NET runtime.

## DaVinci Resolve

1. In Resolve, set **Preferences → System → Control Panels** to **Tangent Devices Element**. If you changed the setting, save it and restart Resolve.
2. Open or return to your Resolve project. **Either Resolve or Nudge can start first.** Nudge waits for the connection and activates when a project window comes to the front. If it stays on **Waiting for Resolve**, restart Resolve with Nudge already running.
3. On **Color**, open **Primaries → Color Wheels** or **Color Bars**. Turn the top-left Kb knob to check Contrast and its OLED value. Use Kb **A** and **B** for the two Primary banks.
4. To use the **Edit** layout, enable Resolve Studio’s **Preferences → System → General → External Scripting Using → Local**. Nudge switches when you bring the Edit or Color page to the front. [Control positions](CONTROLS.md)

## Stock Capture One

1. In Capture One, enable **Edit → Preferences → General → Tangent Integration → Enable Tangent device support**. Restart Capture One if you changed the preference.
2. In Nudge’s tray menu, open **Settings → Capture One**. Choose **Stock Capture One**, apply the change, then exit and reopen Nudge.
3. Open Capture One from its usual shortcut and bring the main editor to the front. If Nudge stays on **Waiting for native Tangent**, reopen Capture One with Nudge running. Select a bank with the Bt buttons and use the panel displays to find the available controls. [Capture One control map](nudge-capture-one-controls.png)

Stock support targets Capture One **16.4.6.2414** and **16.9.1.3943**. The Spektrafilm connection in Settings is for use with a separate development adapter. [Capture One verification](COMPATIBILITY.md#capture-one)

## Settings and exit

Open **Settings** from the Nudge tray icon. Use **Apply changes** to save, **Reset page** to restore the current page’s defaults, and **Export profile** or **Import profile** to move settings between machines. Changing Capture One connection mode takes effect when Nudge restarts.

Choose **Exit Nudge** from the tray to release the panels. To use Tangent’s factory layout again, start Tangent Hub and reconnect or restart the editor. To uninstall an installed copy, use **Settings → Apps → Installed apps → Nudge → Uninstall**. Your preferences remain available for the next install.

## Run from source or diagnose a connection

Install the **.NET 10 SDK** and build the feedback helper from the repository root in PowerShell.

~~~powershell
dotnet build offset_feedback/ResolveOffsetFeedback.csproj -c Release
.\Run-Nudge.cmd
~~~

`Run-Nudge.cmd` opens the tray app without arguments. With command-line options it runs the bridge in your console. Use **Ctrl+C** to exit that diagnostic session.

| Option | Behavior |
| --- | --- |
| `--follow-project` | Follow the verified foreground Resolve project. The tray uses this by default. |
| `--window-title "DaVinci Resolve Studio - My Project"` | Activate only for the exact foreground project title. Use this or `--follow-project`. |
| `--capture-one-stock` | Select stock Capture One for this launch. |
| `--mf-color-offset` | Enable the RGB Offset mapping on the Mf ball for this launch. |
| `--offset-speed 0.5` | Override the Mf Offset ring speed. The accepted range is 0.01 through 4. |
| `--stock-layout` | Use Resolve’s native display and control layout in the current diagnostic launch. |
| `--trace` | Print diagnostic details about controls, OLED activity and verified values. |

~~~powershell
.\Run-Nudge.cmd --follow-project --trace
~~~

[More troubleshooting](TROUBLESHOOTING.md) · [Build and test](DEVELOPMENT.md)
