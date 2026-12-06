using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows.Automation;

namespace ResolveOffsetFeedback;

internal static partial class OffsetReader
{
    private const string ColorPage = "UiMainWindow.bigBossWidget.widgetStack_Panel.WStackPage_Color.";
    private const string ColorToolbar = ColorPage + "m_pColorPanel.frameVerticalContainer.frameColorBottom."
        + "frameColorBottomToolbar.frameColorBottomToolbarButtons.frameSecondaryToolbar.";
    private const string CirclePath = ColorPage + "m_pColorPanel.frameVerticalContainer.frameColorBottom."
        + "frameColorBottomToolsContainer.m_pFrameBottomSecondary.UiSecWidgetContainer.BorderFrame.frameTabWidgetBorder."
        + "stackedWidget.windowTab.windowWidget.frameWindowContainer.secWindowLeftContainer.frameSecWindowToolbar."
        + "btnAddWindowCircle";
    private const string StopSuffix = ".framePlayerControl.transportWidget";
    private const string TrackerButtons = ColorPage + "m_pColorPanel.frameVerticalContainer.frameColorBottom."
        + "frameColorBottomToolsContainer.m_pFrameBottomSecondary.UiSecWidgetContainer.BorderFrame.frameTabWidgetBorder."
        + "stackedWidget.trackerTab.trackerWidget.frameColorSecTrackerBody.frameColorSecTrackerBodyTopContainer."
        + "frameTransportButtons.";
    private const string EffectsButton = ColorPage + "m_pColorPanel.frameColorTopBar.topBarStackedWidget."
        + "pageSingleScreenMode.frameColorTopBarRightInSSM.btnColorToggleOpenFX";

    internal static ReadResult RunAction(string title, IntPtr handle, long deadline, string action)
    {
        try
        {
            if (!MatchesForegroundWindow(handle, title, out int processId))
                return new(null, "wrong_foreground_window");
            using var process = Process.GetProcessById(processId);
            if (!process.ProcessName.Equals("Resolve", StringComparison.OrdinalIgnoreCase))
                return new(null, "wrong_foreground_window");
            var window = AutomationElement.FromHandle(handle);
            bool Current() => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() < deadline
                && MatchesForegroundWindow(handle, title, out int pid) && pid == processId;

            var target = action switch
            {
                "circle-window" => FindCircleButton(window, handle, deadline, processId, Current),
                "tracker" => FindExact(window, ColorToolbar + "btnTracker", "btnTracker", processId),
                "effects" => FindExact(window, EffectsButton, "btnColorToggleOpenFX", processId),
                "track-backward" => FindTrackerAction(window, processId, "btnColorSecTrackerAnalyseRewind"),
                "track-stop" => FindTrackerAction(window, processId, "btnColorSecTrackerAnalyseStop"),
                "track-forward" => FindTrackerAction(window, processId, "btnColorSecTrackerAnalyseForward"),
                "primaries" => FindExact(window, ColorPage + "m_pColorPanel.frameVerticalContainer.frameColorBottom."
                    + "frameColorBottomToolbar.frameColorBottomToolbarButtons.btnColorWheels", "btnColorWheels", processId),
                "stop" => FindStop(window, processId),
                _ => null
            };
            if (!Current())
                return new(null, "action_unavailable");
            if (target is null)
                return action == "stop" ? StopThroughPlaybackMenu(window, handle, deadline, processId, Current)
                    : new(null, "action_unavailable");
            if (action is "tracker" or "primaries" or "effects" && target.TryGetCurrentPattern(TogglePattern.Pattern, out object pattern)
                && pattern is TogglePattern toggle && toggle.Current.ToggleState == ToggleState.On && Current())
                return new(new Dictionary<string, decimal> { ["action"] = 1 });
            if (!TryClick(target, handle, deadline, Current))
                return new(null, "action_unavailable");
            return new(new Dictionary<string, decimal> { ["action"] = 1 });
        }
        catch (Exception ex) when (ex is ElementNotAvailableException or COMException or InvalidOperationException
            or ArgumentException or Win32Exception or UnauthorizedAccessException or OverflowException)
        {
            return new(null, "automation_unavailable");
        }
    }

    private static AutomationElement? FindTrackerAction(AutomationElement window, int processId, string id) =>
        FindExact(window, TrackerButtons + id, id, processId);

    private static AutomationElement? FindStop(AutomationElement window, int processId)
    {
        var type = new OrCondition(new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Button),
                                   new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.CheckBox));
        AutomationElement? match = null;
        foreach (AutomationElement element in window.FindAll(TreeScope.Descendants, new AndCondition(Onscreen, type)))
        {
            var props = element.Current;
            if (props.ProcessId != processId || !props.IsEnabled || !IsVisible(element))
                continue;
            string id = props.AutomationId;
            bool transport = id.EndsWith(".frameTransportButtons.btnTransportStop", StringComparison.Ordinal);
            if (!transport && (props.Name is "Stop" or "Stop Playback" || props.HelpText is "Stop" or "Stop Playback"))
            {
                for (var parent = TreeWalker.RawViewWalker.GetParent(element); parent is not null;
                     parent = TreeWalker.RawViewWalker.GetParent(parent))
                {
                    if (parent.Current.AutomationId.EndsWith(StopSuffix, StringComparison.Ordinal))
                    {
                        transport = parent.Current.AutomationId.Contains(".widgetEditTimelinePlayer.", StringComparison.Ordinal);
                        break;
                    }
                }
            }
            if (!transport)
                continue;
            if (match is not null)
                return null;
            match = element;
        }
        return match;
    }

    private static AutomationElement? FindCircleButton(AutomationElement window, IntPtr handle, long deadline,
        int processId, Func<bool> current)
    {
        var target = FindExact(window, CirclePath, "btnAddWindowCircle", processId);
        if (target is not null)
            return target;
        var toolbar = FindExact(window, ColorToolbar + "btnWindow", "btnWindow", processId);
        if (toolbar is null || !TryClick(toolbar, handle, deadline, current))
            return null;
        while (current())
        {
            target = FindExact(window, CirclePath, "btnAddWindowCircle", processId);
            if (target is not null)
                return target;
            Thread.Sleep(12);
        }
        return null;
    }

    private static ReadResult StopThroughPlaybackMenu(AutomationElement window, IntPtr handle, long deadline,
        int processId, Func<bool> current)
    {
        var playback = FindMenuItem(window, "Playback", processId);
        if (playback is null || TreeWalker.ControlViewWalker.GetParent(playback)?.Current.ControlType != ControlType.MenuBar)
            return new(null, "action_unavailable");
        var stop = FindMenuItem(playback, "Stop", processId);
        bool opened = stop is null;
        if (opened)
        {
            if (!TryClick(playback, handle, deadline, current))
                return new(null, "action_unavailable");
            while (current() && stop is null)
            {
                stop = FindMenuItem(playback, "Stop", processId);
                if (stop is null)
                    Thread.Sleep(12);
            }
        }
        if (stop is not null && current())
        {
            if (TryClick(stop, handle, deadline, current, ownedMenu: true))
                return new(new Dictionary<string, decimal> { ["action"] = 1 });
            if (stop.TryGetCurrentPattern(InvokePattern.Pattern, out object pattern)
                && pattern is InvokePattern invoke && current())
            {
                invoke.Invoke();
                if (opened && current() && FindMenuItem(playback, "Stop", processId) is not null)
                    TryClick(playback, handle, deadline, current);
                return new(new Dictionary<string, decimal> { ["action"] = 1 });
            }
        }
        // Avoid sending a shortcut into a menu that this request may have opened.
        return new(null, "action_uncertain");
    }

    private static AutomationElement? FindMenuItem(AutomationElement parent, string name, int processId)
    {
        var match = parent.FindAll(TreeScope.Descendants, new AndCondition(Onscreen,
            new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.MenuItem),
            new PropertyCondition(AutomationElement.NameProperty, name)));
        return match.Count == 1 && match[0].Current.ProcessId == processId && match[0].Current.IsEnabled
            && IsVisible(match[0]) ? match[0] : null;
    }
}
