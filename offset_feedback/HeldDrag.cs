using System.Windows;

namespace ResolveOffsetFeedback;

// One held drag per knob gesture, like a mouse-based dial: press once on the field, stream every knob
// step as cursor movement, let go when the knob rests. The running helper owns the grip; a watchdog lets
// go if Nudge stops talking to it, and any mouse input that isn't ours (UserMouse) ends the grip at once.
// Resolve drops the cursor back on the press point when the button comes up, so every let-go waits for
// that before it moves the cursor anywhere.
internal static partial class HdrPointer
{
    // How far a grip may travel before it lets go and presses again a little lower or higher in the
    // field: a second press more than the double-click box away never reads as a double-click.
    private const int GripTravel = 240;
    private const int RegripShift = 5;
    // Resolve drops the cursor on the press point ~24 ms after the button comes up (measured).
    private const int HomeWatchMs = 45;
    private const int DropWaitMs = 40;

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
        internal long PressedAt { get; init; }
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
        Point anchor = PressPoint(bounds);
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
            NotePress(anchor);
            return new Grip
            {
                Window = window, Field = field, Target = target, Bounds = bounds,
                AnchorX = anchor.X, AnchorY = anchor.Y, HomeX = home.X, HomeY = home.Y, LastX = anchor.X, LastY = anchor.Y,
                LastUse = Now(), PressedAt = Now(),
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
            if (UserMouse.Watching ? UserMouse.TouchedSince(grip.PressedAt)
                : !GetPhysicalCursorPos(out Point now) || !(Near(now, new(grip.LastX, grip.LastY))
                    || Near(now, new(grip.AnchorX, grip.AnchorY))))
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
                    // Let go, wait for Resolve to drop the cursor on the old press point, then press again.
                    SendInput(1, [new(LeftUp)], size);
                    WaitForDrop(new(grip.AnchorX, grip.AnchorY), new(grip.LastX, grip.LastY));
                    if (UserMouse.TouchedSince(grip.PressedAt))
                    {
                        if (ReferenceEquals(Held, grip))
                            Held = null;
                        return "mouse_moved";
                    }
                    SendInput(2, [desktop.Move(anchor), new(LeftDown)], size);
                    NotePress(anchor);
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

    internal static void Let(Grip grip, bool restore, Action? released = null)
    {
        IntPtr previousDpi = SetThreadDpiAwarenessContext(new IntPtr(-4));
        try
        {
            int size = System.Runtime.InteropServices.Marshal.SizeOf<Input>();
            var desktop = CurrentDesktop();
            Point home = new(grip.HomeX, grip.HomeY);
            SendInput(1, [new(LeftUp)], size);
            released?.Invoke(); // read the settled value before the cursor goes anywhere
            if (!restore)
                return;
            Point at = WaitForDrop(new(grip.AnchorX, grip.AnchorY), new(grip.LastX, grip.LastY));
            // Only put the cursor back if the user hasn't taken the mouse: never pull it from them.
            bool ours = UserMouse.Watching ? !UserMouse.TouchedSince(grip.PressedAt)
                : Near(at, new(grip.AnchorX, grip.AnchorY)) || Near(at, new(grip.LastX, grip.LastY));
            if (ours && desktop.Contains(home))
                MoveHome(desktop, home, new(grip.AnchorX, grip.AnchorY), grip.PressedAt);
        }
        finally
        {
            if (previousDpi != IntPtr.Zero)
                SetThreadDpiAwarenessContext(previousDpi);
            if (ReferenceEquals(Held, grip))
                Held = null;
        }
    }

    // Resolve can drop the cursor on the press point a little after the button comes up, even when it never
    // left it (measured ~24 ms). Move home, then keep watching briefly and move home again if it is dropped
    // back; stop at once if the user takes the mouse.
    private static void MoveHome(Desktop desktop, Point home, Point press, long since)
    {
        int size = System.Runtime.InteropServices.Marshal.SizeOf<Input>();
        SendInput(1, [desktop.Move(home)], size);
        // Timed by the clock: Thread.Sleep(1) can last a whole 15.6 ms timer tick on Windows.
        var clock = System.Diagnostics.Stopwatch.StartNew();
        for (int moves = 1; clock.ElapsedMilliseconds < HomeWatchMs && moves < 4;)
        {
            Thread.Sleep(1);
            if (UserMouse.TouchedSince(since) || !GetPhysicalCursorPos(out Point at))
                return;
            if (Near(at, press) && !Near(press, home))
            {
                SendInput(1, [desktop.Move(home)], size);
                moves++;
            }
        }
    }

    // After the button comes up, wait (briefly) until Resolve has put the cursor back on the press point.
    private static Point WaitForDrop(Point press, Point last)
    {
        Point at = last;
        var clock = System.Diagnostics.Stopwatch.StartNew();
        while (clock.ElapsedMilliseconds < DropWaitMs)
        {
            if (!GetPhysicalCursorPos(out at) || Near(press, last) || Near(at, press))
                break;
            Thread.Sleep(1);
        }
        return at;
    }

    // Wait briefly for the cursor to reach a sent position, so the next check compares like with like.
    private static (int X, int Y) Settle(Point target)
    {
        Point at = target;
        var clock = System.Diagnostics.Stopwatch.StartNew();
        while (clock.ElapsedMilliseconds < 8)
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
