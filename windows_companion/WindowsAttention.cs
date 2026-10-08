using System.Runtime.InteropServices;

namespace Cue.Companion;

internal static class WindowsAttention
{
    private static readonly IntPtr TopMost = new(-1);
    private const uint ShowWindowFlag = 0x0040;
    private const uint NoMove = 0x0002;
    private const uint NoSize = 0x0001;
    private const uint FlashAllUntilForeground = 0x000F;

    [StructLayout(LayoutKind.Sequential)]
    private struct FlashInfo
    {
        public uint Size;
        public IntPtr Window;
        public uint Flags;
        public uint Count;
        public uint Timeout;
    }

    [DllImport("user32.dll")]
    private static extern bool SetWindowPos(IntPtr window, IntPtr after, int x, int y, int width, int height, uint flags);

    [DllImport("user32.dll")]
    private static extern bool SetForegroundWindow(IntPtr window);

    [DllImport("user32.dll")]
    private static extern bool FlashWindowEx(ref FlashInfo info);

    public static void Show(Form form)
    {
        form.BringToFront();
        form.Activate();
        SetWindowPos(form.Handle, TopMost, 0, 0, 0, 0, NoMove | NoSize | ShowWindowFlag);
        SetForegroundWindow(form.Handle);
        var flash = new FlashInfo { Size = (uint)Marshal.SizeOf<FlashInfo>(), Window = form.Handle,
            Flags = FlashAllUntilForeground, Count = 3, Timeout = 0 };
        FlashWindowEx(ref flash);
    }
}
