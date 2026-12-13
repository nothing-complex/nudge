using System.Globalization;
using System.Text.Json;

namespace ResolveOffsetFeedback;

internal static class Program
{
    private const int DefaultTimeoutMs = 1500;
    private const string Usage = "ResolveOffsetFeedback --window-title <exact title> [--timeout-ms <100-10000>] "
        + "[--controls [--fields <comma-separated keys>] | --probe-black-offset]\n"
        + "ResolveOffsetFeedback --window-title <exact title> --hdr-black-offset <delta|reset> "
        + "--project-handle <handle> --deadline-unix-ms <timestamp>\n"
        + "ResolveOffsetFeedback --window-title <exact title> --open-hdr-wheels "
        + "--project-handle <handle> --deadline-unix-ms <timestamp>";

    [MTAThread]
    private static int Main(string[] args)
    {
        if (args is ["--rgb-worker"])
            return RunRgbWorker();
        if (args is ["--help"])
        {
            Console.WriteLine(Usage);
            return 0;
        }

        Func<ReadResult> read;
        int timeoutMs;
        bool controls;
        if (args is ["--window-title", var hdrTitle, "--hdr-black-offset", var change,
            "--project-handle", var handleText, "--deadline-unix-ms", var deadlineText]
            && !string.IsNullOrWhiteSpace(hdrTitle)
            && long.TryParse(handleText, NumberStyles.None, CultureInfo.InvariantCulture, out long handle)
            && handle > 0
            && long.TryParse(deadlineText, NumberStyles.None, CultureInfo.InvariantCulture, out long deadline)
            && TryParseHdrDelta(change, out decimal? delta))
        {
            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            if (deadline <= now || deadline - now > 500)
                return Unavailable("hdr_expired");
            read = () => OffsetReader.ReadBlackOffset(hdrTitle, new HdrEdit(new IntPtr(handle), deadline, delta));
            controls = true;
            timeoutMs = 500;
        }
        else if (args is ["--window-title", var openTitle, "--open-hdr-wheels",
                     "--project-handle", var openHandleText, "--deadline-unix-ms", var openDeadlineText]
                 && !string.IsNullOrWhiteSpace(openTitle)
                 && long.TryParse(openHandleText, NumberStyles.None, CultureInfo.InvariantCulture, out long openHandle)
                 && openHandle > 0
                 && long.TryParse(openDeadlineText, NumberStyles.None, CultureInfo.InvariantCulture, out long openDeadline))
        {
            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            if (openDeadline <= now || openDeadline - now > 950)
                return Unavailable("hdr_expired");
            read = () => OffsetReader.OpenHdrWheels(openTitle, new IntPtr(openHandle), openDeadline);
            controls = true;
            timeoutMs = 950;
        }
        else if (args is ["--window-title", var actionTitle, "--resolve-action", var action,
                     "--project-handle", var actionHandleText, "--deadline-unix-ms", var actionDeadlineText]
                 && !string.IsNullOrWhiteSpace(actionTitle)
                 && action is "stop" or "tracker" or "track-backward" or "track-stop" or "track-forward"
                    or "circle-window" or "primaries" or "effects"
                 && long.TryParse(actionHandleText, NumberStyles.None, CultureInfo.InvariantCulture, out long actionHandle)
                 && actionHandle > 0
                 && long.TryParse(actionDeadlineText, NumberStyles.None, CultureInfo.InvariantCulture, out long actionDeadline))
        {
            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            if (actionDeadline <= now || actionDeadline - now > 950)
                return Unavailable("action_unavailable");
            read = () => OffsetReader.RunAction(actionTitle, new IntPtr(actionHandle), actionDeadline, action);
            controls = true;
            timeoutMs = 950;
        }
        else if (args is ["--window-title", var rgbTitle, "--adjust-rgb", var field, var rgbChange,
                     "--project-handle", var rgbHandleText, "--deadline-unix-ms", var rgbDeadlineText]
                 && !string.IsNullOrWhiteSpace(rgbTitle) && OffsetReader.IsRgbField(field)
                 && long.TryParse(rgbHandleText, NumberStyles.None, CultureInfo.InvariantCulture, out long rgbHandle)
                 && rgbHandle > 0
                 && long.TryParse(rgbDeadlineText, NumberStyles.None, CultureInfo.InvariantCulture, out long rgbDeadline)
                 && TryParseHdrDelta(rgbChange, out decimal? rgbDelta))
        {
            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            if (rgbDeadline <= now || rgbDeadline - now > 950)
                return Unavailable("hdr_expired");
            read = () => OffsetReader.EditRgb(rgbTitle, field, new HdrEdit(new IntPtr(rgbHandle), rgbDeadline, rgbDelta));
            controls = true;
            timeoutMs = 950;
        }
        else if (args is ["--window-title", var probeTitle, "--probe-black-offset"]
                 && !string.IsNullOrWhiteSpace(probeTitle))
        {
            read = () => OffsetReader.ReadBlackOffset(probeTitle);
            controls = true;
            timeoutMs = DefaultTimeoutMs;
        }
        else if (args is ["--window-title", var fxTitle, "--probe-ofx"] && !string.IsNullOrWhiteSpace(fxTitle))
        {
            read = () => OffsetReader.ReadOrEditFx(fxTitle);
            controls = true;
            timeoutMs = DefaultTimeoutMs;
        }
        else if (args is ["--window-title", var paramsTitle, "--probe-ofx-params"] && !string.IsNullOrWhiteSpace(paramsTitle))
        {
            (string? Json, string? Reason) probe = (null, "timeout");
            var probeWorker = new Thread(() => probe = OffsetReader.ProbeFxParams(paramsTitle)) { IsBackground = true };
            probeWorker.SetApartmentState(ApartmentState.MTA);
            probeWorker.Start();
            if (!probeWorker.Join(DefaultTimeoutMs) || probe.Json is null)
                return Unavailable(probe.Reason ?? "timeout");
            Console.WriteLine(probe.Json);
            return 0;
        }
        else if (args is ["--window-title", var paramTitle, "--adjust-ofx-param", var paramKey, var paramChange,
                     "--target", var paramTarget, "--input-tick", var paramTick,
                     "--project-handle", var paramHandleText, "--deadline-unix-ms", var paramDeadlineText]
                 && !string.IsNullOrWhiteSpace(paramTitle) && !string.IsNullOrWhiteSpace(paramKey)
                 && long.TryParse(paramTarget, NumberStyles.None, CultureInfo.InvariantCulture, out long paramToken) && paramToken > 0
                 && uint.TryParse(paramTick, NumberStyles.None, CultureInfo.InvariantCulture, out uint paramInput) && paramInput > 0
                 && long.TryParse(paramHandleText, NumberStyles.None, CultureInfo.InvariantCulture, out long paramHandle)
                 && paramHandle > 0
                 && long.TryParse(paramDeadlineText, NumberStyles.None, CultureInfo.InvariantCulture, out long paramDeadline)
                 && TryParseFxChange(paramChange, out decimal? paramDelta, out string? paramOp))
        {
            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            if (paramDeadline <= now || paramDeadline - now > 950)
                return Unavailable("hdr_expired");
            read = () => OffsetReader.EditFxParam(paramTitle, paramKey, paramOp,
                new HdrEdit(new IntPtr(paramHandle), paramDeadline, paramDelta), paramToken, paramInput);
            controls = true;
            timeoutMs = 950;
        }
        else if (args is ["--window-title", var fxEditTitle, "--adjust-ofx", var strength, "--target", var target,
                     "--input-tick", var inputTick,
                     "--project-handle", var fxHandleText, "--deadline-unix-ms", var fxDeadlineText]
                 && !string.IsNullOrWhiteSpace(fxEditTitle)
                 && long.TryParse(target, NumberStyles.None, CultureInfo.InvariantCulture, out long token) && token > 0
                 && uint.TryParse(inputTick, NumberStyles.None, CultureInfo.InvariantCulture, out uint tick) && tick > 0
                 && long.TryParse(fxHandleText, NumberStyles.None, CultureInfo.InvariantCulture, out long fxHandle)
                 && fxHandle > 0 && long.TryParse(fxDeadlineText, NumberStyles.None, CultureInfo.InvariantCulture, out long fxDeadline)
                 && TryParseHdrDelta(strength, out decimal? fxDelta))
        {
            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            if (fxDeadline <= now || fxDeadline - now > 950)
                return Unavailable("hdr_expired");
            read = () => OffsetReader.ReadOrEditFx(fxEditTitle, new HdrEdit(new IntPtr(fxHandle), fxDeadline, fxDelta), token, tick);
            controls = true;
            timeoutMs = 950;
        }
        else if (TryParseArguments(args, out string title, out timeoutMs, out controls,
                     out HashSet<string>? fields))
        {
            read = () => OffsetReader.Read(title, controls, fields);
        }
        else
        {
            Console.Error.WriteLine(Usage);
            return 2;
        }

        ReadResult? result = null;
        var worker = new Thread(() => result = read()) { IsBackground = true };
        worker.SetApartmentState(ApartmentState.MTA);
        worker.Start();

        // A stalled UI Automation provider cannot hold up the caller beyond this wait.
        if (!worker.Join(timeoutMs))
            return Unavailable("timeout");

        if (result?.Values is not { } values)
            return Unavailable(result?.Reason ?? "automation_unavailable");

        if (controls)
        {
            Console.WriteLine(JsonSerializer.Serialize(values));
        }
        else
        {
            Console.WriteLine(JsonSerializer.Serialize(new
            {
                r = values["offset_r"],
                g = values["offset_g"],
                b = values["offset_b"],
            }));
        }
        return 0;
    }

    // A request with Fields reads those Color values, as --controls --fields does, without a write.
    // Field "hdr_black_offset" writes Black Offset; Field "ofx_param" changes the OFX row Key of the effect
    // Target, guarded by the last-input tick Input.
    private sealed record RgbRequest(string Title, string Field, string Change, long Handle, long Deadline,
        string[]? Fields = null, string? Key = null, long Target = 0, uint Input = 0, string? Op = null);

    private static int RunRgbWorker()
    {
        UserMouse.Start(); // so a drag never pulls the cursor back from a user who took the mouse
        while (Console.ReadLine() is { } line)
        {
            ReadResult result = new(null, "automation_unavailable");
            try
            {
                var request = JsonSerializer.Deserialize<RgbRequest>(line);
                if (request is { Op: "ofx-probe", Handle: > 0 } && !string.IsNullOrWhiteSpace(request.Title))
                {
                    // Use the writer's UI Automation session for both the snapshot and the edit.
                    // A probe never opens the inspector or sends input.
                    var probe = OffsetReader.ProbeFxParams(request.Title, new IntPtr(request.Handle));
                    Console.WriteLine(probe.Json is null
                        ? JsonSerializer.Serialize(new { reason = probe.Reason })
                        : "{\"values\":" + probe.Json + "}");
                    continue;
                }
                if (request is { Op: "release" })
                    result = OffsetReader.HoldRelease();
                else if (request is { Op: "hold", Fields: null, Field: { } holdField } && request.Handle > 0
                    && !string.IsNullOrWhiteSpace(request.Title)
                    && (OffsetReader.IsRgbField(holdField) || holdField == "hdr_black_offset"
                        || OffsetReader.IsHdrField(holdField))
                    && int.TryParse(request.Change, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture,
                        out int pixels) && pixels is >= -4000 and <= 4000)
                {
                    // One knob gesture: press once, then move by pixels on every request until "release".
                    result = request.Deadline > DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
                        ? OffsetReader.HoldEdit(request.Title, holdField, new IntPtr(request.Handle), pixels)
                        : new(null, "hdr_expired");
                }
                else if (request is { Op: "palettes" } && request.Handle > 0 && !string.IsNullOrWhiteSpace(request.Title))
                    result = OffsetReader.Palettes(request.Title, new IntPtr(request.Handle));
                else if (request is { Fields: { Length: > 0 } names } && !string.IsNullOrWhiteSpace(request.Title)
                    && names.All(name => !string.IsNullOrWhiteSpace(name) && !name.StartsWith('-')))
                {
                    result = OffsetReader.Read(request.Title, true, new HashSet<string>(names, StringComparer.Ordinal));
                }
                else if (request is not null && request.Fields is null && request.Handle > 0
                    && !string.IsNullOrWhiteSpace(request.Title) && request.Field is not null
                    && (OffsetReader.IsRgbField(request.Field) || request.Field == "hdr_black_offset")
                    && TryParseHdrDelta(request.Change, out var delta))
                {
                    long remaining = request.Deadline - DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                    var edit = new HdrEdit(new IntPtr(request.Handle), request.Deadline, delta);
                    result = remaining is <= 0 or > 950 ? new(null, "hdr_expired")
                        : request.Field == "hdr_black_offset" ? OffsetReader.ReadBlackOffset(request.Title, edit)
                        : OffsetReader.EditRgb(request.Title, request.Field, edit);
                }
                else if (request is { Field: "ofx_param", Fields: null, Key: { Length: > 0 } key, Target: > 0, Input: > 0 }
                    && request.Handle > 0 && !string.IsNullOrWhiteSpace(request.Title)
                    && TryParseFxChange(request.Change, out var fxDelta, out var fxOp))
                {
                    // The same guarded OFX change as --adjust-ofx-param, without starting a process for it.
                    long remaining = request.Deadline - DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                    result = remaining is > 0 and <= 950
                        ? OffsetReader.EditFxParam(request.Title, key, fxOp,
                            new HdrEdit(new IntPtr(request.Handle), request.Deadline, fxDelta), request.Target, request.Input)
                        : new(null, "hdr_expired");
                }
            }
            catch (JsonException)
            {
                // A malformed request cannot trigger a write.
            }
            Console.WriteLine(JsonSerializer.Serialize(new { values = result.Values, reason = result.Reason }));
        }
        OffsetReader.ReleaseHeld(); // Nudge closed the pipe: never leave a button down.
        return 0;
    }

    private static int Unavailable(string reason)
    {
        Console.Error.WriteLine(reason);
        return 1;
    }

    // An OFX parameter change: a signed drag amount, or reset | toggle | next | prev (op).
    private static bool TryParseFxChange(string change, out decimal? delta, out string? op)
    {
        op = change is "reset" or "toggle" or "next" or "prev" ? change : null;
        delta = null;
        return op is not null || TryParseHdrDelta(change, out delta) && delta is not null;
    }

    private static bool TryParseHdrDelta(string change, out decimal? delta)
    {
        delta = null;
        if (change == "reset")
            return true;
        if (!decimal.TryParse(change, NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint,
                CultureInfo.InvariantCulture, out decimal value) || value is < -1m or > 1m || value == 0)
            return false;
        delta = value;
        return true;
    }

    private static bool TryParseArguments(string[] args, out string title, out int timeoutMs,
        out bool controls, out HashSet<string>? fields)
    {
        title = string.Empty;
        timeoutMs = DefaultTimeoutMs;
        controls = false;
        fields = null;
        if (args is not ["--window-title", _, ..] || string.IsNullOrWhiteSpace(args[1]))
            return false;

        title = args[1];
        bool specifiedTimeout = false;
        for (int i = 2; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--timeout-ms" when !specifiedTimeout && i + 1 < args.Length:
                    specifiedTimeout = true;
                    if (!int.TryParse(args[++i], NumberStyles.None, CultureInfo.InvariantCulture, out timeoutMs) ||
                        timeoutMs is < 100 or > 10000)
                        return false;
                    break;
                case "--controls" when !controls:
                    controls = true;
                    break;
                case "--fields" when fields is null && i + 1 < args.Length:
                    var names = args[++i].Split(',', StringSplitOptions.TrimEntries);
                    if (names.Any(name => name.Length == 0 || name.StartsWith('-')))
                        return false;
                    fields = new HashSet<string>(names, StringComparer.Ordinal);
                    break;
                default:
                    return false;
            }
        }
        return fields is null || controls;
    }
}
