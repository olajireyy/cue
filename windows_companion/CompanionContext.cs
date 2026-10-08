using Microsoft.Win32;
using System.Net.NetworkInformation;

namespace Cue.Companion;

internal sealed class CompanionContext : ApplicationContext
{
    private const string StartupName = "Cue";
    private readonly CompanionState state;
    private readonly CueApi api = new();
    private readonly CueWindow window;
    private readonly NotifyIcon tray;
    private readonly System.Windows.Forms.Timer timer = new() { Interval = 5000 };
    private readonly ToolStripMenuItem startupItem;
    private readonly List<AlarmForm> windows = [];
    private DateTime nextSync = DateTime.MinValue;
    private bool syncing;
    private bool sessionWarningShown;
    private bool browserSessionPending;
    private volatile bool wakeSync;
    private bool revertingStartup;

    public CompanionContext()
    {
        state = SecureStore.Load();
        api.Restore(state);
        window = new CueWindow(state);
        window.SessionChanged += OnBrowserSessionChangedAsync;
        window.SyncRequested += () => { nextSync = DateTime.MinValue; _ = SyncAsync(); };
        startupItem = new ToolStripMenuItem("Start when I sign in to Windows") { CheckOnClick = true, Checked = IsStartupEnabled() };
        startupItem.CheckedChanged += (_, _) => { if (!revertingStartup) SetStartup(startupItem.Checked); };
        var menu = new ContextMenuStrip();
        menu.Items.Add("Open Cue", null, (_, _) => window.ShowCue());
        menu.Items.Add("Open in browser", null, (_, _) => CueWindow.OpenInBrowser());
        menu.Items.Add("Sync now", null, async (_, _) => await SyncAsync(true));
        menu.Items.Add(startupItem);
        menu.Items.Add("Quit", null, (_, _) => ExitThread());
        tray = new NotifyIcon { Icon = Icon.ExtractAssociatedIcon(Environment.ProcessPath ?? "") ?? SystemIcons.Application,
            Text = "Cue", ContextMenuStrip = menu, Visible = true };
        tray.DoubleClick += (_, _) => window.ShowCue();
        tray.BalloonTipClicked += (_, _) => window.ShowCue();
        timer.Tick += async (_, _) =>
        {
            if (wakeSync) { wakeSync = false; nextSync = DateTime.MinValue; }
            if (!browserSessionPending) FireDue();
            if (DateTime.UtcNow >= nextSync) await SyncAsync();
        };
        timer.Start();
        NetworkChange.NetworkAvailabilityChanged += OnNetworkChanged;
        SystemEvents.PowerModeChanged += OnPowerModeChanged;
        window.Show();
    }

    private async Task<bool> OnBrowserSessionChangedAsync(string session, string csrf)
    {
        browserSessionPending = session.Length > 0 && session != state.SessionId;
        if (session.Length == 0)
        {
            if (state.SessionId.Length > 0) SignOutLocal();
            browserSessionPending = false;
            return true;
        }
        if (session == state.SessionId)
        {
            if (csrf != state.CsrfToken) { state.CsrfToken = csrf; api.Restore(state); SecureStore.Save(state); }
            return true;
        }
        api.AdoptBrowserSession(session, csrf);
        long owner;
        try { owner = await api.GetOwnerAsync(); }
        catch { api.Restore(state); return false; }
        // Account switches must not retain another owner's offline alarms.
        if (state.Owner != owner) ClearLocalAlarms();
        state.Owner = owner;
        state.SessionId = session;
        state.CsrfToken = csrf;
        sessionWarningShown = false;
        SecureStore.Save(state);
        browserSessionPending = false;
        nextSync = DateTime.MinValue;
        _ = SyncAsync(true);
        return true;
    }

    private void ClearLocalAlarms()
    {
        foreach (var window in windows.ToArray()) window.StopWithoutAction();
        state.Alarms.Clear(); state.PendingActions.Clear();
        state.FiredRevisions.Clear(); state.SeenNotifications.Clear();
        state.NotificationBaselineReady = false;
        state.CachedSounds.Clear();
    }

    private void SignOutLocal()
    {
        ClearLocalAlarms();
        state.SessionId = state.CsrfToken = "";
        state.Owner = 0;
        SecureStore.Save(state);
        api.Restore(state);
    }

    private async Task SyncAsync(bool showResult = false)
    {
        if (syncing || browserSessionPending || state.SessionId.Length == 0) return;
        syncing = true;
        nextSync = DateTime.UtcNow.AddMinutes(5);
        try
        {
            while (state.PendingActions.Count > 0)
            {
                await api.SendActionAsync(state.PendingActions[0]);
                state.PendingActions.RemoveAt(0);
                SecureStore.Save(state);
            }
            AlarmSnapshot snapshot = await api.GetAlarmsAsync();
            if (snapshot.Owner != state.Owner) throw new InvalidOperationException("The server account differs from the saved Cue account. Sign out before switching users.");
            state.Alarms = snapshot.Alarms;
            foreach (string sound in state.Alarms.Select(alarm => alarm.Sound).Where(sound => sound.StartsWith("custom_", StringComparison.Ordinal)).Distinct())
            {
                if (!state.CachedSounds.ContainsKey(sound))
                    try { state.CachedSounds[sound] = await api.GetSoundAsync(sound); }
                    catch { /* Fall back to the bundled sound until the next sync. */ }
            }
            state.CachedSounds = state.CachedSounds.Where(item => state.Alarms.Any(alarm => alarm.Sound == item.Key))
                .ToDictionary(item => item.Key, item => item.Value);
            state.FiredRevisions.IntersectWith(state.Alarms.Select(Revision));
            if (state.NotificationBaselineReady || state.SeenNotifications.Count > 0)
            {
                int newlyDetected = snapshot.ActiveNotifications.Count(id => !state.SeenNotifications.Contains(id));
                if (newlyDetected > 0) tray.ShowBalloonTip(5000, "New Cue items", $"{newlyDetected} item(s) need attention. Open Cue for actions.", ToolTipIcon.Info);
            }
            state.SeenNotifications = snapshot.ActiveNotifications.ToHashSet();
            state.NotificationBaselineReady = true;
            api.SaveCookies(state);
            SecureStore.Save(state);
            sessionWarningShown = false;
            if (showResult) tray.ShowBalloonTip(3000, "Cue synchronized", $"{state.Alarms.Count} upcoming alert(s) saved on this PC.", ToolTipIcon.Info);
        }
        catch (Exception error)
        {
            nextSync = DateTime.UtcNow.AddMinutes(1);
            if (showResult || (error is UnauthorizedAccessException && !sessionWarningShown))
                tray.ShowBalloonTip(6000, "Cue sync delayed", error is UnauthorizedAccessException
                    ? "Sign in to Cue again to sync. Saved alarms can still ring offline."
                    : "Check your connection and retry. Saved alarms can still ring offline.", ToolTipIcon.Warning);
            if (error is UnauthorizedAccessException) sessionWarningShown = true;
        }
        finally { syncing = false; }
    }

    private static string Revision(AlarmEntry alarm) => $"{alarm.Id}:{alarm.At}";

    private void FireDue()
    {
        long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        foreach (var alarm in state.Alarms.ToArray())
        {
            string revision = Revision(alarm);
            if (alarm.At > now || state.FiredRevisions.Contains(revision)) continue;
            state.FiredRevisions.Add(revision);
            SecureStore.Save(state);
            if (now - alarm.At > TimeSpan.FromMinutes(15).TotalMilliseconds) continue;
            if (alarm.Kind == "reminder")
            {
                tray.ShowBalloonTip(6000, "Cue reminder", alarm.Title + " — " + alarm.Body, ToolTipIcon.Info);
                QueueAction(alarm, "dismiss");
                continue;
            }
            state.CachedSounds.TryGetValue(alarm.Sound, out byte[]? clip);
            var window = new AlarmForm(alarm, QueueAction, clip);
            windows.Add(window);
            window.FormClosed += (_, _) => windows.Remove(window);
            window.Show();
        }
    }

    private void QueueAction(AlarmEntry alarm, string action)
    {
        long expected = alarm.At;
        long target = expected;
        if (action is "snooze" or "auto_snooze")
        {
            target = DateTimeOffset.UtcNow.AddMinutes(Math.Clamp(alarm.Snooze, 1, 1440)).ToUnixTimeMilliseconds();
            alarm.At = target;
            if (action == "auto_snooze") alarm.Retries++;
        }
        else state.Alarms.RemoveAll(item => item.Id == alarm.Id);
        state.PendingActions.Add(new PendingAction { AlarmId = alarm.Id, ExpectedAt = expected, TargetAt = target, Action = action });
        SecureStore.Save(state);
        _ = SyncAsync();
    }

    private static bool IsStartupEnabled()
    {
        string? executable = Environment.ProcessPath;
        if (string.IsNullOrEmpty(executable)) return false;
        using var key = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run");
        return key?.GetValue(StartupName) is string value && value == $"\"{executable}\"";
    }

    private void SetStartup(bool enabled)
    {
        try
        {
            string executable = Environment.ProcessPath ?? "";
            if (enabled && !string.Equals(Path.GetFileName(executable), "Cue.exe", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Run the installed Cue.exe before enabling Windows sign-in startup.");
            using var key = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run", true);
            if (enabled) key.SetValue(StartupName, $"\"{executable}\"");
            else key.DeleteValue(StartupName, false);
            state.StartAtLogin = enabled;
            SecureStore.Save(state);
        }
        catch (Exception)
        {
            revertingStartup = true;
            startupItem.Checked = IsStartupEnabled();
            revertingStartup = false;
            tray.ShowBalloonTip(5000, "Startup setting not saved", "Open the installed Cue app and try again.", ToolTipIcon.Warning);
        }
    }

    private void OnNetworkChanged(object? sender, NetworkAvailabilityEventArgs args)
    {
        if (args.IsAvailable) wakeSync = true;
    }

    private void OnPowerModeChanged(object? sender, PowerModeChangedEventArgs args)
    {
        if (args.Mode == PowerModes.Resume) wakeSync = true;
    }

    protected override void ExitThreadCore()
    {
        timer.Stop(); timer.Dispose();
        NetworkChange.NetworkAvailabilityChanged -= OnNetworkChanged;
        SystemEvents.PowerModeChanged -= OnPowerModeChanged;
        foreach (var window in windows.ToArray()) window.StopWithoutAction();
        window.Quit();
        tray.Visible = false; tray.Dispose(); api.Dispose();
        base.ExitThreadCore();
    }
}
