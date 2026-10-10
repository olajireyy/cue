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
    private readonly System.Windows.Forms.Timer timer = new() { Interval = 1000 };
    private readonly ToolStripMenuItem startupItem;
    private readonly List<AlarmForm> windows = [];
    private readonly List<ReminderNoticeForm> reminderWindows = [];
    private DesktopNoticeForm? notice;
    private DateTime nextSync = DateTime.MinValue;
    private DateTime nextRingingCheck = DateTime.MinValue;
    private DateTime nextActionRetry = DateTime.MinValue;
    private int actionFailureCount;
    private bool syncing;
    private bool sessionWarningShown;
    private bool browserSessionPending;
    private volatile bool wakeSync;
    private bool revertingStartup;
    private bool actionWarningShown;
    private string currentVersion = "";
    private DateTime nextCheck = DateTime.MinValue;
    private DateTime nextFullSync = DateTime.MinValue;
    private bool checking;

    public CompanionContext()
    {
        state = SecureStore.Load();
        api.Restore(state);
        window = new CueWindow(state);
        window.SessionChanged += OnBrowserSessionChangedAsync;
        window.SyncRequested += () => { currentVersion = ""; nextCheck = DateTime.MinValue; nextSync = DateTime.MinValue; _ = SyncAsync(); };
        window.PreviewRequested += (kind, options) => { if (kind == "heads_up") ShowTestAdvance(options); else ShowTestAlarm(options); };
        startupItem = new ToolStripMenuItem("Start when I sign in to Windows") { CheckOnClick = true, Checked = IsStartupEnabled() };
        startupItem.CheckedChanged += (_, _) => { if (!revertingStartup) SetStartup(startupItem.Checked); };
        var menu = new ContextMenuStrip();
        menu.Items.Add("Open Cue", null, (_, _) => window.ShowCue());
        menu.Items.Add("Open in browser", null, (_, _) => CueWindow.OpenInBrowser());
        menu.Items.Add("Sync now", null, async (_, _) => { currentVersion = ""; await SyncAsync(true); });
        menu.Items.Add("Test notification window", null, (_, _) => ShowNotice("Cue test notice", "Windows alert windows are ready while Cue runs in the tray.", withSound: true));
        menu.Items.Add("Test alarm window", null, (_, _) => ShowTestAlarm());
        menu.Items.Add("Test advance alert", null, (_, _) => ShowTestAdvance());
        menu.Items.Add("Test reminder notice", null, (_, _) => ShowTestReminder());
        menu.Items.Add(startupItem);
        menu.Items.Add("Quit", null, (_, _) => ExitThread());
        tray = new NotifyIcon { Icon = Icon.ExtractAssociatedIcon(Environment.ProcessPath ?? "") ?? SystemIcons.Application,
            Text = "Cue", ContextMenuStrip = menu, Visible = true };
        tray.DoubleClick += (_, _) => window.ShowCue();
        tray.BalloonTipClicked += (_, _) => window.ShowCue();
        timer.Tick += async (_, _) =>
        {
            if (wakeSync) { wakeSync = false; currentVersion = ""; nextCheck = DateTime.MinValue; nextSync = DateTime.MinValue; }
            if (!browserSessionPending) FireDue();
            if (windows.Count > 0 || reminderWindows.Count > 0)
            {
                if (DateTime.UtcNow >= nextRingingCheck)
                {
                    nextRingingCheck = DateTime.UtcNow.AddSeconds(2);
                    await SyncAsync();
                }
            }
            else if (DateTime.UtcNow >= nextCheck || DateTime.UtcNow >= nextSync) await CheckOrSyncAsync();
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
        state.PlaybackPreferences = new();
        nextActionRetry = DateTime.MinValue;
        actionFailureCount = 0;
        actionWarningShown = false;
        currentVersion = "";
        nextCheck = DateTime.MinValue;
        nextFullSync = DateTime.MinValue;
    }

    private void SignOutLocal()
    {
        ClearLocalAlarms();
        state.SessionId = state.CsrfToken = "";
        state.Owner = 0;
        SecureStore.Save(state);
        api.Restore(state);
    }

    private async Task CheckOrSyncAsync()
    {
        if (checking || syncing || browserSessionPending || state.SessionId.Length == 0) return;
        int interval = WindowsAttention.GetIdleTime() > TimeSpan.FromMinutes(5) ? 60 : 15;
        nextCheck = DateTime.UtcNow.AddSeconds(interval);

        if (string.IsNullOrEmpty(currentVersion) || DateTime.UtcNow >= nextFullSync)
        {
            await SyncAsync();
            return;
        }

        checking = true;
        try
        {
            var result = await api.CheckSyncAsync(currentVersion);
            if (result.Changed)
            {
                await SyncAsync();
            }
            else
            {
                if (!string.IsNullOrEmpty(result.Version)) currentVersion = result.Version;
            }
        }
        catch (Exception error)
        {
            nextCheck = DateTime.UtcNow.AddSeconds(15);
            if (error is UnauthorizedAccessException && !sessionWarningShown)
            {
                ShowNotice("Cue sync delayed", "Sign in to Cue again to sync. Saved alarms can still ring offline.");
                sessionWarningShown = true;
            }
        }
        finally
        {
            checking = false;
        }
    }

    private async Task SyncAsync(bool showResult = false)
    {
        if (syncing || browserSessionPending || state.SessionId.Length == 0) return;
        syncing = true;
        nextSync = DateTime.UtcNow.AddMinutes(5);
        try
        {
            Exception? actionError = null;
            while (state.PendingActions.Count > 0 && DateTime.UtcNow >= nextActionRetry)
            {
                try
                {
                    await api.SendActionAsync(state.PendingActions[0]);
                    state.PendingActions.RemoveAt(0);
                    SecureStore.Save(state);
                }
                catch (Exception error)
                {
                    actionError = error;
                    int delay = Math.Min(30, 1 << Math.Min(actionFailureCount, 5));
                    actionFailureCount++;
                    nextActionRetry = DateTime.UtcNow.AddMinutes(delay);
                    if (nextActionRetry < nextSync) nextSync = nextActionRetry;
                    break;
                }
            }
            if (state.PendingActions.Count == 0) { actionFailureCount = 0; nextActionRetry = DateTime.MinValue; }
            AlarmSnapshot snapshot = await api.GetAlarmsAsync();
            if (snapshot.Owner != state.Owner) throw new InvalidOperationException("The server account differs from the saved Cue account. Sign out before switching users.");
            state.Alarms = snapshot.Alarms;
            state.PlaybackPreferences = (snapshot.Preferences ?? new()).Safe();
            if (!string.IsNullOrEmpty(snapshot.Version)) currentVersion = snapshot.Version;
            nextFullSync = DateTime.UtcNow.AddMinutes(10);
            int checkInterval = WindowsAttention.GetIdleTime() > TimeSpan.FromMinutes(5) ? 60 : 15;
            nextCheck = DateTime.UtcNow.AddSeconds(checkInterval);
            // A delayed action must not restore an alarm that this PC already dismissed or snoozed.
            foreach (var pending in state.PendingActions)
            {
                if (pending.Action == "cancel_alarm" && pending.MeetingId > 0)
                {
                    state.Alarms.RemoveAll(item => item.Meeting == pending.MeetingId);
                    continue;
                }
                var alarm = state.Alarms.FirstOrDefault(item => item.Id == pending.AlarmId && item.At == pending.ExpectedAt);
                if (alarm is null) continue;
                if (pending.Action is "snooze" or "auto_snooze")
                {
                    alarm.At = pending.TargetAt;
                    if (pending.Action == "auto_snooze") alarm.Retries++;
                }
                else state.Alarms.Remove(alarm);
            }
            var neededSounds = state.Alarms.Select(alarm => alarm.Sound)
                .Concat([state.PlaybackPreferences.AlarmSound, state.PlaybackPreferences.NotificationSound])
                .Where(sound => sound.StartsWith("custom_", StringComparison.Ordinal)).Distinct().ToHashSet();
            foreach (string sound in neededSounds)
            {
                if (!state.CachedSounds.ContainsKey(sound))
                    try { state.CachedSounds[sound] = await api.GetSoundAsync(sound); }
                    catch { /* Fall back to the bundled sound until the next sync. */ }
            }
            state.CachedSounds = state.CachedSounds.Where(item => neededSounds.Contains(item.Key))
                .ToDictionary(item => item.Key, item => item.Value);
            var currentRevisions = state.Alarms.Select(Revision).ToHashSet();
            // Another device may have dismissed or rescheduled an alarm while this PC
            // was offline. A refreshed schedule must also stop an already ringing form.
            foreach (var ringing in windows.ToArray())
                if (ringing.AlarmId > 0 && !currentRevisions.Contains($"{ringing.AlarmId}:{ringing.ScheduledAt}"))
                    ringing.StopWithoutAction();
            foreach (var reminder in reminderWindows.ToArray())
                if (reminder.AlarmId > 0 && !currentRevisions.Contains($"{reminder.AlarmId}:{reminder.ScheduledAt}"))
                    reminder.StopWithoutAction();
            state.FiredRevisions.IntersectWith(currentRevisions);
            int newlyDetected = 0;
            if (state.NotificationBaselineReady || state.SeenNotifications.Count > 0)
            {
                newlyDetected = snapshot.ActiveNotifications.Count(id => !state.SeenNotifications.Contains(id));
                if (newlyDetected > 0)
                {
                    var previews = snapshot.NotificationPreviews.Where(item => !state.SeenNotifications.Contains(item.Id)).Take(2).ToList();
                    if (newlyDetected == 1 && previews.Count == 1)
                    {
                        var item = previews[0];
                        ShowPreviewNotice(item);
                    }
                    else if (previews.Count > 0)
                    {
                        string body = string.Join("\n", previews.Select(item =>
                        {
                            string summary = item.Kind == "needs_review"
                                ? item.Body.Split('·')[0].Trim()
                                : "";
                            string line = item.Title + (summary.Length > 0 ? ": " + summary : "");
                            return "• " + (line.Length > 140 ? line[..139] + "…" : line);
                        }));
                        if (newlyDetected > previews.Count) body += $"\n+{newlyDetected - previews.Count} more";
                        ShowNotice($"{newlyDetected} new updates", body, window.ShowInbox, true);
                    }
                    else ShowNotice($"{newlyDetected} new updates",
                        newlyDetected == 1 ? "One item needs your attention. Open Cue to review it."
                        : $"{newlyDetected} items need your attention. Open Cue to review them.", window.ShowInbox, true);
                }
            }
            state.SeenNotifications = snapshot.ActiveNotifications.ToHashSet();
            state.NotificationBaselineReady = true;
            api.SaveCookies(state);
            SecureStore.Save(state);
            sessionWarningShown = false;
            if (actionError is not null)
            {
                if (showResult || !actionWarningShown) ShowNotice("Cue is still syncing", $"{state.PendingActions.Count} alarm action(s) are waiting to be saved. Cue will retry.");
                actionWarningShown = true;
            }
            else if (state.PendingActions.Count == 0) actionWarningShown = false;
            if (showResult && actionError is null && newlyDetected == 0)
                ShowNotice(state.PendingActions.Count == 0 ? "Cue synchronized" : "Cue schedule updated",
                    state.PendingActions.Count == 0 ? $"{state.Alarms.Count} upcoming alert(s) saved on this PC."
                    : $"{state.Alarms.Count} upcoming alert(s) saved; {state.PendingActions.Count} action(s) still waiting to send.");
        }
        catch (Exception error)
        {
            nextSync = DateTime.UtcNow.AddMinutes(1);
            if (showResult || (error is UnauthorizedAccessException && !sessionWarningShown))
                ShowNotice("Cue sync delayed", error is UnauthorizedAccessException
                    ? "Sign in to Cue again to sync. Saved alarms can still ring offline."
                    : "Check your connection and retry. Saved alarms can still ring offline.");
            if (error is UnauthorizedAccessException) sessionWarningShown = true;
        }
        finally { syncing = false; }
    }

    private static string Revision(AlarmEntry alarm) => $"{alarm.Id}:{alarm.At}";

    private void ShowNotice(string title, string body, Action? open = null, bool withSound = false)
    {
        notice?.Close();
        var options = state.PlaybackPreferences.Safe();
        string sound = withSound && options.SoundEnabled ? options.NotificationSound : "silent";
        state.CachedSounds.TryGetValue(sound, out byte[]? clip);
        notice = new DesktopNoticeForm(title, body, open ?? window.ShowCue, sound, options.NotificationDuration, clip);
        var current = notice;
        current.FormClosed += (_, _) => { if (notice == current) notice = null; };
        current.Show();
    }

    private void ShowNoticeWithActions(string title, string body, IEnumerable<DesktopNoticeAction> actions, bool withSound = true)
    {
        notice?.Close();
        var options = state.PlaybackPreferences.Safe();
        string sound = withSound && options.SoundEnabled ? options.NotificationSound : "silent";
        state.CachedSounds.TryGetValue(sound, out byte[]? clip);
        notice = new DesktopNoticeForm(title, body, actions, sound, options.NotificationDuration, clip);
        var current = notice;
        current.FormClosed += (_, _) => { if (notice == current) notice = null; };
        current.Show();
    }

    private void ApplyDiscoveryAction(long notificationId, string action)
    {
        _ = Task.Run(async () =>
        {
            try
            {
                await api.PostDiscoveryActionAsync(notificationId, action);
                await SyncAsync();
            }
            catch
            {
                // Sync loop retries periodically.
            }
        });
    }

    private void ShowPreviewNotice(NotificationPreview item)
    {
        string title = item.Title;
        string body = item.Body;
        var actions = new List<DesktopNoticeAction>();

        if (item.Kind == "detected")
        {
            actions.Add(new DesktopNoticeAction("Approve", () => ApplyDiscoveryAction(item.Id, "approve"), isPrimary: true));
            actions.Add(new DesktopNoticeAction("Review", () => window.ShowUrl(string.IsNullOrWhiteSpace(item.Url) ? "/inbox" : item.Url)));
            actions.Add(new DesktopNoticeAction("Dismiss", () => ApplyDiscoveryAction(item.Id, "dismiss")));
        }
        else if (item.Kind == "alarm_set")
        {
            actions.Add(new DesktopNoticeAction("Details", () => window.ShowUrl(string.IsNullOrWhiteSpace(item.Url) ? "/schedule" : item.Url), isPrimary: true));
            actions.Add(new DesktopNoticeAction("Dismiss alarm", () => ApplyDiscoveryAction(item.Id, "dismiss")));
        }
        else if (item.Kind == "needs_review")
        {
            actions.Add(new DesktopNoticeAction("Review", () => window.ShowUrl(string.IsNullOrWhiteSpace(item.Url) ? "/inbox?tab=review" : item.Url), isPrimary: true));
            actions.Add(new DesktopNoticeAction("Dismiss", () => ApplyDiscoveryAction(item.Id, "dismiss")));
        }
        else
        {
            actions.Add(new DesktopNoticeAction("Open Cue", () => window.ShowUrl(string.IsNullOrWhiteSpace(item.Url) ? "/" : item.Url), isPrimary: true));
            actions.Add(new DesktopNoticeAction("Got it", () => { }));
        }

        ShowNoticeWithActions(title, body, actions, withSound: true);
    }

    private void ShowTestAlarm(AlarmPlaybackPreferences? selected = null)
    {
        var options = (selected ?? state.PlaybackPreferences ?? new()).Safe();
        var sample = new AlarmEntry { Title = "Project review with the team", SourceCaption = "From Ada in Project Team", Location = "Main hall",
            Details = "Hi team, our project review is starting now in the main hall. Please bring the updated presentation and the latest report.",
            At = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(), EventAt = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(),
            Duration = options.AlarmDuration, MaxRetries = 0, Repeat = options.Repeat, Immersive = options.Immersive,
            Sound = options.SoundEnabled ? options.AlarmSound : "silent" };
        state.CachedSounds.TryGetValue(sample.Sound, out byte[]? clip);
        var test = new AlarmForm(sample, (_, _) => { }, clip);
        windows.Add(test);
        test.FormClosed += (_, _) => windows.Remove(test);
        test.Show();
        WindowsAttention.Show(test);
    }

    private void ShowTestAdvance(AlarmPlaybackPreferences? selected = null)
    {
        var options = (selected ?? state.PlaybackPreferences ?? new()).Safe();
        long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        var sample = new AlarmEntry { Title = "Project review with the team", SourceCaption = "From Ada in Project Team", Location = "Main hall",
            Details = "Hi team, our project review starts in 15 minutes in the main hall. Please bring the updated presentation and the latest report.",
            Kind = "heads_up", At = now, EventAt = now + (long)TimeSpan.FromMinutes(15).TotalMilliseconds,
            Duration = options.AlarmDuration, MaxRetries = 0, Repeat = options.Repeat, Immersive = options.Immersive,
            Sound = options.SoundEnabled ? options.AlarmSound : "silent" };
        state.CachedSounds.TryGetValue(sample.Sound, out byte[]? clip);
        var test = new AlarmForm(sample, (_, _) => { }, clip);
        windows.Add(test);
        test.FormClosed += (_, _) => windows.Remove(test);
        test.Show();
        WindowsAttention.Show(test);
    }

    private void ShowTestReminder()
    {
        var options = (state.PlaybackPreferences ?? new()).Safe();
        long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        var sample = new AlarmEntry { Title = "Cue test reminder", Location = "Test location",
            Details = "This is the saved message preview for the reminder. Details should expand this notice without opening the main Cue window.",
            At = now, EventAt = now + (long)TimeSpan.FromHours(2).TotalMilliseconds,
            Sound = options.SoundEnabled ? options.NotificationSound : "silent", NotificationDuration = options.NotificationDuration };
        ShowReminder(sample, false);
    }

    private void ShowReminder(AlarmEntry alarm, bool saveAction)
    {
        state.CachedSounds.TryGetValue(alarm.Sound, out byte[]? clip);
        var reminder = new ReminderNoticeForm(alarm,
            action => { if (saveAction) QueueAction(alarm, action); }, clip);
        reminderWindows.Add(reminder);
        reminder.FormClosed += (_, _) => reminderWindows.Remove(reminder);
        reminder.Show();
    }

    private void FireDue()
    {
        long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        foreach (var alarm in state.Alarms.ToArray())
        {
            string revision = Revision(alarm);
            if (alarm.At > now || state.FiredRevisions.Contains(revision)) continue;
            state.FiredRevisions.Add(revision);
            SecureStore.Save(state);
            // If this alert was scheduled more than 60 seconds ago (e.g. while the PC was disconnected,
            // asleep, or offline), do not ring it upon reconnecting/waking. Mark missed to resolve the schedule.
            if (now - alarm.At > 60_000)
            {
                QueueAction(alarm, "missed");
                continue;
            }
            if (alarm.Kind == "reminder")
            {
                ShowReminder(alarm, true);
                continue;
            }
            state.CachedSounds.TryGetValue(alarm.Sound, out byte[]? clip);
            var window = new AlarmForm(alarm, QueueAction, clip);
            windows.Add(window);
            window.FormClosed += (_, _) => windows.Remove(window);
            window.Show();
            WindowsAttention.Show(window);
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
        else if (action == "cancel_alarm" && alarm.Meeting > 0)
            state.Alarms.RemoveAll(item => item.Meeting == alarm.Meeting);
        else state.Alarms.RemoveAll(item => item.Id == alarm.Id);
        state.PendingActions.Add(new PendingAction { AlarmId = alarm.Id, ExpectedAt = expected, TargetAt = target,
            MeetingId = alarm.Meeting, Action = action });
        SecureStore.Save(state);
        nextActionRetry = DateTime.MinValue;
        nextSync = DateTime.MinValue;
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
        if (args.IsAvailable) { wakeSync = true; currentVersion = ""; nextCheck = DateTime.MinValue; }
    }

    private void OnPowerModeChanged(object? sender, PowerModeChangedEventArgs args)
    {
        if (args.Mode == PowerModes.Resume) { wakeSync = true; currentVersion = ""; nextCheck = DateTime.MinValue; }
    }

    protected override void ExitThreadCore()
    {
        timer.Stop(); timer.Dispose();
        NetworkChange.NetworkAvailabilityChanged -= OnNetworkChanged;
        SystemEvents.PowerModeChanged -= OnPowerModeChanged;
        foreach (var window in windows.ToArray()) window.StopWithoutAction();
        foreach (var reminder in reminderWindows.ToArray()) reminder.StopWithoutAction();
        notice?.Close();
        window.Quit();
        tray.Visible = false; tray.Dispose(); api.Dispose();
        base.ExitThreadCore();
    }
}
