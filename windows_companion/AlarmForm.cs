using System.Drawing.Drawing2D;
using System.Media;
using System.Reflection;

namespace Cue.Companion;

internal sealed class AlarmForm : Form
{
    private readonly AlarmEntry alarm;
    private readonly Action<AlarmEntry, string> completed;
    private readonly byte[]? customSound;
    private readonly System.Windows.Forms.Timer timeout = new();
    private readonly System.Windows.Forms.Timer clockTimer = new() { Interval = 1000 };
    private readonly Label clock = new();
    private readonly Label date = new();
    private readonly Label eventTitle = new();
    private readonly Label eventTime = new();
    private readonly Label location = new();
    private readonly TextBox detailText = new();
    private readonly Button detailButton = new();
    private readonly Panel card = new();
    private readonly Panel actions = new();
    private SoundPlayer? player;
    private Stream? soundStream;
    private bool handled;
    private bool detailsOpen;

    public AlarmForm(AlarmEntry alarm, Action<AlarmEntry, string> completed, byte[]? customSound = null)
    {
        this.alarm = alarm;
        this.completed = completed;
        this.customSound = customSound;
        bool headsUp = alarm.Kind == "heads_up";
        Text = headsUp ? "Cue · Event soon" : "Cue · Alarm";
        BackColor = Color.FromArgb(226, 245, 240);
        ForeColor = Color.White;
        Font = new Font("Segoe UI", 11);
        DoubleBuffered = true;
        TopMost = true;
        ShowInTaskbar = true;
        StartPosition = FormStartPosition.Manual;
        MinimumSize = new Size(560, 590);
        Size = new Size(760, 730);
        var area = Screen.FromPoint(Cursor.Position).WorkingArea;
        Location = new Point(area.Left + (area.Width - Width) / 2, area.Top + (area.Height - Height) / 2);
        if (alarm.Immersive)
        {
            FormBorderStyle = FormBorderStyle.None;
            Bounds = Screen.FromPoint(Cursor.Position).Bounds;
        }

        var brand = MakeLabel("CUE", 13, FontStyle.Bold, Color.FromArgb(12, 123, 112));
        var status = MakeLabel(headsUp ? EventCountdown(alarm.EventAt) : "Alarm now", 15, FontStyle.Bold, Color.FromArgb(14, 88, 83));
        clock.Font = new Font("Segoe UI", 35, FontStyle.Regular);
        clock.ForeColor = Color.FromArgb(21, 58, 61);
        clock.TextAlign = ContentAlignment.MiddleCenter;
        date.Font = new Font("Segoe UI", 12);
        date.ForeColor = Color.FromArgb(78, 113, 111);
        date.TextAlign = ContentAlignment.MiddleCenter;

        card.BackColor = Color.FromArgb(250, 253, 252);
        card.Paint += (_, e) =>
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            using var outline = new Pen(Color.FromArgb(52, 106, 101), 1);
            using var path = new GraphicsPath();
            var bounds = new Rectangle(1, 1, card.Width - 3, card.Height - 3);
            path.AddArc(bounds.Left, bounds.Top, 44, 44, 180, 90);
            path.AddArc(bounds.Right - 44, bounds.Top, 44, 44, 270, 90);
            path.AddArc(bounds.Right - 44, bounds.Bottom - 44, 44, 44, 0, 90);
            path.AddArc(bounds.Left, bounds.Bottom - 44, 44, 44, 90, 90);
            path.CloseFigure();
            e.Graphics.DrawPath(outline, path);
        };
        eventTitle.Font = new Font("Segoe UI", 22, FontStyle.Bold);
        eventTitle.ForeColor = Color.FromArgb(18, 55, 58);
        eventTitle.Text = string.IsNullOrWhiteSpace(alarm.Title) ? "Cue alarm" : alarm.Title;
        eventTitle.TextAlign = ContentAlignment.MiddleCenter;
        eventTitle.AutoEllipsis = true;
        eventTime.Font = new Font("Segoe UI", 11);
        eventTime.ForeColor = Color.FromArgb(69, 102, 103);
        eventTime.TextAlign = ContentAlignment.MiddleCenter;
        long eventAt = alarm.EventAt > 0 ? alarm.EventAt : alarm.At;
        eventTime.Text = DateTimeOffset.FromUnixTimeMilliseconds(eventAt).ToLocalTime().ToString("ddd, d MMM · h:mm tt");
        location.Text = string.IsNullOrWhiteSpace(alarm.Location) ? "" : alarm.Location;
        location.Font = new Font("Segoe UI", 10);
        location.ForeColor = Color.FromArgb(69, 102, 103);
        location.TextAlign = ContentAlignment.MiddleCenter;
        location.AutoEllipsis = true;
        detailButton.Text = "Details  ⌄";
        detailButton.FlatStyle = FlatStyle.Flat;
        detailButton.FlatAppearance.BorderSize = 0;
        detailButton.BackColor = Color.Transparent;
        detailButton.ForeColor = Color.FromArgb(8, 136, 123);
        detailButton.Font = new Font("Segoe UI", 11, FontStyle.Bold);
        detailButton.Cursor = Cursors.Hand;
        detailButton.Click += (_, _) =>
        {
            detailsOpen = !detailsOpen;
            detailText.Visible = detailsOpen;
            detailButton.Text = detailsOpen ? "Hide details  ⌃" : "Details  ⌄";
            LayoutContent();
        };
        detailButton.Visible = !string.IsNullOrWhiteSpace(alarm.Details);
        detailText.Text = alarm.Details;
        detailText.Font = new Font("Segoe UI", 11);
        detailText.ForeColor = Color.FromArgb(35, 70, 72);
        detailText.BackColor = Color.FromArgb(239, 249, 246);
        detailText.BorderStyle = BorderStyle.None;
        detailText.Multiline = true;
        detailText.ReadOnly = true;
        detailText.ScrollBars = ScrollBars.Vertical;
        detailText.TabStop = false;
        detailText.Visible = false;
        card.Controls.AddRange([eventTitle, eventTime, location, detailButton, detailText]);

        actions.BackColor = Color.Transparent;
        if (headsUp)
        {
            var gotIt = MakeAction("Got it", "Got it", false);
            gotIt.Width = 160;
            gotIt.Click += (_, _) => Finish("dismiss");
            var cancel = MakeAction("Cancel alarm", "Cancel remaining alarm and reminders", false);
            cancel.Width = 145;
            cancel.Font = new Font("Segoe UI", 11, FontStyle.Bold);
            cancel.Click += (_, _) => Finish("cancel_alarm");
            actions.Controls.AddRange([gotIt, cancel]);
        }
        else
        {
            var snooze = MakeAction("Zz", $"Snooze for {alarm.Snooze} minutes", false);
            var dismiss = MakeAction("✓", "Dismiss alarm", true);
            snooze.Click += (_, _) => Finish("snooze");
            dismiss.Click += (_, _) => Finish("dismiss");
            actions.Controls.AddRange([snooze, dismiss]);
        }

        Controls.AddRange([brand, status, clock, date, card, actions]);
        brand.Name = "brand";
        status.Name = "status";
        Resize += (_, _) => LayoutContent();
        clockTimer.Tick += (_, _) => UpdateClock();
        UpdateClock();
        LayoutContent();

        timeout.Interval = Math.Clamp(alarm.Duration, 5, 120) * 1000;
        timeout.Tick += (_, _) => Finish(headsUp || alarm.Retries >= alarm.MaxRetries ? "missed" : "auto_snooze");
        Shown += (_, _) => { WindowsAttention.Show(this); PlaySound(); clockTimer.Start(); timeout.Start(); };
        FormClosing += (_, _) => { if (!handled) { handled = true; completed(alarm, "dismiss"); } };
        FormClosed += (_, _) =>
        {
            timeout.Stop(); timeout.Dispose(); clockTimer.Stop(); clockTimer.Dispose();
            player?.Stop(); player?.Dispose(); soundStream?.Dispose();
        };
    }

    protected override void OnPaintBackground(PaintEventArgs e)
    {
        using var background = new LinearGradientBrush(ClientRectangle,
            Color.FromArgb(226, 245, 240), Color.FromArgb(210, 234, 229), 90f);
        e.Graphics.FillRectangle(background, ClientRectangle);
    }

    private static Label MakeLabel(string value, int size, FontStyle style, Color color) =>
        new() { Text = value, ForeColor = color, Font = new Font("Segoe UI", size, style),
            TextAlign = ContentAlignment.MiddleCenter };

    private static Button MakeAction(string text, string accessibleName, bool primary)
    {
        var button = new Button
        {
            Text = text, AccessibleName = accessibleName, Width = 110, Height = 62,
            FlatStyle = FlatStyle.Flat, Cursor = Cursors.Hand,
            BackColor = primary ? Color.FromArgb(12, 151, 137) : Color.FromArgb(226, 245, 240),
            ForeColor = primary ? Color.White : Color.FromArgb(9, 98, 90),
            Font = new Font("Segoe UI", primary ? 23 : 17, FontStyle.Bold)
        };
        button.FlatAppearance.BorderSize = 0;
        new ToolTip().SetToolTip(button, accessibleName);
        return button;
    }

    private void UpdateClock()
    {
        var now = DateTime.Now;
        clock.Text = now.ToString("h:mm");
        date.Text = now.ToString("dddd, d MMMM");
    }

    private static string EventCountdown(long eventAt)
    {
        if (eventAt <= 0) return "Event soon";
        var remaining = DateTimeOffset.FromUnixTimeMilliseconds(eventAt) - DateTimeOffset.Now;
        if (remaining <= TimeSpan.Zero) return "Event now";
        int minutes = (int)Math.Ceiling(remaining.TotalMinutes);
        if (minutes >= 60) return $"Event in {minutes / 60} hour{(minutes / 60 == 1 ? "" : "s")}";
        return $"Event in {minutes} minute{(minutes == 1 ? "" : "s")}";
    }

    private void LayoutContent()
    {
        if (IsDisposed || Controls.Count == 0) return;
        int width = Math.Min(650, Math.Max(400, ClientSize.Width - 48));
        int left = (ClientSize.Width - width) / 2;
        int detailHeight = Math.Clamp(ClientSize.Height - 500, 90, 230);
        int cardHeight = detailsOpen ? 196 + detailHeight : 196;
        int totalHeight = 154 + cardHeight + 100;
        int top = Math.Max(16, (ClientSize.Height - totalHeight) / 2);
        Controls["brand"]?.SetBounds(left, top, width, 24);
        Controls["status"]?.SetBounds(left, top + 32, width, 28);
        clock.SetBounds(left, top + 63, width, 58);
        date.SetBounds(left, top + 119, width, 25);
        card.SetBounds(left, top + 154, width, cardHeight);
        eventTitle.SetBounds(28, 20, width - 56, 66);
        eventTime.SetBounds(28, 88, width - 56, 25);
        location.SetBounds(28, 118, width - 56, 23);
        detailButton.SetBounds((width - 150) / 2, 150, 150, 36);
        detailText.SetBounds(32, 194, width - 64, detailHeight - 10);
        actions.SetBounds(left, card.Bottom + 20, width, 76);
        if (actions.Controls.Count == 1)
            actions.Controls[0].Location = new Point((width - actions.Controls[0].Width) / 2, 5);
        else
        {
            int total = actions.Controls[0].Width + actions.Controls[1].Width + 24;
            int firstLeft = (width - total) / 2;
            actions.Controls[0].Location = new Point(firstLeft, 5);
            actions.Controls[1].Location = new Point(firstLeft + actions.Controls[0].Width + 24, 5);
        }
    }

    private void PlaySound()
    {
        if (alarm.Sound == "silent") return;
        string name = $"cue_{alarm.Sound}.wav";
        var assembly = Assembly.GetExecutingAssembly();
        string? resource = assembly.GetManifestResourceNames().FirstOrDefault(item => item.EndsWith(name, StringComparison.OrdinalIgnoreCase));
        soundStream = customSound is not null ? new MemoryStream(customSound, false)
            : (resource is null ? null : assembly.GetManifestResourceStream(resource))
              ?? assembly.GetManifestResourceNames().Where(item => item.EndsWith("cue_cue.wav", StringComparison.OrdinalIgnoreCase))
                  .Select(assembly.GetManifestResourceStream).FirstOrDefault(stream => stream is not null);
        if (soundStream is null) return;
        player = new SoundPlayer(soundStream);
        try { if (alarm.Repeat) player.PlayLooping(); else player.Play(); }
        catch { /* Show the alarm even when audio hardware is unavailable. */ }
    }

    private void Finish(string action)
    {
        if (handled) return;
        handled = true;
        completed(alarm, action);
        Close();
    }

    public void StopWithoutAction()
    {
        handled = true;
        Close();
    }
}
