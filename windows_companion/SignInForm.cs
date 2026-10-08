namespace Cue.Companion;

internal sealed class SignInForm : Form
{
    private readonly CueApi api;
    private readonly TextBox username = new() { PlaceholderText = "Email or username", Dock = DockStyle.Fill };
    private readonly TextBox password = new() { PlaceholderText = "Password", UseSystemPasswordChar = true, Dock = DockStyle.Fill };
    private readonly Button signIn = new() { Text = "Sign in", Dock = DockStyle.Fill, Height = 38 };
    public long AccountId { get; private set; }

    public SignInForm(CueApi api)
    {
        this.api = api;
        Text = "Sign in to Cue";
        Width = 400;
        Height = 235;
        MinimumSize = new Size(350, 210);
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        var layout = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(18), RowCount = 4, ColumnCount = 1 };
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 42));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 42));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 46));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.Controls.Add(username, 0, 0);
        layout.Controls.Add(password, 0, 1);
        layout.Controls.Add(signIn, 0, 2);
        layout.Controls.Add(new Label { Text = "Cue stores an encrypted sign-in session on this Windows account. Your password is not saved.", Dock = DockStyle.Fill, AutoSize = false, ForeColor = Color.DimGray }, 0, 3);
        Controls.Add(layout);
        AcceptButton = signIn;
        signIn.Click += async (_, _) => await SignInAsync();
    }

    private async Task SignInAsync()
    {
        if (string.IsNullOrWhiteSpace(username.Text) || password.Text.Length == 0) return;
        signIn.Enabled = false;
        signIn.Text = "Signing in…";
        try
        {
            AccountId = await api.SignInAsync(username.Text.Trim(), password.Text);
            password.Clear();
            DialogResult = DialogResult.OK;
            Close();
        }
        catch (Exception error)
        {
            MessageBox.Show(this, error.Message, "Could not sign in", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        finally
        {
            signIn.Enabled = true;
            signIn.Text = "Sign in";
        }
    }
}
