using System.Drawing.Drawing2D;
using System.Media;
using System.Reflection;

namespace Cue.Companion;

internal sealed class AlarmForm : Form
{
    public long AlarmId => alarm.Id;
    public long ScheduledAt => alarm.At;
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
    private readonly TextBox detailText = new();
    private readonly Button detailButton = new();
    private readonly Panel surface = new();
    private readonly Panel iconTile = new();
    private readonly PictureBox brandIcon = new();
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
        MinimumSize = new Size(580, 650);
        Size = new Size(760, 720);
        var area = Screen.FromPoint(Cursor.Position).WorkingArea;
        Location = new Point(area.Left + (area.Width - Width) / 2, area.Top + (area.Height - Height) / 2);
        if (alarm.Immersive)
        {
            FormBorderStyle = FormBorderStyle.None;
            Bounds = Screen.FromPoint(Cursor.Position).Bounds;
        }

        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath) ?? Icon;
        brandIcon.Image = Icon?.ToBitmap();
        brandIcon.SizeMode = PictureBoxSizeMode.Zoom;
        brand.Text = "cue";
        brand.Font = new Font("Segoe UI", 18, FontStyle.Bold);
        brand.ForeColor = Color.FromArgb(23, 60, 58);
        brand.TextAlign = ContentAlignment.MiddleLeft;
        clock.Font = new Font("Segoe UI", 14, FontStyle.Bold);
        clock.ForeColor = Color.FromArgb(73, 99, 95);
        clock.TextAlign = ContentAlignment.MiddleRight;
        clockTimer.Tick += (_, _) => {
            clock.Text = DateTime.Now.ToString("h:mm tt");
            if (headsUp) status.Text = EventCountdown(alarm.EventAt).ToUpperInvariant();
        };
        clock.Text = DateTime.Now.ToString("h:mm tt");
        status.Text = headsUp ? EventCountdown(alarm.EventAt).ToUpperInvariant() : "ALARM NOW";
        status.Font = new Font("Segoe UI", 10, FontStyle.Bold);
        status.ForeColor = Color.FromArgb(8, 127, 115);
        status.TextAlign = ContentAlignment.MiddleLeft;

        surface.BackColor = Color.FromArgb(249, 251, 250);
        surface.Paint += (_, e) =>
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            using var outline = new Pen(Color.FromArgb(205, 226, 219), 1);
            using var path = new GraphicsPath();
            var bounds = new Rectangle(1, 1, surface.Width - 3, surface.Height - 3);
            path.AddArc(bounds.Left, bounds.Top, 44, 44, 180, 90);
            path.AddArc(bounds.Right - 44, bounds.Top, 44, 44, 270, 90);
            path.AddArc(bounds.Right - 44, bounds.Bottom - 44, 44, 44, 0, 90);
            path.AddArc(bounds.Left, bounds.Bottom - 44, 44, 44, 90, 90);
            path.CloseFigure();
            e.Graphics.DrawPath(outline, path);
        };
        iconTile.Paint += (_, e) =>
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            using var tile = new SolidBrush(Color.FromArgb(223, 243, 235));
            using var tilePath = RoundedRectangle(new Rectangle(0, 0, iconTile.Width - 1, iconTile.Height - 1), 16);
            e.Graphics.FillPath(tile, tilePath);
            using var bell = new Pen(Color.FromArgb(8, 127, 115), 2.4f) { StartCap = LineCap.Round, EndCap = LineCap.Round };
            e.Graphics.DrawArc(bell, 19, 17, 26, 28, 195, 150);
            e.Graphics.DrawLine(bell, 18, 42, 46, 42);
            e.Graphics.DrawArc(bell, 28, 44, 8, 5, 0, 180);
            e.Graphics.DrawArc(bell, 14, 13, 10, 11, 195, 100);
            e.Graphics.DrawArc(bell, 40, 13, 10, 11, 245, 100);
        };
        eventTitle.Font = new Font("Segoe UI", 30, FontStyle.Bold);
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
        detailText.Text = string.Join(Environment.NewLine + Environment.NewLine,
            new[] { alarm.Details, string.IsNullOrWhiteSpace(alarm.Location) ? "" : $"Location: {alarm.Location}" }
                .Where(value => !string.IsNullOrWhiteSpace(value)));
        if (string.IsNullOrWhiteSpace(detailText.Text)) detailText.Text = "No other details were saved for this event.";
        detailText.Font = new Font("Segoe UI", 11);
        detailText.ForeColor = Color.FromArgb(35, 70, 72);
        detailText.BackColor = Color.FromArgb(235, 245, 241);
        detailText.BorderStyle = BorderStyle.None;
        detailText.Multiline = true;
        detailText.ReadOnly = true;
        detailText.ScrollBars = ScrollBars.Vertical;
        detailText.TabStop = false;
        detailText.Visible = false;
        surface.Controls.AddRange([brandIcon, brand, clock, iconTile, status, eventTitle, sourceCaption, eventTime, detailButton, detailText, actions]);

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
            int currentSnooze = Math.Clamp(alarm.Snooze > 0 ? alarm.Snooze : 5, 1, 1440);
            var snoozeMinus = MakeAction("−", "Decrease snooze duration", false);
            snoozeMinus.Font = new Font("Segoe UI", 18, FontStyle.Bold);
            var snoozeButton = MakeAction($"Zzz {currentSnooze}m", $"Snooze for {currentSnooze} minutes", false);
            snoozeButton.Font = new Font("Segoe UI", 15, FontStyle.Bold);
            var snoozePlus = MakeAction("+", "Increase snooze duration", false);
            snoozePlus.Font = new Font("Segoe UI", 18, FontStyle.Bold);
            var dismiss = MakeAction("×", "Dismiss alarm", true);

            var tip = new ToolTip();
            snoozeMinus.Click += (_, _) =>
            {
                currentSnooze = currentSnooze <= 5 ? Math.Max(1, currentSnooze - 1) : currentSnooze - 5;
                snoozeButton.Text = $"Zzz {currentSnooze}m";
                snoozeButton.AccessibleName = $"Snooze for {currentSnooze} minutes";
                tip.SetToolTip(snoozeButton, $"Snooze for {currentSnooze} minutes");
            };
            snoozePlus.Click += (_, _) =>
            {
                currentSnooze = currentSnooze < 5 ? currentSnooze + 1 : Math.Min(1440, currentSnooze + 5);
                snoozeButton.Text = $"Zzz {currentSnooze}m";
                snoozeButton.AccessibleName = $"Snooze for {currentSnooze} minutes";
                tip.SetToolTip(snoozeButton, $"Snooze for {currentSnooze} minutes");
            };
            snoozeButton.Click += (_, _) =>
            {
                alarm.Snooze = currentSnooze;
                Finish("snooze");
            };
            dismiss.Click += (_, _) => Finish("dismiss");
            actions.Controls.AddRange([snoozeMinus, snoozeButton, snoozePlus, dismiss]);
        }

        Controls.Add(surface);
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

    private static GraphicsPath RoundedRectangle(Rectangle bounds, int radius)
    {
        var path = new GraphicsPath();
        int diameter = Math.Min(radius * 2, Math.Min(bounds.Width, bounds.Height));
        path.AddArc(bounds.Left, bounds.Top, diameter, diameter, 180, 90);
        path.AddArc(bounds.Right - diameter, bounds.Top, diameter, diameter, 270, 90);
        path.AddArc(bounds.Right - diameter, bounds.Bottom - diameter, diameter, diameter, 0, 90);
        path.AddArc(bounds.Left, bounds.Bottom - diameter, diameter, diameter, 90, 90);
        path.CloseFigure();
        return path;
    }

    private void LayoutContent()
    {
        if (IsDisposed || Controls.Count == 0) return;
        int width = Math.Min(700, ClientSize.Width - 24);
        int height = Math.Min(detailsOpen ? 700 : 620, ClientSize.Height - 24);
        if (width < 400 || height < 500) return;
        int left = (ClientSize.Width - width) / 2;
        int top = (ClientSize.Height - height) / 2;
        surface.SetBounds(left, top, width, height);
        using (var rounded = RoundedRectangle(new Rectangle(0, 0, width, height), 28))
        {
            var oldRegion = surface.Region;
            surface.Region = new Region(rounded);
            oldRegion?.Dispose();
        }
        int inset = 44;
        int contentWidth = width - inset * 2;
        brandIcon.SetBounds(inset, 26, 36, 36);
        brand.SetBounds(inset + 44, 26, 140, 36);
        clock.SetBounds(width - inset - 150, 26, 150, 36);
        iconTile.SetBounds(inset, 90, 64, 64);
        status.SetBounds(inset, 178, contentWidth, 23);
        eventTitle.SetBounds(inset, 210, contentWidth, 108);
        sourceCaption.SetBounds(inset, 326, contentWidth, 24);
        eventTime.SetBounds(inset, sourceCaption.Visible ? 366 : 344, contentWidth, 30);
        int detailsTop = detailsOpen ? height - 290 : height - 170;
        detailButton.SetBounds(inset - 8, detailsTop, 160, 38);
        detailText.SetBounds(inset, detailsTop + 44, contentWidth, 112);
        actions.SetBounds(inset, height - 96, contentWidth, 70);
        int gap = 12;
        int halfWidth = (contentWidth - gap) / 2;
        if (actions.Controls.Count <= 2)
        {
            for (int i = 0; i < actions.Controls.Count; i++)
            {
                var button = actions.Controls[i];
                button.SetBounds(i * (halfWidth + gap), 3, halfWidth, 62);
                using var buttonPath = RoundedRectangle(new Rectangle(0, 0, button.Width, button.Height), 16);
                var old = button.Region;
                button.Region = new Region(buttonPath);
                old?.Dispose();
            }
        }
        else if (actions.Controls.Count >= 4)
        {
            var btnMinus = actions.Controls[0];
            var btnSnooze = actions.Controls[1];
            var btnPlus = actions.Controls[2];
            var btnDismiss = actions.Controls[3];
            int stepWidth = 46;
            int stepGap = 6;
            int snoozeWidth = halfWidth - (stepWidth * 2 + stepGap * 2);
            btnMinus.SetBounds(0, 3, stepWidth, 62);
            btnSnooze.SetBounds(stepWidth + stepGap, 3, snoozeWidth, 62);
            btnPlus.SetBounds(stepWidth + stepGap + snoozeWidth + stepGap, 3, stepWidth, 62);
            btnDismiss.SetBounds(halfWidth + gap, 3, halfWidth, 62);
            for (int i = 0; i < actions.Controls.Count; i++)
            {
                var button = actions.Controls[i];
                using var buttonPath = RoundedRectangle(new Rectangle(0, 0, button.Width, button.Height), 16);
                var old = button.Region;
                button.Region = new Region(buttonPath);
                old?.Dispose();
            }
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
