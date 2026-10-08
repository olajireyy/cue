namespace Cue.Companion;

internal sealed class DesktopNoticeForm : Form
{
    public DesktopNoticeForm(string title, string body, Action openCue)
    {
        Text = title;
        Icon = Icon.ExtractAssociatedIcon(Environment.ProcessPath ?? "") ?? SystemIcons.Application;
        TopMost = true;
        ShowInTaskbar = true;
        StartPosition = FormStartPosition.Manual;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        MinimizeBox = false;
        Size = new Size(450, 225);
        MinimumSize = Size;
        BackColor = Color.FromArgb(247, 251, 250);
        ForeColor = Color.FromArgb(16, 42, 45);
        var area = Screen.FromPoint(Cursor.Position).WorkingArea;
        Location = new Point(area.Right - Width - 18, area.Bottom - Height - 18);

        var layout = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(18), RowCount = 3, ColumnCount = 1 };
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 35));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 45));
        layout.Controls.Add(new Label { Text = title, Dock = DockStyle.Fill, Font = new Font("Segoe UI", 13, FontStyle.Bold), AutoEllipsis = true }, 0, 0);
        layout.Controls.Add(new TextBox { Text = body, Dock = DockStyle.Fill, Font = new Font("Segoe UI", 10),
            Multiline = true, ReadOnly = true, WordWrap = true, BorderStyle = BorderStyle.None,
            BackColor = BackColor, ForeColor = ForeColor, TabStop = false }, 0, 1);
        var actions = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.RightToLeft, WrapContents = false };
        var open = new Button { Text = "Open Cue", Width = 105, Height = 34 };
        open.Click += (_, _) => { openCue(); Close(); };
        var close = new Button { Text = "Close", Width = 85, Height = 34 };
        close.Click += (_, _) => Close();
        actions.Controls.Add(open);
        actions.Controls.Add(close);
        layout.Controls.Add(actions, 0, 2);
        Controls.Add(layout);
        Shown += (_, _) => WindowsAttention.Show(this);
    }
}
