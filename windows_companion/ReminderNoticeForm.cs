using System.Media;
using System.Reflection;

namespace Cue.Companion;

// A due reminder is a compact desktop notice. It does not launch the main Cue window.
internal sealed class ReminderNoticeForm : Form
{
    public long AlarmId => alarm.Id;
    public long ScheduledAt => alarm.At;
    private readonly AlarmEntry alarm;
    private readonly Action<string> completed;
    private readonly byte[]? customSound;
    private readonly System.Windows.Forms.Timer closeTimer = new() { Interval = 30_000 };
    private readonly System.Windows.Forms.Timer soundTimer = new();
    private SoundPlayer? player;
    private Stream? soundStream;
    private bool handled;

    protected override bool ShowWithoutActivation => true;

    public ReminderNoticeForm(AlarmEntry alarm, Action<string> completed, byte[]? customSound = null)
    {
        this.alarm = alarm;
        this.completed = completed;
        this.customSound = customSound;
        Text = "Cue reminder";
        Icon = Icon.ExtractAssociatedIcon(Environment.ProcessPath ?? "") ?? SystemIcons.Application;
        TopMost = true;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.Manual;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        MinimizeBox = false;
        Size = new Size(480, 252);
        MinimumSize = Size;
        BackColor = Color.FromArgb(247, 251, 250);
        ForeColor = Color.FromArgb(16, 42, 45);
        var area = Screen.FromPoint(Cursor.Position).WorkingArea;
        Location = new Point(area.Right - Width - 18, area.Bottom - Height - 18);

        var layout = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(18, 14, 18, 12),
            ColumnCount = 1, RowCount = 4 };
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 30));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 55));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 44));
        var countdown = new Label { Text = Countdown(alarm.EventAt), Dock = DockStyle.Fill,
            Font = new Font("Segoe UI", 11, FontStyle.Bold), ForeColor = Color.FromArgb(8, 136, 123) };
        var title = new Label { Text = alarm.Title, Dock = DockStyle.Fill,
            Font = new Font("Segoe UI", 17, FontStyle.Bold), AutoEllipsis = true };
        var details = new TextBox { Text = string.IsNullOrWhiteSpace(alarm.Details) ? alarm.Location : alarm.Details,
            Dock = DockStyle.Fill, Font = new Font("Segoe UI", 10),
            ForeColor = Color.FromArgb(65, 89, 91), BackColor = Color.FromArgb(239, 249, 246),
            BorderStyle = BorderStyle.None, Multiline = true, ReadOnly = true,
            ScrollBars = ScrollBars.Vertical, TabStop = false, Visible = false };
        var detailLink = new Button { Text = "Details", Width = 78, Height = 32,
            FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(229, 245, 241),
            ForeColor = Color.FromArgb(9, 98, 90), AccessibleName = "Show event details" };
        detailLink.FlatAppearance.BorderSize = 0;
        detailLink.Click += (_, _) =>
        {
            details.Visible = !details.Visible;
            detailLink.Text = details.Visible ? "Hide details" : "Details";
            detailLink.Width = details.Visible ? 100 : 78;
            int previousBottom = Bottom;
            Height = details.Visible ? 370 : 252;
            Top = previousBottom - Height;
        };
        detailLink.Visible = !string.IsNullOrWhiteSpace(details.Text);
        var cancel = new Button { Text = "Cancel alarm", Width = 112, Height = 32,
            FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(229, 245, 241),
            ForeColor = Color.FromArgb(9, 98, 90) };
        cancel.FlatAppearance.BorderSize = 0;
        cancel.Click += (_, _) => Finish("cancel_alarm");
        var gotIt = new Button { Text = "Got it", Width = 78, Height = 32,
            FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(12, 151, 137),
            ForeColor = Color.White };
        gotIt.FlatAppearance.BorderSize = 0;
        gotIt.Click += (_, _) => Finish("dismiss");
        var buttons = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.RightToLeft,
            WrapContents = false, Margin = Padding.Empty };
        buttons.Controls.AddRange([gotIt, cancel, detailLink]);
        layout.Controls.Add(countdown, 0, 0);
        layout.Controls.Add(title, 0, 1);
        layout.Controls.Add(details, 0, 2);
        layout.Controls.Add(buttons, 0, 3);
        Controls.Add(layout);

        closeTimer.Tick += (_, _) => Finish("dismiss");
        soundTimer.Tick += (_, _) => { soundTimer.Stop(); player?.Stop(); };
        Shown += (_, _) => { PlaySound(); closeTimer.Start(); };
        FormClosing += (_, _) => { if (!handled) { handled = true; completed("dismiss"); } };
        FormClosed += (_, _) =>
        {
            closeTimer.Stop(); closeTimer.Dispose(); soundTimer.Stop(); soundTimer.Dispose();
            player?.Stop(); player?.Dispose(); soundStream?.Dispose();
        };
    }

    private static string Countdown(long eventAt)
    {
        if (eventAt <= 0) return "Event reminder";
        var remaining = DateTimeOffset.FromUnixTimeMilliseconds(eventAt) - DateTimeOffset.Now;
        if (remaining <= TimeSpan.Zero) return "Event now";
        int minutes = (int)Math.Ceiling(remaining.TotalMinutes);
        if (minutes >= 1440) return $"Event in {minutes / 1440} day{(minutes / 1440 == 1 ? "" : "s")}";
        if (minutes >= 60) return $"Event in {minutes / 60} hour{(minutes / 60 == 1 ? "" : "s")}";
        return $"Event in {minutes} minute{(minutes == 1 ? "" : "s")}";
    }

    private void PlaySound()
    {
        if (alarm.Sound == "silent" || alarm.NotificationDuration <= 0) return;
        byte[]? selected = customSound ?? EmbeddedSound($"cue_{alarm.Sound}.wav");
        if (selected is not null && TryPlay(selected)) return;
        // An unavailable uploaded sound should not make a non-silent reminder mute.
        byte[]? fallback = EmbeddedSound("cue_cue.wav");
        if (fallback is not null) TryPlay(fallback);
    }

    private static byte[]? EmbeddedSound(string name)
    {
        var assembly = Assembly.GetExecutingAssembly();
        string? resource = assembly.GetManifestResourceNames().FirstOrDefault(item => item.EndsWith(name, StringComparison.OrdinalIgnoreCase));
        if (resource is null) return null;
        using Stream? stream = assembly.GetManifestResourceStream(resource);
        if (stream is null) return null;
        using var buffer = new MemoryStream();
        stream.CopyTo(buffer);
        return buffer.ToArray();
    }

    private bool TryPlay(byte[] source)
    {
        byte[]? clip = ReminderAudio.Fit(source, Math.Clamp(alarm.NotificationDuration, 1, 10));
        if (clip is null) return false;
        try
        {
            soundStream = new MemoryStream(clip, false);
            player = new SoundPlayer(soundStream);
            player.Load();
            player.Play();
            soundTimer.Interval = Math.Clamp(alarm.NotificationDuration, 1, 10) * 1000;
            soundTimer.Start();
            return true;
        }
        catch (Exception error)
        {
            System.Diagnostics.Trace.WriteLine($"Cue reminder audio unavailable: {error.GetType().Name}");
            player?.Dispose(); player = null;
            soundStream?.Dispose(); soundStream = null;
            return false;
        }
    }

    private void Finish(string action)
    {
        if (handled) return;
        handled = true;
        completed(action);
        Close();
    }

    public void StopWithoutAction()
    {
        handled = true;
        Close();
    }
}
