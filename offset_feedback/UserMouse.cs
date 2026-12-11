using System.Runtime.InteropServices;

namespace ResolveOffsetFeedback;

// Watches for mouse input that Nudge didn't send (the user's hand on the mouse), so a held drag can let go
// at once. Resolve keeps the cursor on the field while it is dragged, so the cursor position alone can't
// tell a user's move from ours; the low-level hook's injected flag can.
internal static class UserMouse
{
    private const int MouseHook = 14; // WH_MOUSE_LL
    private const uint Injected = 0x01; // LLMHF_INJECTED
    private static readonly HookProc Callback = Hook;
    private static Thread? thread;
    private static long lastUserInput;

    internal static readonly AutoResetEvent Moved = new(false);

    internal static bool Watching { get; private set; }

    // The last time the user touched the mouse, in Unix milliseconds (0 = never seen).
    internal static long LastInput => Interlocked.Read(ref lastUserInput);

    internal static void Start()
    {
        if (thread is not null)
            return;
        using var ready = new ManualResetEventSlim(false);
        thread = new Thread(() =>
        {
            IntPtr hook = SetWindowsHookExW(MouseHook, Callback, GetModuleHandleW(null), 0);
            Watching = hook != IntPtr.Zero;
            ready.Set();
            if (!Watching)
                return;
            while (GetMessageW(out Message message, IntPtr.Zero, 0, 0) > 0)
            {
                TranslateMessage(ref message);
                DispatchMessageW(ref message);
            }
            UnhookWindowsHookEx(hook);
        }) { IsBackground = true, Name = "user mouse" };
        thread.Start();
        ready.Wait(500);
    }

    internal static bool TouchedSince(long since) => Watching && LastInput >= since;

    private static IntPtr Hook(int code, IntPtr message, IntPtr data)
    {
        if (code >= 0)
        {
            uint flags = (uint)Marshal.ReadInt32(data, 12);
            if ((flags & Injected) == 0)
            {
                Interlocked.Exchange(ref lastUserInput, HdrPointer.Now());
                Moved.Set();
            }
        }
        return CallNextHookEx(IntPtr.Zero, code, message, data);
    }

    private delegate IntPtr HookProc(int code, IntPtr message, IntPtr data);

    [StructLayout(LayoutKind.Sequential)]
    private struct Message
    {
        public IntPtr Window;
        public uint Id;
        public IntPtr WParam, LParam;
        public uint Time;
        public int X, Y;
    }

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern IntPtr SetWindowsHookExW(int id, HookProc callback, IntPtr module, uint threadId);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern bool UnhookWindowsHookEx(IntPtr hook);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern IntPtr CallNextHookEx(IntPtr hook, int code, IntPtr message, IntPtr data);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern int GetMessageW(out Message message, IntPtr window, uint min, uint max);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern bool TranslateMessage(ref Message message);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern IntPtr DispatchMessageW(ref Message message);

    [DllImport("kernel32.dll", ExactSpelling = true, CharSet = CharSet.Unicode)]
    private static extern IntPtr GetModuleHandleW(string? name);
}
