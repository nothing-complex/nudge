# Troubleshooting

| What you see | What to check |
| --- | --- |
| **Waiting for Resolve** | Confirm **Tangent Devices Element** in Resolve’s Control Panels preferences. Restart after changing the setting, exit Tangent Hub and open a project. |
| A port or address is already in use | Exit any earlier copy of Nudge and quit Tangent Hub. Nudge listens on `127.0.0.1:64246`. |
| Nudge seems to open without a window | Look for the blue icon in the notification area near the clock, including the hidden icons under the arrow. Right-click it for status and **Settings**. |
| Capture One waits for native Tangent | Enable Tangent device support in Capture One, choose **Stock Capture One** in Nudge, then reopen Capture One while Nudge runs. |
| The panels connect but controls stay paused | Bring the main project window to the foreground. Project Manager, dialogs and other apps pause input. If your installation uses a different Resolve window caption or executable path, try `--window-title` with the exact caption. |
| One panel goes blank or loses controls | Check its USB connection and release its buttons after reconnecting. The bridge retries modules individually. Some actions wait for another module to return. |
| The knobs move but their labels show no values | Open **Color → Primaries → Color Wheels** or **Color Bars**. Numeric overlays require a visible, readable field from Resolve. |
| Mf Offset has no effect in a tool | Switch to Primary A, Primary B or Log. Enable **Mf RGB Offset** in the tray if you want the ball to adjust RGB Offset. |
| Nudge cannot find Python or open Settings | Install Python 3.12 or newer with Tcl/Tk support. In a new console verify `py -3 -m tkinter` or `python -m tkinter` opens the Tk test window. |
| A source launch cannot find the feedback helper | Run `dotnet build offset_feedback/ResolveOffsetFeedback.csproj -c Release` from the repository root. To run an alternate build, supply its executable path with `--reader`. |

For a repeatable issue, include your Windows and editor versions, the Element modules you have attached, the tool or action involved, and the expected and observed behavior. `--trace` logs project titles and control values, so review the trace and remove private details before attaching it. [Report an issue](https://github.com/nothing-complex/nudge/issues)

For normal use, `--follow-project` expects a foreground caption beginning with **DaVinci Resolve Studio -** or **DaVinci Resolve -** and the standard Resolve executable path suffix. For unusual installations or a locked test session, use the exact title option. [Setup and command options](SETUP.md)
