using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Windows.Automation;

namespace ResolveOffsetFeedback;

internal static partial class OffsetReader
{
    private static readonly HashSet<string> RgbFields = [
        "lift_r", "lift_g", "lift_b", "gamma_r", "gamma_g", "gamma_b", "gain_r", "gain_g", "gain_b"
    ];

    internal static bool IsRgbField(string field) => RgbFields.Contains(field);

    // The running helper keeps each field's control between turns instead of searching Resolve's whole
    // window again. A control that went away, moved off screen or changed process is searched afresh.
    private static readonly Dictionary<string, (IntPtr Window, AutomationElement Slider, AutomationElement? ResetLabel)>
        RgbCache = new(StringComparer.Ordinal);

    private static bool StillShown(AutomationElement element, int processId)
    {
        try
        {
            return element.Current.ProcessId == processId && IsVisible(element);
        }
        catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException)
        {
            return false;
        }
    }

    internal static ReadResult EditRgb(string title, string field, HdrEdit edit)
    {
        try
        {
            if (!IsRgbField(field) || !MatchesForegroundWindow(edit.Window, title, out int processId))
                return new(null, "wrong_foreground_window");
            using var process = Process.GetProcessById(processId);
            if (!process.ProcessName.Equals("Resolve", StringComparison.OrdinalIgnoreCase))
                return new(null, "wrong_foreground_window");
            (AutomationElement Slider, AutomationElement? ResetLabel)? match = null;
            if (RgbCache.TryGetValue(field, out var cached) && cached.Window == edit.Window
                && StillShown(cached.Slider, processId))
                match = (cached.Slider, cached.ResetLabel);
            else
            {
                RgbCache.Remove(field);
                match = FindRgbField(AutomationElement.FromHandle(edit.Window), processId, field);
                if (match is null)
                    return new(null, "open_primaries");
                RgbCache[field] = (edit.Window, match.Value.Slider, match.Value.ResetLabel);
            }
            var (slider, resetLabel) = match.Value;
            decimal neutral = field.StartsWith("gain_", StringComparison.Ordinal) ? 1m : 0m;
            return ChangeVisibleValue(slider, title, processId, edit, field, neutral, resetLabel);
        }
        catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException
            or ArgumentException or Win32Exception or UnauthorizedAccessException or OverflowException)
        {
            RgbCache.Remove(field);
            return new(null, "automation_unavailable");
        }
    }

    private static (AutomationElement Slider, AutomationElement? ResetLabel)? FindRgbField(
        AutomationElement window, int processId, string field)
    {
        (AutomationElement, AutomationElement?)? result = null;
        foreach (AutomationElement pane in window.FindAll(TreeScope.Descendants, Groups))
        {
            var props = pane.Current;
            if (props.ProcessId != processId || !IsVisible(pane))
                continue;
            var fields = props.AutomationId.EndsWith(ColorWheelPath, StringComparison.Ordinal) ? ColorWheelFields
                : props.AutomationId.EndsWith(ColorBarPath, StringComparison.Ordinal) ? ColorBarFields : null;
            if (fields is null)
                continue;
            string id = fields.Single(pair => pair.Value == field).Key;
            var candidate = FindUnique(pane.FindAll(TreeScope.Descendants, Onscreen), id, processId);
            if (candidate is null)
                continue;
            if (result is not null)
                return null;
            var parent = TreeWalker.RawViewWalker.GetParent(candidate);
            string labelId = id.StartsWith("label", StringComparison.Ordinal) ? id[..^"Slider".Length]
                : "lbl" + char.ToUpperInvariant(id[0]) + id[1..^"LabelSlider".Length];
            var label = parent is null ? null : FindUnique(parent.FindAll(TreeScope.Children, TextElements),
                labelId, processId);
            result = (candidate, label);
        }
        return result;
    }

    private static ReadResult ChangeVisibleValue(AutomationElement slider, string title, int processId,
        HdrEdit edit, string field, decimal? neutral, AutomationElement? resetLabel,
        uint expectedInput = 0, uint sentTick = 0)
    {
        if (!CanChangeBlackOffset(slider, title, processId, edit))
            return new(null, "field_unavailable");
        if (slider.FindFirst(TreeScope.Children, new AndCondition(Onscreen,
                new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Edit))) is not null)
            return new(null, "hdr_editing");
        var number = FindNumericChild(slider, processId);
        var start = ReadBlackOffsetValue(slider, number, field);
        if (start.Values is not { } baseline)
            return start;
        decimal before = baseline[field];
        if (edit.Delta is null && before == neutral)
            return start;

        decimal? desired = edit.Delta is decimal delta ? before + delta : neutral;
        if (desired is null || !CanChangeBlackOffset(slider, title, processId, edit))
            return new(null, "field_unavailable");
        var target = edit.Delta is null ? resetLabel : number;
        if (target is not null && ContainsAutomationPoint(target))
        {
            if (!CanChangeBlackOffset(slider, title, processId, edit)
                || !HdrPointer.Adjust(target.Current.BoundingRectangle, edit, expectedInput, sentTick))
                return new(null, "hdr_read_only");
        }
        else if (sentTick != 0)
            return new(null, "field_unavailable");
        else if (slider.TryGetCurrentPattern(RangeValuePattern.Pattern, out object pattern)
            && pattern is RangeValuePattern range && !range.Current.IsReadOnly)
        {
            var state = range.Current;
            range.SetValue(Math.Clamp((double)desired, state.Minimum, state.Maximum));
        }
        else if (slider.TryGetCurrentPattern(ValuePattern.Pattern, out object textPattern)
                 && textPattern is ValuePattern value && !value.Current.IsReadOnly)
            value.SetValue(desired.Value.ToString(CultureInfo.InvariantCulture));
        else
            return new(null, "hdr_read_only");

        long end = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() + 150;
        do
        {
            if (!MatchesForegroundWindow(edit.Window, title, out int confirmedId) || confirmedId != processId
                || !IsVisible(slider))
                break;
            var actual = ReadBlackOffsetValue(slider, FindNumericChild(slider, processId), field);
            if (actual.Values is { } values && (edit.Delta is null ? values[field] == neutral : values[field] != before))
                return actual;
            Thread.Sleep(10);
        } while (DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() < end);
        return sentTick != 0 && MatchesForegroundWindow(edit.Window, title, out int currentPid)
            && currentPid == processId && IsVisible(slider) ? start : new(null, "hdr_no_change");
    }

    private static bool ContainsAutomationPoint(AutomationElement target)
    {
        var bounds = target.Current.BoundingRectangle;
        if (bounds.IsEmpty || bounds.Width < 1 || bounds.Height < 1)
            return false;
        var point = new System.Windows.Point(bounds.X + bounds.Width / 2, bounds.Y + bounds.Height / 2);
        var element = AutomationElement.FromPoint(point);
        for (int level = 0; level < 8 && element is not null; level++, element = TreeWalker.RawViewWalker.GetParent(element))
            if (Automation.Compare(element, target))
                return true;
        return false;
    }
}
