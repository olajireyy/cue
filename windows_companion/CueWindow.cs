using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace Cue.Companion;

internal sealed class CueWindow : Form
{
    private const string Origin = "https://cue-nb8t.onrender.com/";
    private readonly WebView2 browser = new() { Dock = DockStyle.Fill };
    private readonly Label status = new() { Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleCenter,
        Text = "Opening Cue…", Font = new Font("Segoe UI", 13), ForeColor = Color.FromArgb(32, 64, 69), BackColor = Color.FromArgb(247, 251, 250) };
    private readonly System.Windows.Forms.Timer sessionTimer = new() { Interval = 5_000 };
    private readonly CompanionState savedState;
    private string observedSession = "";
    private string observedCsrf = "";
    private bool closingForQuit;
    private bool promptedForTray;
    private bool checkingSession;

    public event Func<string, string, Task<bool>>? SessionChanged;
    public event Action? SyncRequested;
    public event Action<string, AlarmPlaybackPreferences>? PreviewRequested;

    public CueWindow(CompanionState savedState)
    {
        this.savedState = savedState;
        Text = "Cue";
        Icon = Icon.ExtractAssociatedIcon(Environment.ProcessPath ?? "") ?? SystemIcons.Application;
        Width = 1180;
        Height = 800;
        MinimumSize = new Size(420, 480);
        StartPosition = FormStartPosition.CenterScreen;
        var toolbar = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 54, BackColor = Color.FromArgb(247, 251, 250), Padding = new Padding(10, 9, 10, 8) };
        var back = new Button { Text = "←", Width = 38, Height = 34, AccessibleName = "Back" };
        var reload = new Button { Text = "⟳", Width = 38, Height = 34, AccessibleName = "Reload" };
        var external = new Button { Text = "Open in browser ↗", AutoSize = true, Height = 34, Padding = new Padding(10, 0, 10, 0) };
        foreach (var button in new[] { back, reload, external })
        {
            button.FlatStyle = FlatStyle.Flat;
            button.FlatAppearance.BorderSize = 0;
            button.BackColor = Color.FromArgb(231, 245, 242);
            button.ForeColor = Color.FromArgb(13, 94, 91);
            button.Font = new Font("Segoe UI", 9, FontStyle.Bold);
            button.Margin = new Padding(2, 0, 6, 0);
        }
        back.Click += (_, _) => { if (browser.CanGoBack) browser.GoBack(); };
        reload.Click += (_, _) => { if (browser.CoreWebView2 is null) _ = InitializeAsync(); else browser.Reload(); };
        external.Click += (_, _) => OpenInBrowser();
        toolbar.Controls.AddRange([back, reload, external]);
        Controls.Add(browser);
        Controls.Add(status);
        Controls.Add(toolbar);
        browser.Visible = false;
        Shown += async (_, _) => await InitializeAsync();
        sessionTimer.Tick += async (_, _) => await CheckSessionAsync();
        FormClosing += (_, args) =>
        {
            if (closingForQuit) return;
            args.Cancel = true;
            Hide();
            if (!promptedForTray)
            {
                promptedForTray = true;
                MessageBox.Show("Cue is still running in the notification area so saved alarms can ring. Use the tray icon to reopen or quit.",
                    "Cue is running", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
        };
    }

    private async Task InitializeAsync()
    {
        if (browser.CoreWebView2 is not null) return;
        try
        {
            string folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Cue", "Desktop", "WebView2");
            Directory.CreateDirectory(folder);
            var environment = await CoreWebView2Environment.CreateAsync(null, folder);
            await browser.EnsureCoreWebView2Async(environment);
            var core = browser.CoreWebView2 ?? throw new InvalidOperationException("The Windows web view did not initialize.");
            core.Settings.UserAgent += $" CueDesktop/{typeof(CueWindow).Assembly.GetName().Version?.ToString(3) ?? "0.2.10"}";
            core.WebMessageReceived += (_, args) =>
            {
                if (!Uri.TryCreate(args.Source, UriKind.Absolute, out var source) ||
                    !string.Equals(source.GetLeftPart(UriPartial.Authority), Origin.TrimEnd('/'), StringComparison.OrdinalIgnoreCase)) return;
                try
                {
                    using var message = System.Text.Json.JsonDocument.Parse(args.WebMessageAsJson);
                    if (!message.RootElement.TryGetProperty("type", out var type)) return;
                    if (type.GetString() == "cue:sync") SyncRequested?.Invoke();
                    else if (type.GetString() == "cue:preview" &&
                        message.RootElement.TryGetProperty("kind", out var kind) &&
                        kind.GetString() is "alarm" or "heads_up")
                    {
                        var options = message.RootElement.TryGetProperty("options", out var value)
                            ? System.Text.Json.JsonSerializer.Deserialize<AlarmPlaybackPreferences>(value.GetRawText())
                            : null;
                        PreviewRequested?.Invoke(kind.GetString()!, (options ?? new()).Safe());
                    }
                }
                catch (System.Text.Json.JsonException) { /* Ignore unrelated web messages. */ }
            };
            var manager = core.CookieManager;
            var existing = await manager.GetCookiesAsync(Origin);
            if (!savedState.BrowserProfileInitialized && !existing.Any(cookie => cookie.Name == "sessionid") && savedState.SessionId.Length > 0)
            {
                AddCookie(manager, "sessionid", savedState.SessionId, true);
                if (savedState.CsrfToken.Length > 0) AddCookie(manager, "csrftoken", savedState.CsrfToken, false);
            }
            if (!savedState.BrowserProfileInitialized)
            {
                savedState.BrowserProfileInitialized = true;
                SecureStore.Save(savedState);
            }
            core.NavigationCompleted += async (_, args) =>
            {
                status.Visible = !args.IsSuccess;
                status.Text = args.IsSuccess ? "" : "Cue could not load. Check your connection, then choose Reload. Saved alarms can still ring.";
                browser.Visible = args.IsSuccess;
                await CheckSessionAsync();
            };
            core.NewWindowRequested += (_, args) =>
            {
                args.Handled = true;
                if (Uri.TryCreate(args.Uri, UriKind.Absolute, out var target) && target.Scheme == "https")
                    System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(target.ToString()) { UseShellExecute = true });
            };
            browser.Source = new Uri(Origin);
            sessionTimer.Start();
        }
        catch (Exception)
        {
            status.Text = "Cue could not open here. Try restarting the app, or open Cue in your browser.";
            browser.Visible = false;
        }
    }

    private static void AddCookie(CoreWebView2CookieManager manager, string name, string value, bool httpOnly)
    {
        var cookie = manager.CreateCookie(name, value, "cue-nb8t.onrender.com", "/");
        cookie.IsSecure = true;
        cookie.IsHttpOnly = httpOnly;
        manager.AddOrUpdateCookie(cookie);
    }

    private async Task CheckSessionAsync()
    {
        if (browser.CoreWebView2 is null || SessionChanged is null || checkingSession) return;
        checkingSession = true;
        try
        {
            var cookies = await browser.CoreWebView2.CookieManager.GetCookiesAsync(Origin);
            string session = cookies.FirstOrDefault(cookie => cookie.Name == "sessionid")?.Value ?? "";
            string csrf = cookies.FirstOrDefault(cookie => cookie.Name == "csrftoken")?.Value ?? "";
            if (session == observedSession && csrf == observedCsrf) return;
            if (await SessionChanged(session, csrf))
            {
                observedSession = session;
                observedCsrf = csrf;
            }
        }
        catch { /* Retry cookie/session reconciliation at the next local check. */ }
        finally { checkingSession = false; }
    }

    public void ShowCue()
    {
        if (InvokeRequired) { BeginInvoke((Action)ShowCue); return; }
        if (IsDisposed) return;
        ShowInTaskbar = true;
        WindowState = FormWindowState.Normal;
        if (!Visible) Show();
        BringToFront();
        Activate();
        // Windows may deny a normal foreground request from a notification-area
        // click. A brief topmost pulse makes the already-running window visible.
        TopMost = true;
        TopMost = false;
        Focus();
    }

    public void ShowInbox()
    {
        ShowCue();
        browser.CoreWebView2?.Navigate(Origin + "inbox?tab=review");
    }

    public void ShowUrl(string relativeOrAbsolute)
    {
        ShowCue();
        if (browser.CoreWebView2 is not null)
        {
            string path = relativeOrAbsolute.TrimStart('/');
            string target = relativeOrAbsolute.StartsWith("http://", StringComparison.OrdinalIgnoreCase) ||
                            relativeOrAbsolute.StartsWith("https://", StringComparison.OrdinalIgnoreCase)
                ? relativeOrAbsolute
                : Origin + path;
            browser.CoreWebView2?.Navigate(target);
        }
    }

    public static void OpenInBrowser() => System.Diagnostics.Process.Start(
        new System.Diagnostics.ProcessStartInfo(Origin) { UseShellExecute = true });

    public void Quit()
    {
        sessionTimer.Stop();
        sessionTimer.Dispose();
        closingForQuit = true;
        Close();
    }
}
