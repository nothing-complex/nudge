using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Automation;

namespace ResolveOffsetFeedback;

internal readonly record struct OffsetValues(decimal Red, decimal Green, decimal Blue);
internal readonly record struct HdrEdit(IntPtr Window, long Deadline, decimal? Delta);

internal sealed record ReadResult(IReadOnlyDictionary<string, decimal>? Values, string? Reason = null);

internal static partial class OffsetReader
{
    private const string PrimaryStackPath = ".UiPrimaryWidgetContainer.BorderFrame.frameTabWidgetBorder." +
        "stackedWidget.colorWheelsTab.colorWheelsMainContainer.colorWheelsSplitter.colorWheelsStackedWidget.";
    private const string ColorWheelPath = PrimaryStackPath + "threeWayColorWidget";
    private const string ColorBarPath = PrimaryStackPath + "primaryWidget";
    private const string BlackOffsetPath = "UiMainWindow.bigBossWidget.widgetStack_Panel.WStackPage_Color."
        + "m_pColorPanel.frameVerticalContainer.frameColorBottom.frameColorBottomToolsContainer.m_pFrameBottomMain."
        + "UiPrimaryWidgetContainer.BorderFrame.frameTabWidgetBorder.stackedWidget.colorHDRTab.frameWidgetContainer."
        + "stackedWidget.stackedColorWheelsWidgetContainer.colorWheelsWidget.frameBottomToolbar."
        + "frameBlackOffsetSliderContainer.sliderBlackOffset";
    private const string HdrButtonPath = "UiMainWindow.bigBossWidget.widgetStack_Panel.WStackPage_Color."
        + "m_pColorPanel.frameVerticalContainer.frameColorBottom.frameColorBottomToolbar."
        + "frameColorBottomToolbarButtons.btnHdr";

    private static readonly PropertyCondition Onscreen = new(AutomationElement.IsOffscreenProperty, false);
    private static readonly Condition CustomElements = new AndCondition(Onscreen,
        new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Custom));
    private static readonly Condition Groups = new AndCondition(Onscreen,
        new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Group));
    private static readonly Condition TextElements = new AndCondition(Onscreen,
        new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Text));

    // Qt exposes the current decimal in a direct Text child of each control.
    // These IDs are shared by the two supported Primaries panes.
    private static readonly IReadOnlyDictionary<string, string> CommonFields = new Dictionary<string, string>
    {
        ["contrastSlider"] = "contrast",
        ["pivotSlider"] = "pivot",
        ["satSlider"] = "saturation",
        ["hueSlider"] = "hue",
        ["lumSlider"] = "luma_mix",
        ["highSlider"] = "highlights",
        ["shadowSlider"] = "shadows",
        ["colBoostSlider"] = "color_boost",
        ["kelvinSlider"] = "temperature",
        ["midSlider"] = "mid_detail",
        ["tintSlider"] = "tint",
    };

    private static readonly IReadOnlyDictionary<string, string> ColorWheelFields = new Dictionary<string, string>
    {
        ["liftYLabelSlider"] = "lift_y",
        ["liftRLabelSlider"] = "lift_r",
        ["liftGLabelSlider"] = "lift_g",
        ["liftBLabelSlider"] = "lift_b",
        ["gammaYLabelSlider"] = "gamma_y",
        ["gammaRLabelSlider"] = "gamma_r",
        ["gammaGLabelSlider"] = "gamma_g",
        ["gammaBLabelSlider"] = "gamma_b",
        ["gainYLabelSlider"] = "gain_y",
        ["gainRLabelSlider"] = "gain_r",
        ["gainGLabelSlider"] = "gain_g",
        ["gainBLabelSlider"] = "gain_b",
        ["offsetRLabelSlider"] = "offset_r",
        ["offsetGLabelSlider"] = "offset_g",
        ["offsetBLabelSlider"] = "offset_b",
    };

    private static readonly IReadOnlyDictionary<string, string> ColorBarFields = new Dictionary<string, string>
    {
        ["labelBlackLuminanceSlider"] = "lift_y",
        ["labelBlackRedSlider"] = "lift_r",
        ["labelBlackGreenSlider"] = "lift_g",
        ["labelBlackBlueSlider"] = "lift_b",
        ["labelGammaLuminanceSlider"] = "gamma_y",
        ["labelGammaRedSlider"] = "gamma_r",
        ["labelGammaGreenSlider"] = "gamma_g",
        ["labelGammaBlueSlider"] = "gamma_b",
        ["labelGainLuminanceSlider"] = "gain_y",
        ["labelGainRedSlider"] = "gain_r",
        ["labelGainGreenSlider"] = "gain_g",
        ["labelGainBlueSlider"] = "gain_b",
        ["labelOffsetRedSlider"] = "offset_r",
        ["labelOffsetGreenSlider"] = "offset_g",
        ["labelOffsetBlueSlider"] = "offset_b",
    };

    internal static ReadResult Read(string expectedTitle, bool controls, IReadOnlySet<string>? fields)
    {
        try
        {
            IntPtr windowHandle = GetForegroundWindow();
            if (!MatchesForegroundWindow(windowHandle, expectedTitle, out int processId))
                return new(null, "wrong_foreground_window");

            using var process = Process.GetProcessById(processId);
            if (!process.ProcessName.Equals("Resolve", StringComparison.OrdinalIgnoreCase))
                return new(null, "wrong_foreground_window");

            AutomationElement window = AutomationElement.FromHandle(windowHandle);
            if (window.Current.ProcessId != processId)
                return new(null, "wrong_foreground_window");

            ReadResult result = controls ? ReadControls(window, processId, fields) : ReadOffset(window, processId);
            if (result.Values is not null &&
                (!MatchesForegroundWindow(windowHandle, expectedTitle, out int currentProcessId) ||
                 currentProcessId != processId))
                return new(null, "wrong_foreground_window");

            return result;
        }
        catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException
            or ArgumentException or Win32Exception or UnauthorizedAccessException)
        {
            return new(null, "automation_unavailable");
        }
    }

    internal static ReadResult OpenHdrWheels(string title, IntPtr handle, long deadline)
    {
        try
        {
            if (!MatchesForegroundWindow(handle, title, out int processId))
                return new(null, "wrong_foreground_window");
            using var process = Process.GetProcessById(processId);
            if (!process.ProcessName.Equals("Resolve", StringComparison.OrdinalIgnoreCase))
                return new(null, "wrong_foreground_window");

            var window = AutomationElement.FromHandle(handle);
            var button = FindExact(window, HdrButtonPath, "btnHdr", processId);
            if (button is null || !button.Current.IsEnabled)
                return new(null, "hdr_button_unavailable");

            bool Current() => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() < deadline
                && MatchesForegroundWindow(handle, title, out int pid) && pid == processId;

            if (!Current())
                return new(null, "hdr_expired");
            if (FindExact(window, BlackOffsetPath, "sliderBlackOffset", processId) is not null && Current())
                return HdrOpened();
            // Qt's TogglePattern can set a checked state without opening the palette.
            if (!TryClick(button, handle, deadline, Current))
                return new(null, "hdr_button_unavailable");

            while (Current())
            {
                if (FindExact(window, BlackOffsetPath, "sliderBlackOffset", processId) is not null && Current())
                    return HdrOpened();
                Thread.Sleep(12);
            }
            return new(null, "hdr_not_confirmed");
        }
        catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException
            or ArgumentException or Win32Exception or UnauthorizedAccessException or OverflowException)
        {
            return new(null, "automation_unavailable");
        }
    }

    private static ReadResult HdrOpened() => new(new Dictionary<string, decimal> { ["hdr_wheels"] = 1 });

    private static AutomationElement? FindExact(AutomationElement window, string path, string id, int processId) =>
        FindUnique(window.FindAll(TreeScope.Descendants, new AndCondition(Onscreen,
            new PropertyCondition(AutomationElement.AutomationIdProperty, path))), id, processId);

    private static bool TryClick(AutomationElement button, IntPtr handle, long deadline, Func<bool> current,
        bool ownedMenu = false)
    {
        if (!button.TryGetClickablePoint(out var point))
        {
            var bounds = button.Current.BoundingRectangle;
            if (bounds.IsEmpty)
                return false;
            point = new(bounds.X + bounds.Width / 2, bounds.Y + bounds.Height / 2);
        }
        var hit = AutomationElement.FromPoint(point);
        for (int level = 0; level < 8 && hit is not null; level++, hit = TreeWalker.RawViewWalker.GetParent(hit))
        {
            if (Automation.Compare(hit, button))
                return button.Current.IsEnabled && IsVisible(button)
                    && current() && HdrPointer.Click(point, handle, deadline, ownedMenu);
        }
        return false;
    }

    // Kept by the running helper between Black Offset turns, like the RGB controls.
    private static (IntPtr Window, AutomationElement Slider)? BlackOffsetCache;

    internal static ReadResult ReadBlackOffset(string title, HdrEdit? edit = null)
    {
        try
        {
            IntPtr handle = GetForegroundWindow();
            if ((edit is { } request && request.Window != handle)
                || !MatchesForegroundWindow(handle, title, out int processId))
                return new(null, "wrong_foreground_window");

            using var process = Process.GetProcessById(processId);
            if (!process.ProcessName.Equals("Resolve", StringComparison.OrdinalIgnoreCase))
                return new(null, "wrong_foreground_window");

            AutomationElement? slider = null;
            if (edit is not null && BlackOffsetCache is { } cached && cached.Window == handle
                && StillShown(cached.Slider, processId))
                slider = cached.Slider;
            else
            {
                BlackOffsetCache = null;
                AutomationElement window = AutomationElement.FromHandle(handle);
                if (window.Current.ProcessId != processId)
                    return new(null, "wrong_foreground_window");
                AutomationElementCollection exact = window.FindAll(TreeScope.Descendants, new AndCondition(Onscreen,
                    new PropertyCondition(AutomationElement.AutomationIdProperty, BlackOffsetPath)));
                slider = FindUnique(exact.Count > 0 ? exact :
                    window.FindAll(TreeScope.Descendants, CustomElements), "sliderBlackOffset", processId);
                if (edit is not null && slider is not null)
                    BlackOffsetCache = (handle, slider);
            }
            if (slider is null || !slider.Current.IsEnabled)
                return new(null, "hdr_unavailable");
            if (edit is not null && slider.FindFirst(TreeScope.Children, new AndCondition(Onscreen,
                    new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Edit))) is not null)
                return new(null, "hdr_editing");

            AutomationElement? number = FindNumericChild(slider, processId);
            ReadResult baseline = ReadBlackOffsetValue(slider, number);
            if (edit is not { } change || baseline.Values is null)
                return baseline;
            decimal before = baseline.Values["hdr_black_offset"];
            if (change.Delta is null && before == 0)
                return baseline;
            if (!CanChangeBlackOffset(slider, title, processId, change))
                return new(null, "hdr_expired");

            if (slider.TryGetCurrentPattern(RangeValuePattern.Pattern, out object rangeObject)
                && rangeObject is RangeValuePattern range && !range.Current.IsReadOnly)
            {
                var current = range.Current;
                double requested = change.Delta is decimal delta ? current.Value + (double)delta : 0;
                double value = Math.Clamp(requested, current.Minimum, current.Maximum);
                if (!double.IsFinite(value) || !CanChangeBlackOffset(slider, title, processId, change))
                    return new(null, "hdr_unavailable");
                range.SetValue(value);
            }
            else if (slider.TryGetCurrentPattern(ValuePattern.Pattern, out object valueObject)
                     && valueObject is ValuePattern valuePattern && !valuePattern.Current.IsReadOnly
                     && TryParseValue(valuePattern.Current.Value, out decimal current))
            {
                decimal value = change.Delta is decimal delta ? current + delta : 0;
                if (!CanChangeBlackOffset(slider, title, processId, change))
                    return new(null, "hdr_unavailable");
                valuePattern.SetValue(value.ToString(CultureInfo.InvariantCulture));
            }
            else
            {
                // Double-clicking the number edits its text. Double-clicking the label resets it.
                AutomationElement? target = number;
                if (change.Delta is null)
                {
                    AutomationElement? parent = TreeWalker.RawViewWalker.GetParent(slider);
                    target = parent is null ? null : FindUnique(parent.FindAll(TreeScope.Children, TextElements),
                        "lblBlackOffset", processId);
                }
                if (target is null || !CanChangeBlackOffset(slider, title, processId, change)
                    || !HdrPointer.Adjust(target.Current.BoundingRectangle, change))
                    return new(null, "hdr_read_only");
            }

            long confirmBy = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() + 100;
            do
            {
                if (!MatchesForegroundWindow(handle, title, out int confirmedId) || confirmedId != processId
                    || !IsVisible(slider))
                    return new(null, "hdr_unavailable");
                ReadResult observed = ReadBlackOffsetValue(slider, FindNumericChild(slider, processId));
                if (observed.Values is { } values && (change.Delta is null
                    ? values["hdr_black_offset"] == 0 : values["hdr_black_offset"] != before))
                    return observed;
                Thread.Sleep(10);
            } while (DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() < confirmBy);
            return new(null, "hdr_no_change");
        }
        catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException
            or ArgumentException or Win32Exception or UnauthorizedAccessException or OverflowException)
        {
            BlackOffsetCache = null;
            return new(null, "automation_unavailable");
        }
    }

    private static bool CanChangeBlackOffset(AutomationElement slider, string title, int processId, HdrEdit edit) =>
        slider.Current.IsEnabled && IsVisible(slider) && slider.Current.ProcessId == processId
        && MatchesForegroundWindow(edit.Window, title, out int currentProcessId) && currentProcessId == processId
        && DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() < edit.Deadline;

    private static ReadResult ReadBlackOffsetValue(AutomationElement slider, AutomationElement? text,
        string field = "hdr_black_offset")
    {
        decimal value;
        if (text is not null && TryReadValue(text, out value))
        {
            // Prefer the exact decimal displayed by Resolve.
        }
        else if (slider.TryGetCurrentPattern(RangeValuePattern.Pattern, out object rangeObject)
                 && rangeObject is RangeValuePattern range && double.IsFinite(range.Current.Value))
            value = (decimal)range.Current.Value;
        else if (!slider.TryGetCurrentPattern(ValuePattern.Pattern, out object valueObject)
                 || valueObject is not ValuePattern valuePattern || !TryParseValue(valuePattern.Current.Value, out value))
            return new(null, "hdr_value_unavailable");
        return new(new Dictionary<string, decimal> { [field] = value });
    }

    private static ReadResult ReadOffset(AutomationElement window, int processId, IReadOnlySet<string>? fields = null)
    {
        AutomationElement? group = FindUnique(window.FindAll(TreeScope.Descendants, CustomElements),
            "groupBoxOffset", processId);
        if (group is null)
            return new(null, "offset_group_unavailable");

        AutomationElementCollection controls = group.FindAll(TreeScope.Descendants, Onscreen);
        AutomationElement? red = FindNumericChild(FindUnique(controls, "offsetRLabelSlider", processId), processId);
        AutomationElement? green = FindNumericChild(FindUnique(controls, "offsetGLabelSlider", processId), processId);
        AutomationElement? blue = FindNumericChild(FindUnique(controls, "offsetBLabelSlider", processId), processId);
        if (red is null || green is null || blue is null)
            return new(null, "offset_channels_unavailable");

        if (!TryReadValues(red, green, blue, out OffsetValues values) ||
            !TryReadValues(red, green, blue, out OffsetValues confirm) || values != confirm ||
            !IsVisible(group))
            return new(null, "offset_changed_during_read");

        var channels = new Dictionary<string, decimal>
        {
            ["offset_r"] = values.Red,
            ["offset_g"] = values.Green,
            ["offset_b"] = values.Blue,
        };
        return new(fields is null ? channels : channels.Where(pair => fields.Contains(pair.Key))
            .ToDictionary(pair => pair.Key, pair => pair.Value));
    }

    private static ReadResult ReadControls(AutomationElement window, int processId, IReadOnlySet<string>? fields)
    {
        AutomationElement? group = null;
        IReadOnlyDictionary<string, string>? channelFields = null;
        foreach (AutomationElement candidate in window.FindAll(TreeScope.Descendants, Groups))
        {
            var properties = candidate.Current;
            string id = properties.AutomationId;
            var candidateFields = id.EndsWith(ColorWheelPath, StringComparison.Ordinal) ? ColorWheelFields :
                id.EndsWith(ColorBarPath, StringComparison.Ordinal) ? ColorBarFields : null;
            if (candidateFields is null || properties.ProcessId != processId || !IsVisible(candidate))
                continue;
            if (group is not null)
                return new(null, "primary_pane_ambiguous");
            group = candidate;
            channelFields = candidateFields;
        }
        if (group is null || channelFields is null)
        {
            // Preserve Offset readback in other palettes if Resolve exposes the same controls there.
            return fields is null || fields.Contains("offset_r") || fields.Contains("offset_g") ||
                fields.Contains("offset_b")
                ? ReadOffset(window, processId, fields)
                : new(null, "primary_wheels_unavailable");
        }

        var controls = new Dictionary<string, AutomationElement?>();
        foreach (AutomationElement control in group.FindAll(TreeScope.Descendants, CustomElements))
        {
            var properties = control.Current;
            string id = properties.AutomationId;
            string terminalId = id[(id.LastIndexOf('.') + 1)..];
            if ((!CommonFields.TryGetValue(terminalId, out string? key)
                    && !channelFields.TryGetValue(terminalId, out key)) ||
                (fields is not null && !fields.Contains(key)) || properties.ProcessId != processId || !IsVisible(control))
                continue;
            if (!controls.TryAdd(key, control))
                controls[key] = null;
        }

        var samples = new Dictionary<string, (AutomationElement Text, decimal Value)>();
        foreach (var (key, control) in controls)
        {
            AutomationElement? text = FindNumericChild(control, processId);
            if (text is not null && TryReadValue(text, out decimal value))
                samples[key] = (text, value);
        }

        var values = new Dictionary<string, decimal>();
        foreach (var (key, sample) in samples)
        {
            if (TryReadValue(sample.Text, out decimal confirm) && confirm == sample.Value)
                values[key] = confirm;
        }
        return values.Count > 0 && IsVisible(group) ? new(values) : new(null, "controls_unavailable");
    }

    private static AutomationElement? FindUnique(AutomationElementCollection elements, string id, int processId)
    {
        AutomationElement? match = null;
        foreach (AutomationElement element in elements)
        {
            if (!HasTerminalId(element.Current.AutomationId, id) || element.Current.ProcessId != processId ||
                !IsVisible(element))
                continue;
            if (match is not null)
                return null;
            match = element;
        }
        return match;
    }

    private static AutomationElement? FindNumericChild(AutomationElement? control, int processId)
    {
        if (control is null)
            return null;

        AutomationElement? match = null;
        foreach (AutomationElement child in control.FindAll(TreeScope.Children, TextElements))
        {
            if (child.Current.ProcessId != processId || !TryReadValue(child, out _))
                continue;
            if (match is not null)
                return null;
            match = child;
        }
        return match;
    }

    private static bool HasTerminalId(string path, string id)
    {
        ReadOnlySpan<char> terminal = path.AsSpan(path.LastIndexOf('.') + 1);
        return terminal.Equals(id, StringComparison.Ordinal);
    }

    private static bool TryReadValues(AutomationElement red, AutomationElement green, AutomationElement blue,
        out OffsetValues values)
    {
        values = default;
        if (!TryReadValue(red, out decimal r) || !TryReadValue(green, out decimal g) ||
            !TryReadValue(blue, out decimal b))
            return false;

        values = new OffsetValues(r, g, b);
        return true;
    }

    private static bool TryReadValue(AutomationElement text, out decimal value)
    {
        value = default;
        return IsVisible(text) && TryParseValue(text.Current.Name, out value);
    }

    private static bool TryParseValue(string text, out decimal value) =>
        decimal.TryParse(text.AsSpan().Trim(), NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint,
            CultureInfo.InvariantCulture, out value);

    private static bool IsVisible(AutomationElement element)
    {
        AutomationElement.AutomationElementInformation properties = element.Current;
        if (properties.IsOffscreen)
            return false;

        System.Windows.Rect bounds = properties.BoundingRectangle;
        return !bounds.IsEmpty && bounds.Width > 0 && bounds.Height > 0;
    }

    private static bool MatchesForegroundWindow(IntPtr handle, string expectedTitle, out int processId)
    {
        processId = 0;
        if (handle == IntPtr.Zero || GetForegroundWindow() != handle ||
            GetWindowThreadProcessId(handle, out processId) == 0 || processId == 0)
            return false;

        int length = GetWindowTextLengthW(handle);
        if (length != expectedTitle.Length)
            return false;

        var caption = new StringBuilder(length + 2);
        int copied = GetWindowTextW(handle, caption, caption.Capacity);
        return copied == length && caption.ToString().Equals(expectedTitle, StringComparison.Ordinal);
    }

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern IntPtr GetForegroundWindow();

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern uint GetWindowThreadProcessId(IntPtr handle, out int processId);

    [DllImport("user32.dll", ExactSpelling = true, CharSet = CharSet.Unicode)]
    private static extern int GetWindowTextLengthW(IntPtr handle);

    [DllImport("user32.dll", ExactSpelling = true, CharSet = CharSet.Unicode)]
    private static extern int GetWindowTextW(IntPtr handle, StringBuilder caption, int maxCount);
}
