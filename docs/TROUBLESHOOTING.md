# Troubleshooting

| What you see | What to check |
| --- | --- |
| **Waiting for Resolve** | Confirm **Tangent Devices Element** in Resolve’s Control Panels preferences. Restart after changing the setting, exit Tangent Hub and open a project. |
| **Connection busy** or Windows error **10048** | Exit any earlier copy of Nudge and quit Tangent Hub. Nudge listens on `127.0.0.1:64246`. The Windows tray app waits for that port to become available. |
| Nudge seems to open without a window | Look for the blue icon in the notification area near the clock, including the hidden icons under the arrow. Right-click it for status and **Settings**. |
| A Settings edit has no effect yet | Click **Apply changes**, then bring your editor to the front. For **Connection mode**, also exit and reopen Nudge. [Saving and testing changes](SETTINGS.md#save-reset-and-share-profiles) |
| The Warp shortcut does nothing | Apply the assignment and close Settings. Confirm Tangent Hub is installed in its standard Windows location and check the status in the Nudge tray. [Warp setup](SETUP.md#switch-between-nudge-and-tangent-hub) |
| Base Mem or another mapped button opens Tangent Hub | In **Assignments → Warp shortcut**, check that physical button on its panel. A Global Warp assignment overrides the press in every bank. Change it to **Default · Normal button action** and apply. |
| **Tangent Hub active** or **Waiting for Tangent Hub to release the connection** | Quit Tangent Hub from its tray icon. Once Nudge is back, reconnect Resolve if it stays disconnected. |
| Kb shows **Open FX**, **Check Blur** or **Re-arm FX** | Select the intended node with an enabled, unsplit, unkeyframed Gaussian Blur. Open **Effects → Settings**, press your assigned **OFX Knobs** button and wait for the displayed value. [OFX controls](CONTROLS.md#ofx-knobs-preview) |
| Capture One waits for native Tangent | Enable Tangent device support in Capture One, choose **Stock Capture One** in Nudge, then reopen Capture One while Nudge runs. |
| **Unsupported Capture One build** | Stock mode checks the complete Capture One version number. See the two targeted builds and verification scope. [Capture One compatibility](COMPATIBILITY.md#capture-one) |
| The panels connect but controls stay paused | Bring the main project window to the foreground. Project Manager, dialogs and other apps pause input. If your installation uses a different Resolve window caption or executable path, try `--window-title` with the exact caption. |
| One panel goes blank or loses controls | Check its USB connection and release its buttons after reconnecting. The bridge retries modules individually. Some actions wait for another module to return. |
| The knobs move but their labels show no values | Check **Value hold** on Displays. On Color, open **Primaries → Color Wheels** or **Color Bars** so Resolve exposes a readable value. [Value hold](SETTINGS.md#displays) |
| The screens are dark after a break | Move a control to wake them. To change the timeout, adjust **Blank after** under Displays. [Standby settings](SETTINGS.md#displays) |
| The Displays page is hidden | With Ripple alone, Nudge hides Displays because Ripple has no OLED. Connect an Element module to show the page. [Ripple Settings](SETTINGS.md#linux-with-ripple) |
| The Edit layout stays on Color | Enable **Local** external scripting in Resolve Studio, load a timeline and bring the Edit page forward. With Resolve Studio 20 on Windows, install Python 3.12 with Tcl/Tk and check that `Run-Nudge.cmd --check-startup` selects it. [Resolve setup](SETUP.md#davinci-resolve) |
| Mf playback buttons do not respond on Windows | With the project in front, test keyboard **J**, **K** and **L**. To use the native Element buttons, turn off **Use Resolve shortcuts for playback** under **Settings → Edit → Mf transport** and apply the change. [Mf transport settings](SETTINGS.md#mf-transport) |
| **Select a clip at playhead** or **Clip timing unsupported** | Put the playhead inside the selected clip for a clip marker. For timing the clip route cannot verify, use the timeline marker rows. [Marker positions](CONTROLS.md#add-timeline-and-clip-markers) |
| **Select one video clip** or **Selected clip track is locked** | Select one video clip on an unlocked track before turning a Kb reframe knob. [Kb reframing](CONTROLS.md#reframe-a-clip-with-kb) |
| An older Resolve build cannot report the selected clip | Enable **Settings → Edit → Older Resolve versions → Use clip at playhead** and place the playhead over one video clip on an unlocked track. [Edit settings](SETTINGS.md#edit) |
| The Baselight-style Tk preset still shows the usual wheels on Color | Apply the preset, connect the Kb, and open Primary A. On Linux, close Settings and restart Nudge after applying. [Preset controls](CONTROLS.md#baselight-style-tk-preset) |
| The Soft Clip bank does not open | Connect both Bt and Kb, open the Resolve Color page and check which Bt bank has the assignment. **Bt B** switches between Tools and Keys. If Resolve does not confirm the requested bank, Nudge returns to Primary A. [Soft Clip controls](CONTROLS.md#soft-clip) |
| Bt shows **HDR unavailable** | Bring the Resolve Color page to the front, close dialogs and try again. On Linux, check desktop accessibility and Remote Panel mode. You can also open HDR Wheels from Resolve’s toolbar. [HDR controls](CONTROLS.md#hdr-wheels-and-black-offset) |
| Mf Offset has no effect in a tool | Switch to Primary A, Primary B or Log. Enable **Mf RGB Offset** in Settings or from the Windows tray if you want the ball to adjust RGB Offset. |
| Nudge cannot start on Windows | Open Command Prompt in Nudge's installation folder and run `Run-Nudge.cmd --check-startup`. It checks Python, Tcl/Tk and the Resolve feedback helper without connecting to Resolve or the panels. |
| Nudge reports that Tcl/Tk cannot start | Enable **Tcl/Tk and IDLE** in the Python installer. In a new console, check that `py -3 -m tkinter` or `python -m tkinter` opens the Tk test window. |
| Nudge Settings says another session is running on Linux | Stop **Nudge for Resolve** with **Ctrl+C** in its terminal, then open Settings. Save, close Settings and restart Nudge. [Linux setup and USB troubleshooting](../linux/INSTALL.md#if-something-doesnt-respond) |
| A source launch cannot find the feedback helper | Run `dotnet build offset_feedback/ResolveOffsetFeedback.csproj -c Release` from the repository root. To run an alternate build, supply its executable path with `--reader`. |

For a repeatable issue, include your operating system and editor versions, the attached panel models, and what you expected to happen. `--trace` logs project titles and control values, so review the trace before attaching it. [Report an issue](https://github.com/nothing-complex/nudge/issues)

For the tray session log, paste `%LOCALAPPDATA%\TangentMidi\ElementBridge` into File Explorer and open the most recently modified `.log` file.

For normal use, `--follow-project` expects a foreground caption beginning with **DaVinci Resolve Studio -** or **DaVinci Resolve -** and the standard Resolve executable path suffix. For unusual installations or a locked test session, use the exact title option. [Setup and command options](SETUP.md)
