using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows.Automation;

namespace ResolveOffsetFeedback;

// Which Color page palettes are showing, read from the toggle state of the palette buttons under the
// viewer (left: Primaries, HDR, RGB Mixer...; right: Curves, Qualifier, Window, Tracker...). With HDR
// showing it also lists the HDR palette's number sliders, so Kb can turn them (fields "hdr:<slider id>").
internal static partial class OffsetReader
{
    private const string PrimaryToolbar = ColorPage + "m_pColorPanel.frameVerticalContainer.frameColorBottom."
        + "frameColorBottomToolbar.frameColorBottomToolbarButtons";
    private const string SecondaryToolbar = ColorPage + "m_pColorPanel.frameVerticalContainer.frameColorBottom."
        + "frameColorBottomToolbar.frameColorBottomToolbarButtons.frameSecondaryToolbar";
    private const string HdrTab = ".colorHDRTab.";

    private static readonly Dictionary<string, (IntPtr Window, AutomationElement Element)> ToolbarCache =
        new(StringComparer.Ordinal);
    private static readonly Dictionary<string, (IntPtr Window, AutomationElement Slider)> HdrSliderCache =
        new(StringComparer.Ordinal);

    internal static ReadResult Palettes(string title, IntPtr handle)
    {
        try
        {
            if (!MatchesForegroundWindow(handle, title, out int processId))
                return new(null, "wrong_foreground_window");
            using (var process = Process.GetProcessById(processId))
                if (!process.ProcessName.Equals("Resolve", StringComparison.OrdinalIgnoreCase))
                    return new(null, "wrong_foreground_window");
            var window = AutomationElement.FromHandle(handle);
            var values = new Dictionary<string, decimal>(StringComparer.Ordinal);
            bool any = false;
            foreach (string path in new[] { PrimaryToolbar, SecondaryToolbar })
            {
                var bar = Toolbar(window, handle, path, processId);
                if (bar is null)
                    continue;
                any = true;
                foreach (AutomationElement button in bar.FindAll(TreeScope.Children, Onscreen))
                {
                    var props = button.Current;
                    if (props.ProcessId != processId || string.IsNullOrEmpty(props.AutomationId))
                        continue;
                    if (button.TryGetCurrentPattern(TogglePattern.Pattern, out object pattern) && pattern is TogglePattern toggle
                        && toggle.Current.ToggleState == ToggleState.On)
                        values["palette:" + props.AutomationId[(props.AutomationId.LastIndexOf('.') + 1)..]] = 1;
                }
            }
            if (!any)
                return new(null, "palettes_unavailable");
            if (values.ContainsKey("palette:btnHdr"))
            {
                int order = 0;
                foreach (string id in HdrSliders(window, handle, processId))
                    values["hdrfield:" + id] = order++;
            }
            else
                HdrSliderCache.Clear();
            values["palettes"] = 1;
            return new(values);
        }
        catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException
            or ArgumentException or Win32Exception or UnauthorizedAccessException or OverflowException)
        {
            ToolbarCache.Clear();
            HdrSliderCache.Clear();
            return new(null, "automation_unavailable");
        }
    }

    private static AutomationElement? Toolbar(AutomationElement window, IntPtr handle, string path, int processId)
    {
        if (ToolbarCache.TryGetValue(path, out var cached) && cached.Window == handle && StillShown(cached.Element, processId))
            return cached.Element;
        ToolbarCache.Remove(path);
        var found = window.FindFirst(TreeScope.Descendants, new AndCondition(Onscreen,
            new PropertyCondition(AutomationElement.AutomationIdProperty, path)));
        if (found is null || found.Current.ProcessId != processId)
            return null;
        ToolbarCache[path] = (handle, found);
        return found;
    }

    // The HDR palette's sliders with a number to drag, left to right then top to bottom.
    private static IEnumerable<string> HdrSliders(AutomationElement window, IntPtr handle, int processId)
    {
        if (HdrSliderCache.Count > 0 && HdrSliderCache.Values.All(entry => entry.Window == handle
                && StillShown(entry.Slider, processId)))
            return Ordered(HdrSliderCache);
        HdrSliderCache.Clear();
        foreach (AutomationElement element in window.FindAll(TreeScope.Descendants, CustomElements))
        {
            var props = element.Current;
            string id = props.AutomationId;
            if (props.ProcessId != processId || !id.Contains(HdrTab, StringComparison.Ordinal))
                continue;
            string terminal = id[(id.LastIndexOf('.') + 1)..];
            if (!terminal.StartsWith("slider", StringComparison.OrdinalIgnoreCase) || HdrSliderCache.ContainsKey(terminal)
                || !IsVisible(element) || FindNumericChild(element, processId) is null)
                continue;
            HdrSliderCache[terminal] = (handle, element);
        }
        return Ordered(HdrSliderCache);
    }

    private static IEnumerable<string> Ordered(Dictionary<string, (IntPtr Window, AutomationElement Slider)> sliders) =>
        sliders.OrderBy(entry => Math.Round(entry.Value.Slider.Current.BoundingRectangle.Y / 8))
               .ThenBy(entry => entry.Value.Slider.Current.BoundingRectangle.X)
               .Select(entry => entry.Key).ToList();

    internal static bool IsHdrField(string field) =>
        field.StartsWith("hdr:slider", StringComparison.Ordinal) && field.Length > 10 && field.Length < 80
        && field.Skip(4).All(char.IsAsciiLetterOrDigit);

    private static AutomationElement? FindHdrSlider(AutomationElement window, IntPtr handle, string field, int processId)
    {
        string id = field[4..];
        if (HdrSliderCache.TryGetValue(id, out var cached) && cached.Window == handle && StillShown(cached.Slider, processId))
            return cached.Slider;
        HdrSliderCache.Clear();
        HdrSliders(window, handle, processId).ToList();
        return HdrSliderCache.TryGetValue(id, out var found) ? found.Slider : null;
    }
}
