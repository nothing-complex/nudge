using System.Runtime.InteropServices;
using System.Windows;

namespace ResolveOffsetFeedback;

internal static partial class HdrPointer
{
    private const uint MoveAbsolute = 0xE001; // absolute, virtual desktop, no coalescing, move
    private const uint LeftDown = 0x0002;
    private const uint LeftUp = 0x0004;
    private const uint RootWindow = 2;
    private static readonly int[] HeldKeys = [1, 2, 4, 5, 6, 0x10, 0x11, 0x12, 0x5B, 0x5C];

    internal static bool Adjust(Rect valueBounds, HdrEdit edit, uint expectedInput = 0, uint sentTick = 0) =>
        Send(valueBounds, edit.Window, edit.Deadline, edit.Delta, false, expectedInput, sentTick);

    internal static bool Click(System.Windows.Point point, IntPtr window, long deadline, bool ownedMenu = false,
        uint expectedInput = 0) =>
        Send(new Rect(point, new Size(1, 1)), window, deadline, null, true, expectedInput, ownedMenu: ownedMenu);

    private static bool Send(Rect valueBounds, IntPtr window, long deadline, decimal? delta, bool singleClick,
        uint expectedInput = 0, uint sentTick = 0, bool ownedMenu = false)
    {
        if (valueBounds.IsEmpty || valueBounds.Width < 1 || valueBounds.Height < 1
            || HeldKeys.Any(key => (GetAsyncKeyState(key) & 0x8000) != 0)
            || !GetPhysicalCursorPos(out Point original))
            return false;

        // Two presses on the same spot inside the double-click time open Resolve's text edit, so a quick
        // second write presses a little to the side.
        Point start = singleClick || delta is null
            ? new((int)(valueBounds.X + valueBounds.Width / 2), (int)(valueBounds.Y + valueBounds.Height / 2))
            : PressPoint(valueBounds);
        int pixels = delta is decimal movement
            ? Math.Clamp((int)Math.Round(movement * 1000, MidpointRounding.AwayFromZero), -96, 96) : 0;
        if (pixels == 0 && delta is not null)
            return false;
        Point end = new(start.X + pixels, start.Y);

        IntPtr previousDpi = SetThreadDpiAwarenessContext(new IntPtr(-4));
        try
        {
            if (!BelongsTo(start, window, ownedMenu) || !BelongsTo(end, window, ownedMenu))
                return false;

            var desktop = new Desktop(GetSystemMetrics(76), GetSystemMetrics(77),
                                      GetSystemMetrics(78), GetSystemMetrics(79));
            if (!desktop.Contains(start) || !desktop.Contains(end) || !desktop.Contains(original))
                return false;

            Input move = desktop.Move(start);
            Input down = new(LeftDown);
            Input up = new(LeftUp);
            Input restore = desktop.Move(original);
            // A drag comes back after Resolve has dropped the cursor where the press began (see ReturnCursor).
            Input[] sequence = singleClick ? [move, down, up, restore] : delta is null
                ? [move, down, up, down, up, restore]
                : [move, down, desktop.Move(end), up];
            if (GetForegroundWindow() != window
                || DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() >= deadline
                || !GetPhysicalCursorPos(out Point confirmed) || !confirmed.Equals(original))
                return false;
            if (expectedInput != 0 && LastInputTick() != expectedInput)
                return false;
            if (sentTick != 0)
            {
                for (int i = 0; i < sequence.Length; i++)
                    sequence[i].Mouse.Time = sentTick;
            }
            long pressed = Now();
            uint sent = SendInput((uint)sequence.Length, sequence, Marshal.SizeOf<Input>());
            if (!singleClick && delta is not null)
                NotePress(start);
            if (sent == sequence.Length)
            {
                if (!singleClick && delta is not null)
                    ReturnCursor(desktop, original, start, end, pressed);
                return true;
            }
            if (sent > 0)
            {
                bool buttonStillDown = singleClick ? sent == 2 : delta is null ? sent is 2 or 4 : sent is 2 or 3;
                Input[] recovery = buttonStillDown ? [up, restore] : [restore];
                SendInput((uint)recovery.Length, recovery, Marshal.SizeOf<Input>());
            }
            return false;
        }
        finally
        {
            if (previousDpi != IntPtr.Zero)
                SetThreadDpiAwarenessContext(previousDpi);
        }
    }

    private static Point lastPress;
    private static long lastPressAt;
    private static int pressSide = 1;

    // The middle of the field, or beside it when the last press there was recent enough to make a double-click.
    private static Point PressPoint(Rect bounds)
    {
        Point middle = new((int)(bounds.X + bounds.Width / 2), (int)(bounds.Y + bounds.Height / 2));
        int boxX = GetSystemMetrics(36) / 2 + 2, boxY = GetSystemMetrics(37) / 2 + 2; // SM_C[XY]DOUBLECLK
        bool recent = Now() - lastPressAt <= GetDoubleClickTime() + 50;
        if (!recent || Math.Abs(lastPress.X - middle.X) > boxX || Math.Abs(lastPress.Y - middle.Y) > boxY)
            return middle;
        // Step sideways from the last press, keeping inside the field (it is wide; dragging is horizontal).
        int reach = Math.Max(1, (int)(bounds.Width / 2) - 2);
        pressSide = -pressSide;
        int x = Math.Clamp(lastPress.X + pressSide * (2 * boxX), middle.X - reach, middle.X + reach);
        if (Math.Abs(x - lastPress.X) <= boxX)
            x = Math.Clamp(lastPress.X - pressSide * (2 * boxX), middle.X - reach, middle.X + reach);
        return new(x, middle.Y);
    }

    private static void NotePress(Point point)
    {
        lastPress = point;
        lastPressAt = Now();
    }

    // Resolve drops the cursor back where a drag's press began once the button comes up. Wait for that, then
    // put it back where the user left it, unless the user has taken the mouse meanwhile.
    private static void ReturnCursor(Desktop desktop, Point home, Point press, Point last, long since)
    {
        Point at = last;
        var clock = System.Diagnostics.Stopwatch.StartNew();
        while (clock.ElapsedMilliseconds < DropWaitMs)
        {
            if (!GetPhysicalCursorPos(out at))
                return;
            if (Near(at, press) && !Near(press, last))
                break;
            Thread.Sleep(1);
        }
        if (UserMouse.TouchedSince(since) || !(Near(at, press) || Near(at, last)) || !desktop.Contains(home))
            return;
        MoveHome(desktop, home, press, since);
    }

    private static bool Near(Point a, Point b) => Math.Abs(a.X - b.X) <= 2 && Math.Abs(a.Y - b.Y) <= 2;

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern uint GetDoubleClickTime();

    private static bool BelongsTo(Point point, IntPtr window, bool ownedMenu)
    {
        IntPtr hit = WindowFromPhysicalPoint(point);
        if (hit == IntPtr.Zero)
            return false;
        IntPtr root = GetAncestor(hit, RootWindow);
        return root == window || (ownedMenu && GetWindow(root, 4) == window); // GW_OWNER
    }

    internal static uint LastInputTick()
    {
        var input = new LastInput { Size = (uint)Marshal.SizeOf<LastInput>() };
        return GetLastInputInfo(ref input) ? input.Tick : 0;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct LastInput
    {
        public uint Size;
        public uint Tick;
    }

    private readonly record struct Desktop(int X, int Y, int Width, int Height)
    {
        internal bool Contains(Point p) =>
            p.X >= X && p.Y >= Y && p.X - X < Width && p.Y - Y < Height;

        internal Input Move(Point p) => new(MoveAbsolute, Normalize(p.X - X, Width), Normalize(p.Y - Y, Height));

        private static int Normalize(int offset, int span) => (int)((offset * 65536L + 32768) / span);
    }

    [StructLayout(LayoutKind.Sequential)]
    private readonly record struct Point(int X, int Y);

    [StructLayout(LayoutKind.Sequential)]
    private struct Input
    {
        public uint Type;
        public MouseInput Mouse;

        internal Input(uint flags, int x = 0, int y = 0)
        {
            Type = 0;
            Mouse = new MouseInput { Flags = flags, X = x, Y = y };
        }
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct MouseInput
    {
        public int X, Y;
        public uint Data, Flags, Time;
        public nuint ExtraInfo;
    }

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern short GetAsyncKeyState(int key);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern bool GetLastInputInfo(ref LastInput input);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern bool GetPhysicalCursorPos(out Point point);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern IntPtr WindowFromPhysicalPoint(Point point);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern IntPtr GetAncestor(IntPtr handle, uint flags);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern IntPtr GetWindow(IntPtr handle, uint command);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern IntPtr GetForegroundWindow();

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern int GetSystemMetrics(int index);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern uint SendInput(uint count, [In] Input[] inputs, int inputSize);
}
