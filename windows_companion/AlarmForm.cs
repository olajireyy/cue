using System.Media;
using System.Reflection;

namespace Cue.Companion;

internal sealed class AlarmForm : Form
{
    private readonly AlarmEntry alarm;
    private readonly Action<AlarmEntry, string> completed;
    private readonly byte[]? customSound;
    private readonly System.Windows.Forms.Timer timeout = new();
    private SoundPlayer? player;
    private Stream? soundStream;
    private bool handled;

    public AlarmForm(AlarmEntry alarm, Action<AlarmEntry, string> completed, byte[]? customSound = null)
    {
        this.alarm = alarm;
        this.completed = completed;
        this.customSound = customSound;
        Text = alarm.Kind == "heads_up" ? "Cue advance alert" : "Cue alarm";
        BackColor = Color.FromArgb(16, 27, 45);
        ForeColor = Color.White;
        TopMost = true;
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(450, 320);
        Size = new Size(620, 400);
        if (alarm.Immersive) { FormBorderStyle = FormBorderStyle.None; WindowState = FormWindowState.Maximized; }

        var content = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(32), ColumnCount = 1, RowCount = 4 };
        content.RowStyles.Add(new RowStyle(SizeType.Percent, 22));
        content.RowStyles.Add(new RowStyle(SizeType.Percent, 32));
        content.RowStyles.Add(new RowStyle(SizeType.Percent, 24));
        content.RowStyles.Add(new RowStyle(SizeType.Percent, 22));
        content.Controls.Add(new Label { Text = alarm.Kind == "heads_up" ? "EVENT SOON" : "ALARM NOW", Dock = DockStyle.Fill, TextAlign = ContentAlignment.BottomCenter, ForeColor = Color.FromArgb(117, 223, 205), Font = new Font("Segoe UI", 13, FontStyle.Bold) }, 0, 0);
        content.Controls.Add(new Label { Text = alarm.Title, Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleCenter, ForeColor = Color.White, Font = new Font("Segoe UI", 27, FontStyle.Bold), AutoEllipsis = true }, 0, 1);
        content.Controls.Add(new Label { Text = alarm.Body, Dock = DockStyle.Fill, TextAlign = ContentAlignment.TopCenter, ForeColor = Color.Gainsboro, Font = new Font("Segoe UI", 12) }, 0, 2);
        var buttons = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.LeftToRight, WrapContents = false, AutoSize = false };
        if (alarm.Kind != "heads_up")
        {
            var snooze = new Button { Text = $"Snooze {alarm.Snooze}m", Width = 130, Height = 42 };
            snooze.Click += (_, _) => Finish("snooze");
            buttons.Controls.Add(snooze);
        }
        var dismiss = new Button { Text = alarm.Kind == "heads_up" ? "Got it" : "Dismiss", Width = 130, Height = 42 };
        dismiss.Click += (_, _) => Finish("dismiss");
        buttons.Controls.Add(dismiss);
        content.Controls.Add(buttons, 0, 3);
        Controls.Add(content);

        timeout.Interval = Math.Clamp(alarm.Duration, 5, 120) * 1000;
        timeout.Tick += (_, _) => Finish(alarm.Kind == "heads_up" || alarm.Retries >= alarm.MaxRetries ? "missed" : "auto_snooze");
        Shown += (_, _) => { PlaySound(); timeout.Start(); Activate(); };
        FormClosing += (_, _) => { if (!handled) { handled = true; completed(alarm, "dismiss"); } };
        FormClosed += (_, _) => { timeout.Stop(); timeout.Dispose(); player?.Stop(); player?.Dispose(); soundStream?.Dispose(); };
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
