namespace Cue.Companion;

internal sealed class DesktopNoticeForm : Form
{
    private readonly TimedNoticeSound audio;
    protected override bool ShowWithoutActivation => true;

    public DesktopNoticeForm(string title, string body, Action openCue, string sound = "silent", int duration = 0, byte[]? customSound = null)
    {
        audio = new TimedNoticeSound(duration);
        Shown += (_, _) => audio.Play(sound, customSound);
        FormClosed += (_, _) => audio.Dispose();
        Text = title;
        Icon = Icon.ExtractAssociatedIcon(Environment.ProcessPath ?? "") ?? SystemIcons.Application;
        TopMost = true;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.Manual;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        MinimizeBox = false;
        Size = new Size(500, 290);
        MinimumSize = Size;
        BackColor = Color.FromArgb(247, 251, 250);
        ForeColor = Color.FromArgb(16, 42, 45);
        var area = Screen.FromPoint(Cursor.Position).WorkingArea;
        Location = new Point(area.Right - Width - 18, area.Bottom - Height - 18);

        var layout = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(18, 14, 18, 12), RowCount = 3, ColumnCount = 1 };
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 30));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 44));
        layout.Controls.Add(new Label { Text = title, Dock = DockStyle.Fill,
            Font = new Font("Segoe UI", 11, FontStyle.Bold), ForeColor = Color.FromArgb(8, 136, 123) }, 0, 0);
        layout.Controls.Add(new Label { Text = body, Dock = DockStyle.Fill,
            Font = new Font("Segoe UI", 12), AutoEllipsis = false }, 0, 1);
        var actions = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.RightToLeft,
            WrapContents = false, Margin = Padding.Empty };
        var open = new Button { Text = "Open Cue", Width = 105, Height = 32,
            FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(12, 151, 137), ForeColor = Color.White };
        open.FlatAppearance.BorderSize = 0;
        open.Click += (_, _) => { openCue(); Close(); };
        var close = new Button { Text = "Got it", Width = 78, Height = 32,
            FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(229, 245, 241),
            ForeColor = Color.FromArgb(9, 98, 90) };
        close.FlatAppearance.BorderSize = 0;
        close.Click += (_, _) => Close();
        actions.Controls.Add(open);
        actions.Controls.Add(close);
        layout.Controls.Add(actions, 0, 2);
        Controls.Add(layout);
    }
}
