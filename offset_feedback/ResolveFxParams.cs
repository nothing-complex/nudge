using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Windows.Automation;

namespace ResolveOffsetFeedback;

// Experimental: read every numeric parameter of the effect in the visible Color page OFX inspector,
// and drag one of them by its "Group/Label" key. Resolve exposes no AutomationIds on OFX rows, so a row
// is a label followed by a sibling UiOFXPluginParamDoubleWidget, and a group is a frame holding a toggle
// button and a title, followed by a UiDrawerWidgetItemContainer.
internal sealed record FxParam(string Key, string Group, string Label, decimal Value, bool Visible, bool Keyed,
    bool Enabled);

internal sealed record FxSnapshot(string Effect, bool Enabled, long Token, uint InputTick, IReadOnlyList<FxParam> Params);

internal static partial class OffsetReader
{
    private sealed record FxRow(FxParam Param, AutomationElement Slider, AutomationElement? Reset);

    internal static (string? Json, string? Reason) ProbeFxParams(string title)
    {
        try
        {
            var found = FindFxRows(title);
            if (found.Reason is not null)
                return (null, found.Reason);
            var snap = found.Snapshot!;
            return (JsonSerializer.Serialize(new
            {
                effect = snap.Effect,
                enabled = snap.Enabled,
                token = snap.Token,
                input_tick = snap.InputTick,
                @params = snap.Params.Select(p => new
                {
                    key = p.Key, group = p.Group, label = p.Label,
                    value = p.Value.ToString(CultureInfo.InvariantCulture), visible = p.Visible, keyed = p.Keyed,
                    enabled = p.Enabled,
                }),
            }), null);
        }
        catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException
            or ArgumentException or Win32Exception or UnauthorizedAccessException or OverflowException)
        {
            return (null, "automation_unavailable");
        }
    }

    internal static ReadResult EditFxParam(string title, string key, HdrEdit edit, long token, uint expectedInput)
    {
        try
        {
            var found = FindFxRows(title, edit.Window, expectedInput);
            if (found.Reason is not null)
                return new(null, found.Reason);
            var snap = found.Snapshot!;
            if (snap.Token != token)
                return new(null, "fx_target_changed");
            if (!snap.Enabled)
                return new(null, "fx_disabled");
            var matches = found.Rows!.Where(r => r.Param.Key == key).ToList();
            if (matches.Count > 1)
                return new(null, "fx_param_ambiguous");
            if (matches.Count == 0)
                return new(null, "fx_param_missing");
            var row = matches[0];
            if (!row.Param.Enabled)
                return new(null, "fx_param_disabled");
            if (!row.Param.Visible)
                return new(null, "fx_param_hidden");
            if (row.Param.Keyed)
                return new(null, "fx_param_keyed");
            uint sentTick = unchecked((uint)Environment.TickCount);
            if (sentTick == 0 || sentTick == expectedInput)
                return new(null, "fx_target_changed");
            if (!MatchesForegroundWindow(edit.Window, title, out int processId))
                return new(null, "wrong_foreground_window");
            ReadResult result;
            if (edit.Delta is null)
            {
                // Reset uses the row's own reset button; a single click, then read back.
                if (row.Reset is null || !row.Reset.TryGetClickablePoint(out var point)
                    || !HdrPointer.Click(point, edit.Window, edit.Deadline))
                    return new(null, "hdr_read_only");
                Thread.Sleep(40);
                result = ReadBlackOffsetValue(row.Slider, FindNumericChild(row.Slider, processId), "ofx_value");
            }
            else
            {
                result = ChangeVisibleValue(row.Slider, title, processId, edit, "ofx_value", null, null,
                    expectedInput, sentTick);
            }
            return result.Values is { } values
                ? new(new Dictionary<string, decimal>(values) { ["fx_input_tick"] = HdrPointer.LastInputTick() })
                : result;
        }
        catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException
            or ArgumentException or Win32Exception or UnauthorizedAccessException or OverflowException)
        {
            return new(null, "automation_unavailable");
        }
    }

    private static (FxSnapshot? Snapshot, List<FxRow>? Rows, string? Reason) FindFxRows(
        string title, IntPtr bound = default, uint expectedInput = 0)
    {
        IntPtr handle = GetForegroundWindow();
        if ((bound != IntPtr.Zero && handle != bound) || !MatchesForegroundWindow(handle, title, out int processId))
            return (null, null, "wrong_foreground_window");
        using (var process = Process.GetProcessById(processId))
            if (!process.ProcessName.Equals("Resolve", StringComparison.OrdinalIgnoreCase))
                return (null, null, "wrong_foreground_window");
        uint input = HdrPointer.LastInputTick();
        if (input == 0 || (expectedInput != 0 && input != expectedInput))
            return (null, null, "fx_target_changed");
        var window = AutomationElement.FromHandle(handle);
        var pane = FindExact(window, FxPath, "OFXParameters", processId);
        if (pane is null)
            return (null, null, "fx_inspector_closed");
        var header = FindUnique(pane.FindAll(TreeScope.Descendants, TextElements), "lblEffectName", processId);
        var state = FindUnique(pane.FindAll(TreeScope.Descendants, new AndCondition(Onscreen,
            new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.CheckBox))), "cboxEffectEnabled", processId);
        if (header is null || string.IsNullOrWhiteSpace(header.Current.Name))
            return (null, null, "fx_unavailable");
        bool enabled = state is not null && state.TryGetCurrentPattern(TogglePattern.Pattern, out object toggle)
            && toggle is TogglePattern on && on.Current.ToggleState == ToggleState.On;

        var rows = new List<FxRow>();
        Walk(pane, "", false, rows, processId, 0);
        var ids = new[] { pane.GetRuntimeId(), header.GetRuntimeId() };
        if (ids.Any(id => id is null || id.Length == 0))
            return (null, null, "fx_unavailable");
        string identity = string.Join("|", ids.Select(id => string.Join(",", id)))
            + "|" + header.Current.Name + "|" + string.Join(";", rows.Select(r => r.Param.Key));
        long token = BitConverter.ToInt64(SHA256.HashData(Encoding.UTF8.GetBytes(identity))) & long.MaxValue;
        if (HdrPointer.LastInputTick() != input || !MatchesForegroundWindow(handle, title, out int pid) || pid != processId)
            return (null, null, "wrong_foreground_window");
        var snap = new FxSnapshot(header.Current.Name, enabled, token, input, rows.Select(r => r.Param).ToList());
        return (snap, rows, null);
    }

    // Live in Resolve 21.0.4.5: a group's header frame follows its drawer container, and a collapsed
    // drawer has empty bounds while its rows keep real bounds and IsOffscreen=false.
    private static void Walk(AutomationElement parent, string group, bool hidden, List<FxRow> rows, int processId,
        int depth)
    {
        if (depth > 24)
            return;
        var walker = TreeWalker.RawViewWalker;
        AutomationElement? previous = null;
        for (var child = walker.GetFirstChild(parent); child is not null; child = walker.GetNextSibling(child))
        {
            string cls = child.Current.ClassName ?? "";
            if (cls.EndsWith("UiOFXPluginParamDoubleWidget", StringComparison.Ordinal))
            {
                if (ReadDoubleRow(child, previous, group, hidden, processId) is { } row)
                    rows.Add(row);
            }
            else if (cls.EndsWith("UiOFXPluginParamBooleanWidget", StringComparison.Ordinal)
                     || cls.EndsWith("UiOFXPluginParamOptionWidget", StringComparison.Ordinal)
                     || cls.EndsWith("UiOFXPluginParamColorPickerWidget", StringComparison.Ordinal)
                     || cls.EndsWith("UiOFXPluginParamButtonRowWidget", StringComparison.Ordinal)
                     || cls.EndsWith("UiOFXPluginParamButtonWidget", StringComparison.Ordinal))
            {
                // Not driven from knobs in this experiment.
            }
            else if (cls.EndsWith("UiDrawerWidgetItemContainer", StringComparison.Ordinal))
            {
                var bounds = child.Current.BoundingRectangle;
                Walk(child, GroupTitle(walker.GetNextSibling(child)) ?? GroupTitle(previous) ?? group,
                    hidden || bounds.IsEmpty || bounds.Width < 1 || bounds.Height < 1, rows, processId, depth + 1);
            }
            else
            {
                Walk(child, group, hidden, rows, processId, depth + 1);
            }
            previous = child;
        }
    }

    private static string? GroupTitle(AutomationElement? frame)
    {
        if (frame is null)
            return null;
        bool button = false;
        string? title = null;
        var walker = TreeWalker.RawViewWalker;
        for (var child = walker.GetFirstChild(frame); child is not null; child = walker.GetNextSibling(child))
        {
            var type = child.Current.ControlType;
            if (type == ControlType.Button || type == ControlType.CheckBox)
                button = true;
            else if (type == ControlType.Text && !string.IsNullOrWhiteSpace(child.Current.Name))
                title ??= child.Current.Name.Trim();
        }
        return button ? title : null;
    }

    private static FxRow? ReadDoubleRow(AutomationElement widget, AutomationElement? labelElement, string group,
        bool hidden, int processId)
    {
        string label = labelElement?.Current.Name?.Trim() ?? "";
        if (label.Length == 0)
            return null;
        AutomationElement? number = null;
        foreach (AutomationElement text in widget.FindAll(TreeScope.Descendants,
                     new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Text)))
        {
            if (text.Current.ProcessId == processId && TryParseValue(text.Current.Name, out _))
            {
                if (number is not null)
                    return null;
                number = text;
            }
        }
        var slider = number is null ? null : TreeWalker.RawViewWalker.GetParent(number);
        if (number is null || slider is null || !TryParseValue(number.Current.Name, out decimal value))
            return null;

        bool keyed = false;
        AutomationElement? reset = null;
        foreach (AutomationElement element in widget.FindAll(TreeScope.Descendants, Condition.TrueCondition))
        {
            string cls = element.Current.ClassName ?? "";
            if (cls.EndsWith("UiKeyframeWidgetContainer", StringComparison.Ordinal))
            {
                // Prev/next/reset are enabled on every row; only the keyframe checkbox means animated.
                var boxes = element.FindAll(TreeScope.Descendants,
                    new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.CheckBox));
                keyed |= boxes.Cast<AutomationElement>().Any(b =>
                    b.TryGetCurrentPattern(TogglePattern.Pattern, out object p) && p is TogglePattern t
                    && t.Current.ToggleState == ToggleState.On);
                // The 22 px reset is the widest button in the keyframe container.
                double widest = 0;
                foreach (AutomationElement button in element.FindAll(TreeScope.Descendants,
                             new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Button)))
                {
                    var r = button.Current.BoundingRectangle;
                    if (!r.IsEmpty && r.Width >= 18 && r.Width > widest)
                    {
                        widest = r.Width;
                        reset = button;
                    }
                }
            }
        }
        string key = group.Length == 0 ? label : group + "/" + label;
        return new(new FxParam(key, group, label, value, !hidden && IsVisible(number), keyed,
            slider.Current.IsEnabled), slider, reset);
    }
}
