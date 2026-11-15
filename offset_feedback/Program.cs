using System.Globalization;
using System.Text.Json;

namespace ResolveOffsetFeedback;

internal static class Program
{
    private const int DefaultTimeoutMs = 1500;
    private const string Usage = "ResolveOffsetFeedback --window-title <exact title> [--timeout-ms <100-10000>] [--controls [--fields <comma-separated keys>]]";

    private static int Main(string[] args)
    {
        if (args is ["--help"])
        {
            Console.WriteLine(Usage);
            return 0;
        }

        if (!TryParseArguments(args, out string title, out int timeoutMs, out bool controls,
            out HashSet<string>? fields))
        {
            Console.Error.WriteLine(Usage);
            return 2;
        }

        ReadResult? result = null;
        var worker = new Thread(() => result = OffsetReader.Read(title, controls, fields)) { IsBackground = true };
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
