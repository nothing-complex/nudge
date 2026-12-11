using System.Windows;

namespace ResolveOffsetFeedback;

// One held drag per knob gesture, like a mouse-based dial: press once on the field, stream every knob
// step as cursor movement, let go when the knob rests. The running helper owns the grip; a watchdog lets
// go if Nudge stops talking to it, and any mouse movement that isn't ours ends the grip at once.
internal static partial class HdrPointer
{
    // How far a grip may travel before it lets go and presses again a little lower or higher in the
    // field: a second press more than the double-click box away never reads as a double-click.
    private const int GripTravel = 240;
    private const int RegripShift = 5;

    internal sealed class Grip
    {
        internal required IntPtr Window { get; init; }
        internal required string Field { get; init; }
        internal required object Target { get; init; }
        internal Rect Bounds { get; set; }
        internal int AnchorX { get; set; }
        internal int AnchorY { get; set; }
        internal int Offset { get; set; }
        internal int Shift { get; set; }
        internal long LastUse { get; set; }
        internal int HomeX { get; set; }
        internal int HomeY { get; set; }
        internal int LastX { get; set; }
        internal int LastY { get; set; }
    }

    internal static readonly object GripGate = new();
    internal static Grip? Held;

    internal static long Now() => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();

    // Press on the middle of bounds. Fails, touching nothing, when a key or button is held, the cursor
    // or the field is outside the window, or Resolve is not in front.
    internal static Grip? Press(Rect bounds, IntPtr window, string field, object target)
    {
        if (bounds.IsEmpty || bounds.Width < 1 || bounds.Height < 1
            || HeldKeys.Any(key => (GetAsyncKeyState(key) & 0x8000) != 0)
            || !GetPhysicalCursorPos(out Point home) || GetForegroundWindow() != window)
            return null;
        Point anchor = new((int)(bounds.X + bounds.Width / 2), (int)(bounds.Y + bounds.Height / 2));
        IntPtr previousDpi = SetThreadDpiAwarenessContext(new IntPtr(-4));
        try
        {
            if (!BelongsTo(anchor, window, false))
                return null;
            var desktop = CurrentDesktop();
            if (!desktop.Contains(anchor) || !desktop.Contains(home))
                return null;
            Input[] sequence = [desktop.Move(anchor), new(LeftDown)];
            if (SendInput((uint)sequence.Length, sequence, System.Runtime.InteropServices.Marshal.SizeOf<Input>()) != 2)
            {
                SendInput(2, [new(LeftUp), desktop.Move(home)], System.Runtime.InteropServices.Marshal.SizeOf<Input>());
                return null;
            }
            return new Grip
            {
                Window = window, Field = field, Target = target, Bounds = bounds,
                AnchorX = anchor.X, AnchorY = anchor.Y, HomeX = home.X, HomeY = home.Y, LastX = anchor.X, LastY = anchor.Y,
                LastUse = Now(),
            };
        }
        finally
        {
            if (previousDpi != IntPtr.Zero)
                SetThreadDpiAwarenessContext(previousDpi);
        }
    }

    // Move a held grip by pixels. Returns null when it moved, or the reason it let go.
    internal static string? Drag(Grip grip, int pixels)
    {
        IntPtr previousDpi = SetThreadDpiAwarenessContext(new IntPtr(-4));
        try
        {
            if (GetForegroundWindow() != grip.Window)
            {
                Let(grip, restore: true);
                return "wrong_foreground_window";
            }
            if (!GetPhysicalCursorPos(out Point now) || Math.Abs(now.X - grip.LastX) > 2 || Math.Abs(now.Y - grip.LastY) > 2)
            {
                // Someone else moved the mouse: let go where it is and leave the cursor with them.
                Let(grip, restore: false);
                return "mouse_moved";
            }
            var desktop = CurrentDesktop();
            int size = System.Runtime.InteropServices.Marshal.SizeOf<Input>();
            int left = pixels;
            while (left != 0)
            {
                int room = left > 0
                    ? Math.Min(GripTravel - grip.Offset, desktop.X + desktop.Width - 2 - (grip.AnchorX + grip.Offset))
                    : Math.Min(GripTravel + grip.Offset, grip.AnchorX + grip.Offset - desktop.X - 1);
                if (room <= 0)
                {
                    // Out of travel: let go, press again beside the first press, carry on from there.
                    grip.Shift = grip.Shift > 0 ? -RegripShift : RegripShift;
                    int y = (int)(grip.Bounds.Y + grip.Bounds.Height / 2) + Math.Clamp(grip.Shift,
                        -(int)(grip.Bounds.Height / 2) + 1, (int)(grip.Bounds.Height / 2) - 1);
                    Point anchor = new((int)(grip.Bounds.X + grip.Bounds.Width / 2), y);
                    if (!BelongsTo(anchor, grip.Window, false))
                    {
                        Let(grip, restore: true);
                        return "field_unavailable";
                    }
                    SendInput(3, [new(LeftUp), desktop.Move(anchor), new(LeftDown)], size);
                    grip.AnchorX = anchor.X;
                    grip.AnchorY = anchor.Y;
                    grip.Offset = 0;
                    (grip.LastX, grip.LastY) = Settle(anchor);
                    continue;
                }
                int step = Math.Sign(left) * Math.Min(Math.Abs(left), room);
                grip.Offset += step;
                left -= step;
                Point target = new(grip.AnchorX + grip.Offset, grip.AnchorY);
                SendInput(1, [desktop.Move(target)], size);
                (grip.LastX, grip.LastY) = Settle(target);
            }
            grip.LastUse = Now();
            return null;
        }
        finally
        {
            if (previousDpi != IntPtr.Zero)
                SetThreadDpiAwarenessContext(previousDpi);
        }
    }

    internal static void Let(Grip grip, bool restore)
    {
        IntPtr previousDpi = SetThreadDpiAwarenessContext(new IntPtr(-4));
        try
        {
            int size = System.Runtime.InteropServices.Marshal.SizeOf<Input>();
            var desktop = CurrentDesktop();
            Point home = new(grip.HomeX, grip.HomeY);
            // Only put the cursor back if it is still where the grip left it: never pull it from the user.
            restore = restore && GetPhysicalCursorPos(out Point now)
                && Math.Abs(now.X - grip.LastX) <= 2 && Math.Abs(now.Y - grip.LastY) <= 2;
            if (restore && desktop.Contains(home))
                SendInput(2, [new(LeftUp), desktop.Move(home)], size);
            else
                SendInput(1, [new(LeftUp)], size);
        }
        finally
        {
            if (previousDpi != IntPtr.Zero)
                SetThreadDpiAwarenessContext(previousDpi);
            if (ReferenceEquals(Held, grip))
                Held = null;
        }
    }

    // Wait briefly for the cursor to reach a sent position, so the next check compares like with like.
    private static (int X, int Y) Settle(Point target)
    {
        Point at = target;
        for (int i = 0; i < 8; i++)
        {
            if (GetPhysicalCursorPos(out at) && Math.Abs(at.X - target.X) <= 1 && Math.Abs(at.Y - target.Y) <= 1)
                break;
            Thread.Sleep(1);
        }
        return (at.X, at.Y);
    }

    private static Desktop CurrentDesktop() =>
        new(GetSystemMetrics(76), GetSystemMetrics(77), GetSystemMetrics(78), GetSystemMetrics(79));
}
