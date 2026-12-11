using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows.Automation;

namespace ResolveOffsetFeedback;

// Held-drag edits for Black Offset and the RGB Lift Gamma Gain fields (running helper only).
internal static partial class OffsetReader
{
    // Let go when Nudge has sent nothing for this long, even if it never says so.
    private const long GripWatchdogMs = 700;
    // How long after the user's own mouse input a knob turn waits before it presses again.
    private const long UserQuietMs = 250;
    private static Thread? watchdog;

    private sealed record HeldField(AutomationElement Slider, AutomationElement Number, int ProcessId);

    internal static ReadResult HoldEdit(string title, string field, IntPtr handle, int pixels)
    {
        lock (HdrPointer.GripGate)
        {
            StartWatchdog();
            try
            {
                var grip = HdrPointer.Held;
                if (grip is not null && (grip.Field != field || grip.Window != handle))
                {
                    HdrPointer.Let(grip, restore: true);
                    grip = null;
                }
                if (grip is null)
                {
                    // Hands on the mouse: don't press under them. The next turn after they let go presses again.
                    if (UserMouse.TouchedSince(HdrPointer.Now() - UserQuietMs))
                        return new(null, "mouse_moved");
                    var found = FindHoldTarget(title, field, handle);
                    if (found.Field is null)
                        return new(null, found.Reason);
                    grip = HdrPointer.Press(found.Field.Number.Current.BoundingRectangle, handle, field, found.Field);
                    if (grip is null)
                        return new(null, "hdr_read_only");
                    HdrPointer.Held = grip;
                }
                if (pixels != 0 && HdrPointer.Drag(grip, pixels) is { } reason)
                    return new(null, reason);
                var held = (HeldField)grip.Target;
                return ReadBlackOffsetValue(held.Slider, held.Number, field);
            }
            catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException
                or ArgumentException or Win32Exception or UnauthorizedAccessException or OverflowException)
            {
                if (HdrPointer.Held is { } grip)
                    HdrPointer.Let(grip, restore: true);
                RgbCache.Remove(field);
                BlackOffsetCache = null;
                return new(null, "automation_unavailable");
            }
        }
    }

    // Let go of the held field, put the cursor back and report the value Resolve settled on.
    internal static ReadResult HoldRelease()
    {
        lock (HdrPointer.GripGate)
        {
            if (HdrPointer.Held is not { } grip)
                return new(null, "not_held");
            ReadResult result = new(null, "automation_unavailable");
            HdrPointer.Let(grip, restore: true, released: () =>
            {
                try
                {
                    var held = (HeldField)grip.Target;
                    Thread.Sleep(15); // Resolve repaints the number after the button comes up.
                    result = ReadBlackOffsetValue(held.Slider, held.Number, grip.Field);
                }
                catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException)
                {
                }
            });
            return result;
        }
    }

    internal static void ReleaseHeld()
    {
        lock (HdrPointer.GripGate)
        {
            if (HdrPointer.Held is { } grip)
                HdrPointer.Let(grip, restore: true);
        }
    }

    private static void StartWatchdog()
    {
        if (watchdog is not null)
            return;
        UserMouse.Start();
        watchdog = new Thread(() =>
        {
            while (true)
            {
                // Wakes at once on the user's mouse input, so a grip under their hand lets go in a millisecond.
                UserMouse.Moved.WaitOne(50);
                lock (HdrPointer.GripGate)
                {
                    if (HdrPointer.Held is { } grip && UserMouse.TouchedSince(grip.PressedAt))
                        HdrPointer.Let(grip, restore: false);
                    else if (HdrPointer.Held is { } idle && HdrPointer.Now() - idle.LastUse > GripWatchdogMs)
                        HdrPointer.Let(idle, restore: true);
                }
            }
        }) { IsBackground = true, Name = "grip watchdog" };
        watchdog.Start();
    }

    private static (HeldField? Field, string Reason) FindHoldTarget(string title, string field, IntPtr handle)
    {
        if (!MatchesForegroundWindow(handle, title, out int processId))
            return (null, "wrong_foreground_window");
        using (var process = Process.GetProcessById(processId))
            if (!process.ProcessName.Equals("Resolve", StringComparison.OrdinalIgnoreCase))
                return (null, "wrong_foreground_window");

        AutomationElement? slider;
        if (field == "hdr_black_offset")
        {
            if (BlackOffsetCache is { } cached && cached.Window == handle && StillShown(cached.Slider, processId))
                slider = cached.Slider;
            else
            {
                BlackOffsetCache = null;
                var window = AutomationElement.FromHandle(handle);
                var exact = window.FindAll(TreeScope.Descendants, new AndCondition(Onscreen,
                    new PropertyCondition(AutomationElement.AutomationIdProperty, BlackOffsetPath)));
                slider = FindUnique(exact.Count > 0 ? exact : window.FindAll(TreeScope.Descendants, CustomElements),
                    "sliderBlackOffset", processId);
                if (slider is null || !slider.Current.IsEnabled)
                    return (null, "hdr_unavailable");
                BlackOffsetCache = (handle, slider);
            }
        }
        else if (IsHdrField(field))
        {
            slider = FindHdrSlider(AutomationElement.FromHandle(handle), handle, field, processId);
            if (slider is null || !slider.Current.IsEnabled)
                return (null, "hdr_unavailable");
        }
        else if (IsRgbField(field))
        {
            if (RgbCache.TryGetValue(field, out var cached) && cached.Window == handle && StillShown(cached.Slider, processId))
                slider = cached.Slider;
            else
            {
                RgbCache.Remove(field);
                var match = FindRgbField(AutomationElement.FromHandle(handle), processId, field);
                if (match is null)
                    return (null, "open_primaries");
                RgbCache[field] = (handle, match.Value.Slider, match.Value.ResetLabel);
                slider = match.Value.Slider;
            }
        }
        else
            return (null, "field_unavailable");

        if (slider.FindFirst(TreeScope.Children, new AndCondition(Onscreen,
                new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Edit))) is not null)
            return (null, "hdr_editing");
        var number = FindNumericChild(slider, processId);
        if (number is null || !ContainsAutomationPoint(number))
            return (null, "hdr_read_only");
        return (new HeldField(slider, number, processId), "");
    }
}
