# Setup

## Requirements

- A Windows x64 PC with DaVinci Resolve and a Tangent Element Tk, Mf, Kb or Bt module. The custom layout was developed against a full four-module set.
- Python 3.12 or newer for both the portable ZIP and the source build.
- The .NET 9 SDK if you are compiling from source. The portable ZIP ships with a self-contained feedback helper.

## Connect to Resolve

1. Connect the panels by USB.
2. Open **Preferences → System → Control Panels** in Resolve and set the panel type to **Tangent Devices Element**. If you changed it, save the setting and close Resolve so it takes effect when you reopen it.
3. Exit Tangent Hub from the Windows notification area. It uses the same panels and localhost connection as Panel Beater.
4. Unpack the Windows x64 ZIP to a folder and run **Run-Panel-Beater.cmd**. Keep the console open.
5. Open Resolve and load a project. If Resolve is already open, switch back to its project window. If the console still says **Waiting for Resolve** after your project is open, restart Resolve with Panel Beater running.

You can start Panel Beater before or after Resolve. Panel Beater waits for Resolve to connect and activates when the project window is in front. On the Color page, open **Primaries → Color Wheels** or **Color Bars** to see live values. Panel Beater asks for Primary A when it first starts controlling the project.

## Run from source

From the repository root in PowerShell:

~~~powershell
dotnet build offset_feedback/ResolveOffsetFeedback.csproj -c Release
python -B element_resolve.py --follow-project
~~~

The Python bridge uses the standard library. The build places the feedback helper at `offset_feedback/bin/Release/net9.0-windows/ResolveOffsetFeedback.exe`.

## Launch options

Add options to `python -B element_resolve.py` or to `Run-Panel-Beater.cmd`. Choose one project selector for an explicit launch.

| Option | Behavior |
| --- | --- |
| `--follow-project` | Follow the verified foreground Resolve project. This is the portable launcher’s default. |
| `--window-title "DaVinci Resolve Studio - My Project"` | Activate only for the exact foreground window title. Match the spelling and capitalization shown by Resolve. |
| `--mf-color-offset` | Enable the experimental Mf ball mapping for RGB Offset. Use with a project selector. |
| `--offset-speed 0.5` | Set the Mf ring sensitivity. The default is `0.5` and the accepted range is `0.01` through `4`. |
| `--stock-layout` | Use Resolve’s native display and control layout. This mode skips the feedback helper and the custom screensaver. |
| `--reader PATH` | Use a different copy of `ResolveOffsetFeedback.exe` when running from source. |
| `--trace` | Print diagnostic details about controls, OLED activity and verified values. |
| `--stop-file PATH` | Request a shutdown by creating this file after the bridge starts. The file must be absent at startup. |
| `--seconds N` | Set a run time limit for a test session, up to 3,600 seconds. |

For example, enable the optional Mf ball with the portable launcher:

~~~powershell
.\Run-Panel-Beater.cmd --follow-project --mf-color-offset
~~~

See `python -B element_resolve.py --help` for the full list of command options.

## Stop or return to the factory layout

Press **Ctrl+C** in the Panel Beater console. Start Tangent Hub again and reconnect Resolve. The same Tangent Devices Element preference works with both. If Resolve is still waiting for the former connection, restart Resolve.
