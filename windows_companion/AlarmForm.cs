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
    private readonly Label detailText = new();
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
        BackColor = Color.FromArgb(12, 27, 31);
        ForeColor = Color.White;
        Font = new Font("Segoe UI", 11);
        DoubleBuffered = true;
        TopMost = true;
        ShowInTaskbar = true;
        StartPosition = FormStartPosition.Manual;
        MinimumSize = new Size(560, 600);
        Size = new Size(700, 720);
        var area = Screen.FromPoint(Cursor.Position).WorkingArea;
        Location = new Point(area.Left + (area.Width - Width) / 2, area.Top + (area.Height - Height) / 2);
        if (alarm.Immersive)
        {
            FormBorderStyle = FormBorderStyle.None;
            Bounds = Screen.FromPoint(Cursor.Position).Bounds;
        }

        var brand = MakeLabel("CUE", 16, FontStyle.Bold, Color.FromArgb(149, 242, 216));
        var status = MakeLabel(headsUp ? "EVENT SOON" : "ALARM · NOW", 11, FontStyle.Bold, Color.FromArgb(149, 242, 216));
        clock.Font = new Font("Segoe UI Light", 64, FontStyle.Regular);
        clock.ForeColor = Color.White;
        clock.TextAlign = ContentAlignment.MiddleCenter;
        date.Font = new Font("Segoe UI", 12);
        date.ForeColor = Color.FromArgb(175, 202, 204);
        date.TextAlign = ContentAlignment.MiddleCenter;

        card.BackColor = Color.FromArgb(24, 54, 57);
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
        eventTitle.ForeColor = Color.White;
        eventTitle.Text = string.IsNullOrWhiteSpace(alarm.Title) ? "Cue alarm" : alarm.Title;
        eventTitle.TextAlign = ContentAlignment.MiddleCenter;
        eventTitle.AutoEllipsis = true;
        eventTime.Font = new Font("Segoe UI", 11);
        eventTime.ForeColor = Color.FromArgb(180, 214, 210);
        eventTime.TextAlign = ContentAlignment.MiddleCenter;
        long eventAt = alarm.EventAt > 0 ? alarm.EventAt : alarm.At;
        eventTime.Text = DateTimeOffset.FromUnixTimeMilliseconds(eventAt).ToLocalTime().ToString("ddd, d MMM · h:mm tt");
        detailButton.Text = "Details  ⌄";
        detailButton.FlatStyle = FlatStyle.Flat;
        detailButton.FlatAppearance.BorderSize = 0;
        detailButton.BackColor = Color.Transparent;
        detailButton.ForeColor = Color.FromArgb(149, 242, 216);
        detailButton.Font = new Font("Segoe UI", 11, FontStyle.Bold);
        detailButton.Cursor = Cursors.Hand;
        detailButton.Click += (_, _) =>
        {
            detailsOpen = !detailsOpen;
            detailText.Visible = detailsOpen;
            detailButton.Text = detailsOpen ? "Hide details  ⌃" : "Details  ⌄";
            LayoutContent();
        };
        detailText.Text = string.IsNullOrWhiteSpace(alarm.Body) ? "No additional details." : alarm.Body;
        detailText.Font = new Font("Segoe UI", 11);
        detailText.ForeColor = Color.FromArgb(219, 237, 234);
        detailText.TextAlign = ContentAlignment.TopCenter;
        detailText.Visible = false;
        card.Controls.AddRange([eventTitle, eventTime, detailButton, detailText]);

        actions.BackColor = Color.Transparent;
        if (headsUp)
        {
            var gotIt = MakeAction("Got it", "Got it", false);
            gotIt.Width = 190;
            gotIt.Click += (_, _) => Finish("dismiss");
            actions.Controls.Add(gotIt);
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
            Color.FromArgb(22, 65, 61), Color.FromArgb(9, 22, 29), 90f);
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
            BackColor = primary ? Color.FromArgb(149, 242, 216) : Color.FromArgb(31, 79, 76),
            ForeColor = primary ? Color.FromArgb(13, 44, 46) : Color.White,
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

    private void LayoutContent()
    {
        if (IsDisposed || Controls.Count == 0) return;
        int width = Math.Min(560, Math.Max(400, ClientSize.Width - 64));
        int left = (ClientSize.Width - width) / 2;
        int top = Math.Max(32, (ClientSize.Height - (detailsOpen ? 650 : 570)) / 2);
        Controls["brand"]?.SetBounds(left, top, width, 32);
        Controls["status"]?.SetBounds(left, top + 46, width, 28);
        clock.SetBounds(left, top + 80, width, 116);
        date.SetBounds(left, top + 188, width, 34);
        int cardHeight = detailsOpen ? 226 : 165;
        card.SetBounds(left, top + 240, width, cardHeight);
        eventTitle.SetBounds(24, 18, width - 48, 62);
        eventTime.SetBounds(24, 80, width - 48, 28);
        detailButton.SetBounds((width - 150) / 2, 116, 150, 36);
        detailText.SetBounds(28, 160, width - 56, 54);
        actions.SetBounds(left, card.Bottom + 32, width, 76);
        if (actions.Controls.Count == 1)
            actions.Controls[0].Location = new Point((width - actions.Controls[0].Width) / 2, 5);
        else
        {
            actions.Controls[0].Location = new Point(width / 2 - 126, 5);
            actions.Controls[1].Location = new Point(width / 2 + 16, 5);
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
