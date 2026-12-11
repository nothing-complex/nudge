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

    internal static bool Click(System.Windows.Point point, IntPtr window, long deadline, bool ownedMenu = false) =>
        Send(new Rect(point, new Size(1, 1)), window, deadline, null, true, ownedMenu: ownedMenu);

    private static bool Send(Rect valueBounds, IntPtr window, long deadline, decimal? delta, bool singleClick,
        uint expectedInput = 0, uint sentTick = 0, bool ownedMenu = false)
    {
        if (valueBounds.IsEmpty || valueBounds.Width < 1 || valueBounds.Height < 1
            || HeldKeys.Any(key => (GetAsyncKeyState(key) & 0x8000) != 0)
            || !GetPhysicalCursorPos(out Point original))
            return false;

        Point start = new((int)(valueBounds.X + valueBounds.Width / 2),
                          (int)(valueBounds.Y + valueBounds.Height / 2));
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
            Input[] sequence = singleClick ? [move, down, up, restore] : delta is null
                ? [move, down, up, down, up, restore]
                : [move, down, desktop.Move(end), up, restore];
            if (GetForegroundWindow() != window
                || DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() >= deadline
                || !GetPhysicalCursorPos(out Point confirmed) || !confirmed.Equals(original))
                return false;
            if (sentTick != 0)
            {
                if (LastInputTick() != expectedInput)
                    return false;
                for (int i = 0; i < sequence.Length; i++)
                    sequence[i].Mouse.Time = sentTick;
            }
            uint sent = SendInput((uint)sequence.Length, sequence, Marshal.SizeOf<Input>());
            if (sent == sequence.Length)
                return true;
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
