using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Windows.Automation;

namespace ResolveOffsetFeedback;

// Experimental: read every slider, checkbox and dropdown of the effect in the visible Color page OFX
// inspector, and change one of them by its "Group/Label" key. Resolve exposes no AutomationIds on OFX
// rows, so a row is a label followed by a sibling UiOFXPluginParam*Widget, and a group is a frame
// holding a toggle button and a title, next to a UiDrawerWidgetItemContainer.
internal sealed record FxParam(string Key, string Group, string Label, string Kind, decimal Value, string Text,
    bool Visible, bool Collapsed, bool Keyed, bool Enabled);

internal sealed record FxSnapshot(string Effect, bool Enabled, long Token, uint InputTick, IReadOnlyList<FxParam> Params);

internal static partial class OffsetReader
{
    private const string FxSlider = "slider";
    private const string FxToggle = "toggle";
    private const string FxOption = "option";

    // Target: the number for a slider, the check box, or the combo box. Expander: the collapsed
    // group's header button, when the row sits inside one.
    private sealed record FxRow(FxParam Param, AutomationElement Widget, AutomationElement Target,
        AutomationElement? Reset, AutomationElement? Expander);

    internal static (string? Json, string? Reason) ProbeFxParams(string title, IntPtr window = default)
    {
        try
        {
            var found = FindFxRows(title, window);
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
                    key = p.Key, group = p.Group, label = p.Label, kind = p.Kind,
                    value = p.Value.ToString(CultureInfo.InvariantCulture), text = p.Text,
                    visible = p.Visible, collapsed = p.Collapsed, keyed = p.Keyed, enabled = p.Enabled,
                }),
            }), null);
        }
        catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException
            or ArgumentException or Win32Exception or UnauthorizedAccessException or OverflowException)
        {
            return (null, "automation_unavailable");
        }
    }

    // op: null for a drag (edit.Delta) or "reset" | "toggle" | "next" | "prev".
    internal static ReadResult EditFxParam(string title, string key, string? op, HdrEdit edit, long token,
        uint expectedInput)
    {
        try
        {
            var found = FindFxRows(title, edit.Window, expectedInput, key);
            if (found.Reason is not null)
                return new(null, found.Reason);
            var snap = found.Snapshot!;
            if (snap.Token != token)
                return new(null, "fx_target_changed");
            if (!snap.Enabled)
                return new(null, "fx_disabled");
            var picked = PickRow(found.Rows!, key);
            if (picked.Reason is not null)
                return new(null, picked.Reason);
            var row = picked.Row!;
            if (row.Param.Keyed)
                return new(null, "fx_param_keyed");
            bool kindMatches = op switch
            {
                null or "reset" => row.Param.Kind == FxSlider,
                "toggle" => row.Param.Kind == FxToggle,
                "next" or "prev" => row.Param.Kind == FxOption,
                _ => false,
            };
            if (!kindMatches)
                return new(null, "fx_param_missing");
            if (!MatchesForegroundWindow(edit.Window, title, out int processId))
                return new(null, "wrong_foreground_window");

            uint input = expectedInput;
            if (!row.Param.Visible)
            {
                // Open the row's collapsed group, or scroll it into view, then find it again. Our own
                // click moves the last-input tick, so the guard continues from that tick.
                var shown = Reveal(title, edit, key, row, token, input);
                if (shown.Reason is not null)
                    return new(null, shown.Reason);
                (row, input) = (shown.Row!, shown.Input);
            }
            if (!row.Param.Enabled)
                return new(null, "fx_param_disabled");

            ReadResult result = op switch
            {
                null => DragFxSlider(row, title, processId, edit, input),
                "reset" => ResetFxSlider(row, processId, edit, input),
                "toggle" => ToggleFxCheckBox(row, edit, input),
                _ => StepFxOption(row, op == "next" ? 1 : -1, edit, processId, input),
            };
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

    private static (FxRow? Row, string? Reason) PickRow(List<FxRow> rows, string key)
    {
        var matches = rows.Where(r => r.Param.Key == key).ToList();
        return matches.Count switch
        {
            0 => (null, "fx_param_missing"),
            > 1 => (null, "fx_param_ambiguous"),
            _ => (matches[0], null),
        };
    }

    private static (FxRow? Row, uint Input, string? Reason) Reveal(string title, HdrEdit edit, string key, FxRow row,
        long token, uint expectedInput)
    {
        if (HdrPointer.LastInputTick() != expectedInput)
            return (null, 0, "fx_target_changed");
        if (row.Param.Collapsed)
        {
            if (row.Expander is null || !row.Expander.TryGetClickablePoint(out var point)
                || !HdrPointer.Click(point, edit.Window, edit.Deadline, expectedInput: expectedInput))
                return (null, 0, "fx_param_hidden");
            expectedInput = HdrPointer.LastInputTick();
        }
        else if (row.Widget.TryGetCurrentPattern(ScrollItemPattern.Pattern, out object scroll)
                 && scroll is ScrollItemPattern item)
        {
            item.ScrollIntoView();
        }
        else
        {
            return (null, 0, "fx_param_offscreen");
        }

        // Qt lays the opened drawer out on its next paint: poll briefly until the row is on screen.
        while (DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() < edit.Deadline - 120)
        {
            Thread.Sleep(25);
            var again = FindFxRows(title, edit.Window, expectedInput, key);
            if (again.Reason is not null)
                return (null, 0, again.Reason);
            if (again.Snapshot!.Token != token || !again.Snapshot.Enabled)
                return (null, 0, "fx_target_changed");
            var picked = PickRow(again.Rows!, key);
            if (picked.Reason is not null)
                return (null, 0, picked.Reason);
            if (picked.Row!.Param.Kind != row.Param.Kind || picked.Row.Param.Keyed)
                return (null, 0, "fx_target_changed");
            if (picked.Row.Param.Visible)
                return (picked.Row, expectedInput, null);
        }
        return (null, 0, row.Param.Collapsed ? "fx_param_hidden" : "fx_param_offscreen");
    }

    private static ReadResult DragFxSlider(FxRow row, string title, int processId, HdrEdit edit, uint input)
    {
        uint sentTick = unchecked((uint)Environment.TickCount);
        if (sentTick == 0 || sentTick == input)
            return new(null, "fx_target_changed");
        var slider = TreeWalker.RawViewWalker.GetParent(row.Target) ?? row.Target;
        return ChangeVisibleValue(slider, title, processId, edit, "ofx_value", null, null, input, sentTick);
    }

    private static ReadResult ResetFxSlider(FxRow row, int processId, HdrEdit edit, uint input)
    {
        // The row's own reset button; a single click, then read back.
        if (row.Reset is null || !row.Reset.TryGetClickablePoint(out var point)
            || !HdrPointer.Click(point, edit.Window, edit.Deadline, expectedInput: input))
            return new(null, "hdr_read_only");
        Thread.Sleep(40);
        var slider = TreeWalker.RawViewWalker.GetParent(row.Target) ?? row.Target;
        return ReadBlackOffsetValue(slider, FindNumericChild(slider, processId), "ofx_value");
    }

    private static ReadResult ToggleFxCheckBox(FxRow row, HdrEdit edit, uint input)
    {
        // Live 21.0.4.5: TogglePattern.Toggle changes the box but not the image, so click it.
        if (ReadCheckState(row.Target) is not bool before)
            return new(null, "fx_param_disabled");
        if (!row.Target.TryGetClickablePoint(out var point) || !HdrPointer.Click(point, edit.Window, edit.Deadline, expectedInput: input))
            return new(null, "hdr_read_only");
        for (int i = 0; i <= 8; i++)
        {
            if (i > 0)
                Thread.Sleep(15);
            if (ReadCheckState(row.Target) is bool after && after != before)
                return new(new Dictionary<string, decimal> { ["ofx_value"] = after ? 1 : 0 });
        }
        return new(null, "hdr_no_change");
    }

    private static ReadResult StepFxOption(FxRow row, int step, HdrEdit edit, int processId, uint input)
    {
        // Live 21.0.4.5: selection patterns don't apply, so open the list and click the neighbour.
        string current = OptionText(row.Target);
        var before = PopupLists(processId, edit.Window);
        if (!row.Target.TryGetClickablePoint(out var point) || !HdrPointer.Click(point, edit.Window, edit.Deadline, expectedInput: input))
            return new(null, "hdr_read_only");
        uint opened = HdrPointer.LastInputTick();
        List<AutomationElement> items = [];
        while (items.Count == 0 && DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() < edit.Deadline - 80)
        {
            Thread.Sleep(20);
            items = PopupLists(processId, edit.Window).Where(list => !before.Any(old => Automation.Compare(old, list)))
                .SelectMany(list => list.FindAll(TreeScope.Descendants, new PropertyCondition(
                    AutomationElement.ControlTypeProperty, ControlType.ListItem)).Cast<AutomationElement>())
                .Where(item => item.Current.ProcessId == processId).ToList();
        }
        if (items.Count == 0)
            return new(null, "fx_option_open");

        int selected = items.FindIndex(item => item.TryGetCurrentPattern(SelectionItemPattern.Pattern, out object p)
            && p is SelectionItemPattern s && s.Current.IsSelected);
        if (selected < 0)
            selected = items.FindIndex(item => (item.Current.Name ?? "").Trim() == current);
        int wanted = selected < 0 ? -1 : selected + step;
        // The list can be virtualised (colour spaces stop at 27 items), so only a realised, on-screen
        // neighbour is clicked. Otherwise the current item is clicked, which closes the list unchanged.
        bool moves = wanted >= 0 && wanted < items.Count && IsVisible(items[wanted]);
        var target = moves ? items[wanted] : selected >= 0 && IsVisible(items[selected]) ? items[selected] : null;
        if (target is null || !target.TryGetClickablePoint(out var itemPoint)
            || !HdrPointer.Click(itemPoint, edit.Window, edit.Deadline, ownedMenu: true, expectedInput: opened))
        {
            // Best effort: a second click on the combo closes the list. It refuses if the list covers it.
            HdrPointer.Click(point, edit.Window, edit.Deadline, expectedInput: opened);
            return new(null, "fx_option_open");
        }
        if (!moves)
            return new(null, "fx_option_end");
        Thread.Sleep(30);
        return new(new Dictionary<string, decimal> { ["ofx_value"] = wanted });
    }

    // Lists in the process's other top-level windows (a dropdown's popup), not the huge main window.
    private static List<AutomationElement> PopupLists(int processId, IntPtr main) =>
        AutomationElement.RootElement.FindAll(TreeScope.Children, new PropertyCondition(
                AutomationElement.ProcessIdProperty, processId)).Cast<AutomationElement>()
            .Where(window => (long)window.Current.NativeWindowHandle != main.ToInt64())
            .SelectMany(window => window.FindAll(TreeScope.Subtree, new AndCondition(Onscreen,
                new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.List))).Cast<AutomationElement>())
            .ToList();

    private static bool? ReadCheckState(AutomationElement box)
    {
        if (!box.TryGetCurrentPattern(TogglePattern.Pattern, out object p) || p is not TogglePattern t)
            return null;
        return t.Current.ToggleState switch
        {
            ToggleState.On => true,
            ToggleState.Off => false,
            _ => null
        };
    }

    private static bool IsOn(AutomationElement box) => ReadCheckState(box) == true;

    private static string OptionText(AutomationElement combo)
    {
        if (combo.TryGetCurrentPattern(ValuePattern.Pattern, out object p) && p is ValuePattern value
            && !string.IsNullOrWhiteSpace(value.Current.Value))
            return value.Current.Value.Trim();
        if (!string.IsNullOrWhiteSpace(combo.Current.Name))
            return combo.Current.Name.Trim();
        var text = combo.FindFirst(TreeScope.Descendants,
            new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Text));
        return text?.Current.Name?.Trim() ?? "";
    }

    private static (FxSnapshot? Snapshot, List<FxRow>? Rows, string? Reason) FindFxRows(
        string title, IntPtr bound = default, uint expectedInput = 0, string? requestedKey = null)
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
        bool enabled = state is not null && IsOn(state);

        var rows = new List<FxRow>();
        Walk(pane, "", null, false, rows, processId, 0, requestedKey);
        var ids = new[] { pane.GetRuntimeId(), header.GetRuntimeId() };
        if (ids.Any(id => id is null || id.Length == 0))
            return (null, null, "fx_unavailable");
        // Only the row keys go into the identity: opening a group or changing a value keeps the binding.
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
    private static void Walk(AutomationElement parent, string group, AutomationElement? expander, bool collapsed,
        List<FxRow> rows, int processId, int depth, string? requestedKey)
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
                if (ReadDoubleRow(child, previous, group, expander, collapsed, processId, requestedKey) is { } row)
                    rows.Add(row);
            }
            else if (cls.EndsWith("UiOFXPluginParamBooleanWidget", StringComparison.Ordinal))
            {
                if (ReadChoiceRow(child, previous, group, expander, collapsed, processId, FxToggle) is { } row)
                    rows.Add(row);
            }
            else if (cls.EndsWith("UiOFXPluginParamOptionWidget", StringComparison.Ordinal)
                     || cls.EndsWith("UiOFXPluginParamChoiceWidget", StringComparison.Ordinal))
            {
                if (ReadChoiceRow(child, previous, group, expander, collapsed, processId, FxOption) is { } row)
                    rows.Add(row);
            }
            else if (cls.Contains("UiOFXPluginParam", StringComparison.Ordinal))
            {
                // Colour pickers, push buttons and button rows are not driven from knobs.
            }
            else if (cls.EndsWith("UiDrawerWidgetItemContainer", StringComparison.Ordinal))
            {
                var bounds = child.Current.BoundingRectangle;
                var next = walker.GetNextSibling(child);
                var heading = GroupTitle(next);
                var headerFrame = heading is not null ? next : previous;
                heading ??= GroupTitle(previous);
                bool closed = bounds.IsEmpty || bounds.Width < 1 || bounds.Height < 1;
                Walk(child, heading ?? group, closed && heading is not null ? GroupButton(headerFrame) ?? expander : expander,
                    collapsed || closed, rows, processId, depth + 1, requestedKey);
            }
            else
            {
                Walk(child, group, expander, collapsed, rows, processId, depth + 1, requestedKey);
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

    // The header's disclosure control. Only a plain button counts: a group header can also carry an
    // enable check box (Glow's Secondary Glow), and clicking that would change the grade.
    private static AutomationElement? GroupButton(AutomationElement? frame)
    {
        if (frame is null)
            return null;
        var buttons = frame.FindAll(TreeScope.Children,
            new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Button));
        return buttons.Count == 1 ? buttons[0] : null;
    }

    private static string RowLabel(AutomationElement? labelElement, AutomationElement? fallback)
    {
        string label = "";
        // The previous sibling is the row's label, unless it is another parameter's widget.
        if (labelElement is not null
            && !(labelElement.Current.ClassName ?? "").Contains("UiOFXPluginParam", StringComparison.Ordinal))
        {
            label = labelElement.Current.Name?.Trim() ?? "";
            if (label.Length == 0)
            {
                // A label frame: its single text child.
                var texts = labelElement.FindAll(TreeScope.Children,
                    new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Text));
                if (texts.Count == 1)
                    label = texts[0].Current.Name?.Trim() ?? "";
            }
        }
        if (label.Length == 0 && fallback is not null)
            label = fallback.Current.Name?.Trim() ?? "";
        return label;
    }

    private static FxRow? ReadChoiceRow(AutomationElement widget, AutomationElement? labelElement, string group,
        AutomationElement? expander, bool collapsed, int processId, string kind)
    {
        var type = kind == FxToggle ? ControlType.CheckBox : ControlType.ComboBox;
        var choices = new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.CheckBox);
        Condition filter = kind == FxToggle ? choices : new OrCondition(choices,
            new PropertyCondition(AutomationElement.ControlTypeProperty, type));
        var controls = new List<AutomationElement>();
        bool keyed = false;
        foreach (AutomationElement child in widget.FindAll(TreeScope.Descendants, filter))
        {
            if (child.Current.ProcessId != processId)
                continue;
            if (InsideKeyframes(child, widget))
                keyed |= child.Current.ControlType == ControlType.CheckBox && ReadCheckState(child) != false;
            else if (child.Current.ControlType == type)
                controls.Add(child);
        }
        if (controls.Count != 1)
            return null;
        var control = controls[0];
        string label = RowLabel(labelElement, control);
        if (label.Length == 0)
            return null;
        bool? state = kind == FxToggle ? ReadCheckState(control) : false;
        decimal value = state == true ? 1 : 0;
        string text = kind == FxOption ? OptionText(control) : "";
        string key = group.Length == 0 ? label : group + "/" + label;
        return new(new FxParam(key, group, label, kind, value, text, !collapsed && IsVisible(control), collapsed,
            keyed, state.HasValue && control.Current.IsEnabled), widget, control, null, collapsed ? expander : null);
    }

    // A row's keyframe controls include a check box of their own (on = animated).
    private static bool InsideKeyframes(AutomationElement element, AutomationElement stop)
    {
        var walker = TreeWalker.RawViewWalker;
        for (var parent = walker.GetParent(element); parent is not null && !Automation.Compare(parent, stop);
             parent = walker.GetParent(parent))
            if ((parent.Current.ClassName ?? "").EndsWith("UiKeyframeWidgetContainer", StringComparison.Ordinal))
                return true;
        return false;
    }

    private static FxRow? ReadDoubleRow(AutomationElement widget, AutomationElement? labelElement, string group,
        AutomationElement? expander, bool collapsed, int processId, string? requestedKey)
    {
        string label = RowLabel(labelElement, null);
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

        // Rebuild the complete identity on every write. Only the addressed row needs the expensive
        // keyframe and reset queries. Identity-only rows must never be treated as writable.
        string key = group.Length == 0 ? label : group + "/" + label;
        if (requestedKey is not null && key != requestedKey)
            return new(new FxParam(key, group, label, FxSlider, value, "", false, collapsed, true, false),
                widget, number, null, null);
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
                keyed |= boxes.Cast<AutomationElement>().Any(IsOn);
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
        return new(new FxParam(key, group, label, FxSlider, value, "", !collapsed && IsVisible(number), collapsed,
            keyed, slider.Current.IsEnabled), widget, number, reset, collapsed ? expander : null);
    }
}
