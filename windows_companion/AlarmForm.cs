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
    private readonly Label brand = new();
    private readonly Label clock = new();
    private readonly Label status = new();
    private readonly Label eventTitle = new();
    private readonly Label sourceCaption = new();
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
        BackColor = Color.FromArgb(234, 243, 239);
        ForeColor = Color.FromArgb(23, 60, 58);
        Font = new Font("Segoe UI", 11);
        DoubleBuffered = true;
        AutoScroll = true;
        TopMost = true;
        ShowInTaskbar = true;
        StartPosition = FormStartPosition.Manual;
        MinimumSize = new Size(520, 520);
        Size = new Size(720, 620);
        var area = Screen.FromPoint(Cursor.Position).WorkingArea;
        Location = new Point(area.Left + (area.Width - Width) / 2, area.Top + (area.Height - Height) / 2);
        if (alarm.Immersive)
        {
            FormBorderStyle = FormBorderStyle.None;
            Bounds = Screen.FromPoint(Cursor.Position).Bounds;
        }

        brand.Text = "cue";
        brand.Font = new Font("Segoe UI", 18, FontStyle.Bold);
        brand.ForeColor = Color.FromArgb(23, 60, 58);
        brand.TextAlign = ContentAlignment.MiddleLeft;
        clock.Font = new Font("Segoe UI", 14, FontStyle.Bold);
        clock.ForeColor = Color.FromArgb(73, 99, 95);
        clock.TextAlign = ContentAlignment.MiddleRight;
        clockTimer.Tick += (_, _) => clock.Text = DateTime.Now.ToString("h:mm tt");
        clock.Text = DateTime.Now.ToString("h:mm tt");
        status.Text = headsUp ? EventCountdown(alarm.EventAt) : "ALARM NOW";
        status.Font = new Font("Segoe UI", 10, FontStyle.Bold);
        status.ForeColor = Color.FromArgb(8, 127, 115);
        status.TextAlign = ContentAlignment.MiddleLeft;

        card.BackColor = Color.FromArgb(249, 251, 250);
        card.Paint += (_, e) =>
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            using var outline = new Pen(Color.FromArgb(205, 226, 219), 1);
            using var path = new GraphicsPath();
            var bounds = new Rectangle(1, 1, card.Width - 3, card.Height - 3);
            path.AddArc(bounds.Left, bounds.Top, 36, 36, 180, 90);
            path.AddArc(bounds.Right - 36, bounds.Top, 36, 36, 270, 90);
            path.AddArc(bounds.Right - 36, bounds.Bottom - 36, 36, 36, 0, 90);
            path.AddArc(bounds.Left, bounds.Bottom - 36, 36, 36, 90, 90);
            path.CloseFigure();
            e.Graphics.DrawPath(outline, path);
        };
        eventTitle.Font = new Font("Segoe UI", 28, FontStyle.Bold);
        eventTitle.ForeColor = Color.FromArgb(18, 55, 58);
        eventTitle.Text = string.IsNullOrWhiteSpace(alarm.Title) ? "Cue alarm" : alarm.Title;
        eventTitle.TextAlign = ContentAlignment.MiddleLeft;
        eventTitle.AutoEllipsis = true;
        sourceCaption.Text = alarm.SourceCaption;
        sourceCaption.Font = new Font("Segoe UI", 10);
        sourceCaption.ForeColor = Color.FromArgb(96, 115, 111);
        sourceCaption.TextAlign = ContentAlignment.MiddleLeft;
        sourceCaption.AutoEllipsis = true;
        sourceCaption.Visible = !string.IsNullOrWhiteSpace(alarm.SourceCaption);
        eventTime.Font = new Font("Segoe UI", 13, FontStyle.Bold);
        eventTime.ForeColor = Color.FromArgb(69, 102, 103);
        eventTime.TextAlign = ContentAlignment.MiddleLeft;
        long eventAt = alarm.EventAt > 0 ? alarm.EventAt : alarm.At;
        eventTime.Text = DateTimeOffset.FromUnixTimeMilliseconds(eventAt).ToLocalTime().ToString("ddd, d MMM · h:mm tt");
        location.Text = string.IsNullOrWhiteSpace(alarm.Location) ? "" : alarm.Location;
        location.Font = new Font("Segoe UI", 10);
        location.ForeColor = Color.FromArgb(69, 102, 103);
        location.TextAlign = ContentAlignment.MiddleLeft;
        location.AutoEllipsis = true;
        detailButton.Text = "Details  ⌄";
        detailButton.FlatStyle = FlatStyle.Flat;
        detailButton.FlatAppearance.BorderSize = 0;
        detailButton.BackColor = Color.Transparent;
        detailButton.ForeColor = Color.FromArgb(8, 127, 115);
        detailButton.Font = new Font("Segoe UI", 11, FontStyle.Bold);
        detailButton.TextAlign = ContentAlignment.MiddleLeft;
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
        detailText.BackColor = Color.FromArgb(235, 245, 241);
        detailText.BorderStyle = BorderStyle.None;
        detailText.Multiline = true;
        detailText.ReadOnly = true;
        detailText.ScrollBars = ScrollBars.Vertical;
        detailText.TabStop = false;
        detailText.Visible = false;
        card.Controls.AddRange([status, eventTitle, sourceCaption, eventTime, location, detailButton, detailText]);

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
            var snooze = MakeAction("Zzz", $"Snooze for {alarm.Snooze} minutes", false);
            var dismiss = MakeAction("×", "Dismiss alarm", true);
            snooze.Click += (_, _) => Finish("snooze");
            dismiss.Click += (_, _) => Finish("dismiss");
            actions.Controls.AddRange([snooze, dismiss]);
        }

        Controls.AddRange([brand, clock, card, actions]);
        Resize += (_, _) => LayoutContent();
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
            Color.FromArgb(249, 251, 250), Color.FromArgb(226, 241, 234), 90f);
        e.Graphics.FillRectangle(background, ClientRectangle);
        using var accent = new SolidBrush(Color.FromArgb(11, 149, 135));
        e.Graphics.FillRectangle(accent, 0, 0, ClientSize.Width, 6);
    }

    private static Button MakeAction(string text, string accessibleName, bool primary)
    {
        var button = new Button
        {
            Text = text, AccessibleName = accessibleName, Width = 110, Height = 62,
            FlatStyle = FlatStyle.Flat, Cursor = Cursors.Hand,
            BackColor = primary ? Color.FromArgb(11, 149, 135) : Color.White,
            ForeColor = primary ? Color.White : Color.FromArgb(8, 127, 115),
            Font = new Font("Segoe UI", primary ? 23 : 17, FontStyle.Bold)
        };
        button.FlatAppearance.BorderSize = primary ? 0 : 1;
        button.FlatAppearance.BorderColor = Color.FromArgb(205, 226, 219);
        new ToolTip().SetToolTip(button, accessibleName);
        return button;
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
        int width = Math.Min(610, Math.Max(400, ClientSize.Width - 64));
        int left = (ClientSize.Width - width) / 2;
        int detailHeight = Math.Clamp(ClientSize.Height - 420, 100, 240);
        int sourceHeight = sourceCaption.Visible ? 26 : 0;
        int cardHeight = detailsOpen ? 282 + sourceHeight + detailHeight : 282 + sourceHeight;
        int totalHeight = 58 + cardHeight + 94;
        int top = Math.Max(28, (ClientSize.Height - totalHeight) / 2);
        brand.SetBounds(left + 4, top, width / 2, 38);
        clock.SetBounds(left + width / 2, top, width / 2 - 4, 38);
        card.SetBounds(left, top + 58, width, cardHeight);
        using (var rounded = new GraphicsPath())
        {
            int radius = 36;
            rounded.AddArc(0, 0, radius, radius, 180, 90);
            rounded.AddArc(width - radius, 0, radius, radius, 270, 90);
            rounded.AddArc(width - radius, cardHeight - radius, radius, radius, 0, 90);
            rounded.AddArc(0, cardHeight - radius, radius, radius, 90, 90);
            rounded.CloseFigure();
            var oldRegion = card.Region;
            card.Region = new Region(rounded);
            oldRegion?.Dispose();
        }
        status.SetBounds(34, 22, width - 68, 24);
        eventTitle.SetBounds(32, 52, width - 64, 102);
        sourceCaption.SetBounds(34, 156, width - 68, 24);
        eventTime.SetBounds(34, 158 + sourceHeight, width - 68, 30);
        location.SetBounds(34, 192 + sourceHeight, width - 68, 24);
        detailButton.SetBounds(32, 226 + sourceHeight, 150, 38);
        detailText.SetBounds(34, 276 + sourceHeight, width - 68, detailHeight - 18);
        actions.SetBounds(left, card.Bottom + 16, width, 76);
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
