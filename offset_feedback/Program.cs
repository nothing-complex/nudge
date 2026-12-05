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

    private static int Main(string[] args)
    {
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
        else if (args is ["--window-title", var probeTitle, "--probe-black-offset"]
                 && !string.IsNullOrWhiteSpace(probeTitle))
        {
            read = () => OffsetReader.ReadBlackOffset(probeTitle);
            controls = true;
            timeoutMs = DefaultTimeoutMs;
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

    private static int Unavailable(string reason)
    {
        Console.Error.WriteLine(reason);
        return 1;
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
