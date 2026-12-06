using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Automation;

namespace ResolveOffsetFeedback;

internal static partial class OffsetReader
{
    private const string FxPath = ColorPage + "m_pColorPanel.frameVerticalContainer.m_pFrameOFXPlugin."
        + "UiColorOFXInspectorImp.frameWidgets.stackedWidget.pageParameters.OFXParameters";
    private const string FxStrength = "ofx_strength";

    internal static ReadResult ReadOrEditFx(string title, HdrEdit? edit = null, long token = 0, uint expectedInput = 0)
    {
        try
        {
            IntPtr handle = GetForegroundWindow();
            if ((edit is { } bound && handle != bound.Window)
                || !MatchesForegroundWindow(handle, title, out int processId))
                return new(null, "wrong_foreground_window");
            using var process = Process.GetProcessById(processId);
            if (!process.ProcessName.Equals("Resolve", StringComparison.OrdinalIgnoreCase))
                return new(null, "wrong_foreground_window");
            var window = AutomationElement.FromHandle(handle);
            uint input = HdrPointer.LastInputTick();
            if (input == 0 || (edit is not null && input != expectedInput))
                return new(null, "fx_target_changed");
            var pane = FindExact(window, FxPath, "OFXParameters", processId);
            if (pane is null)
                return new(null, "fx_inspector_closed");
            var target = FindFxStrength(pane, processId);
            if (target is null)
                return new(null, "fx_unavailable");
            var (slider, label, identity) = target.Value;
            if (!MatchesForegroundWindow(handle, title, out int pid) || pid != processId
                || HdrPointer.LastInputTick() != input)
                return new(null, "wrong_foreground_window");
            if (edit is not { } change)
            {
                var sample = ReadBlackOffsetValue(slider, FindNumericChild(slider, processId), FxStrength);
                return sample.Values is { } fields
                    ? new(new Dictionary<string, decimal>(fields)
                        { ["fx_binding"] = identity, ["fx_input_tick"] = input }) : sample;
            }
            if (identity != token)
                return new(null, "fx_target_changed");
            if (change.Delta is null)
                return new(null, "hdr_read_only");
            // Mouse/keyboard input can change nodes while Qt reuses the same
            // inspector objects. Only extend the binding across our own drag.
            uint sentTick = unchecked((uint)Environment.TickCount);
            if (sentTick == 0 || sentTick == input)
                return new(null, "fx_target_changed");
            var result = ChangeVisibleValue(slider, title, processId, change, FxStrength, null, label,
                expectedInput, sentTick);
            if (HdrPointer.LastInputTick() != sentTick)
                return new(null, "fx_target_changed");
            return result.Values is { } values
                ? new(new Dictionary<string, decimal>(values) { ["fx_input_tick"] = sentTick })
                : result;
        }
        catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException
            or ArgumentException or Win32Exception or UnauthorizedAccessException or OverflowException)
        {
            return new(null, "automation_unavailable");
        }
    }

    private static (AutomationElement Slider, AutomationElement Label, long Token)? FindFxStrength(
        AutomationElement pane, int processId)
    {
        var header = FindUnique(pane.FindAll(TreeScope.Descendants, TextElements), "lblEffectName", processId);
        var state = FindUnique(pane.FindAll(TreeScope.Descendants, new AndCondition(Onscreen,
            new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.CheckBox))), "cboxEffectEnabled", processId);
        if (header?.Current.Name != "Gaussian Blur" || state is null || !state.Current.IsEnabled
            || !state.TryGetCurrentPattern(TogglePattern.Pattern, out object pattern)
            || pattern is not TogglePattern enabled || enabled.Current.ToggleState != ToggleState.On)
            return null;
        AutomationElement? label = null;
        foreach (AutomationElement text in pane.FindAll(TreeScope.Descendants, TextElements))
        {
            if (text.Current.Name != "Strength" || text.Current.ProcessId != processId || !IsVisible(text))
                continue;
            if (label is not null)
                return null;
            label = text;
        }
        var row = label is null ? null : TreeWalker.RawViewWalker.GetNextSibling(label);
        if (row is null || !row.Current.IsEnabled || !IsVisible(row))
            return null;

        var buttons = row.FindAll(TreeScope.Descendants, new AndCondition(Onscreen,
            new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Button)));
        var keyframes = row.FindAll(TreeScope.Descendants, new AndCondition(Onscreen,
            new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.CheckBox)));
        if (keyframes.Count != 1 || buttons.Cast<AutomationElement>().Count(b => !b.Current.IsEnabled) < 2
            || !keyframes[0].TryGetCurrentPattern(TogglePattern.Pattern, out object checkedPattern)
            || checkedPattern is not TogglePattern keyframe || keyframe.Current.ToggleState != ToggleState.Off)
            return null;

        AutomationElement? number = null;
        foreach (AutomationElement text in row.FindAll(TreeScope.Descendants, TextElements))
        {
            if (text.Current.ProcessId != processId || !IsVisible(text)
                || !decimal.TryParse(text.Current.Name, NumberStyles.Float, CultureInfo.InvariantCulture, out _))
                continue;
            if (number is not null)
                return null;
            number = text;
        }
        if (number is null || label is null)
            return null;
        var slider = TreeWalker.RawViewWalker.GetParent(number);
        if (slider is null || !slider.Current.IsEnabled || !IsVisible(slider))
            return null;
        var ids = new[] { pane.GetRuntimeId(), header.GetRuntimeId(), slider.GetRuntimeId() };
        if (ids.Any(id => id is null || id.Length == 0))
            return null;
        string identity = string.Join("|", ids.Select(id => string.Join(",", id)));
        long token = BitConverter.ToInt64(SHA256.HashData(Encoding.UTF8.GetBytes(identity))) & long.MaxValue;
        return token == 0 ? null : (slider, label, token);
    }
}
