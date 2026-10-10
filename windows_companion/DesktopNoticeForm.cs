namespace Cue.Companion;

internal sealed class DesktopNoticeAction
{
    public string Label { get; }
    public Action OnClick { get; }
    public bool IsPrimary { get; }

    public DesktopNoticeAction(string label, Action onClick, bool isPrimary = false)
    {
        Label = label;
        OnClick = onClick;
        IsPrimary = isPrimary;
    }
}

internal sealed class DesktopNoticeForm : Form
{
    private readonly TimedNoticeSound audio;
    protected override bool ShowWithoutActivation => true;

    public DesktopNoticeForm(string title, string body, Action openCue, string sound = "silent", int duration = 0, byte[]? customSound = null)
        : this(title, body, [
            new DesktopNoticeAction("Open Cue", openCue, isPrimary: true),
            new DesktopNoticeAction("Got it", () => { })
        ], sound, duration, customSound)
    {
    }

    public DesktopNoticeForm(string title, string body, IEnumerable<DesktopNoticeAction> actions, string sound = "silent", int duration = 0, byte[]? customSound = null)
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
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 32));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 44));
        layout.Controls.Add(new Label {
            Text = title, Dock = DockStyle.Fill,
            Font = new Font("Segoe UI", 11, FontStyle.Bold),
            ForeColor = Color.FromArgb(8, 136, 123),
            AutoEllipsis = true
        }, 0, 0);
        layout.Controls.Add(new Label {
            Text = body, Dock = DockStyle.Fill,
            Font = new Font("Segoe UI", 11),
            ForeColor = Color.FromArgb(25, 45, 44),
            AutoEllipsis = false
        }, 0, 1);

        var actionList = actions.ToList();
        var actionsPanel = new FlowLayoutPanel {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.RightToLeft,
            WrapContents = false,
            Margin = Padding.Empty
        };

        foreach (var action in actionList.AsEnumerable().Reverse())
        {
            var btn = new Button
            {
                Text = action.Label,
                AutoSize = true,
                MinimumSize = new Size(78, 32),
                Height = 32,
                FlatStyle = FlatStyle.Flat,
                BackColor = action.IsPrimary ? Color.FromArgb(12, 151, 137) : Color.FromArgb(229, 245, 241),
                ForeColor = action.IsPrimary ? Color.White : Color.FromArgb(9, 98, 90),
                Margin = new Padding(6, 4, 0, 4),
            };
            btn.FlatAppearance.BorderSize = 0;
            btn.Click += (_, _) =>
            {
                action.OnClick();
                Close();
            };
            actionsPanel.Controls.Add(btn);
        }

        layout.Controls.Add(actionsPanel, 0, 2);
        Controls.Add(layout);
    }
}
