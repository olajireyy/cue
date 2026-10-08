using System.Text.Json.Serialization;

namespace Cue.Companion;

internal sealed class AlarmEntry
{
    [JsonPropertyName("id")] public long Id { get; set; }
    [JsonPropertyName("kind")] public string Kind { get; set; } = "alarm";
    [JsonPropertyName("at")] public long At { get; set; }
    [JsonPropertyName("event_at")] public long EventAt { get; set; }
    [JsonPropertyName("meeting")] public long Meeting { get; set; }
    [JsonPropertyName("title")] public string Title { get; set; } = "Cue alarm";
    [JsonPropertyName("source_caption")] public string SourceCaption { get; set; } = "";
    [JsonPropertyName("body")] public string Body { get; set; } = "";
    [JsonPropertyName("location")] public string Location { get; set; } = "";
    [JsonPropertyName("details")] public string Details { get; set; } = "";
    [JsonPropertyName("sound")] public string Sound { get; set; } = "cue";
    [JsonPropertyName("snooze")] public int Snooze { get; set; } = 5;
    [JsonPropertyName("immersive")] public bool Immersive { get; set; } = true;
    [JsonPropertyName("repeat")] public bool Repeat { get; set; } = true;
    [JsonPropertyName("duration")] public int Duration { get; set; } = 60;
    [JsonPropertyName("notification_duration")] public int NotificationDuration { get; set; } = 3;
    [JsonPropertyName("max_retries")] public int MaxRetries { get; set; } = 2;
    [JsonPropertyName("retries")] public int Retries { get; set; }
}

internal sealed class AlarmSnapshot
{
    [JsonPropertyName("owner")] public long Owner { get; set; }
    [JsonPropertyName("alarms")] public List<AlarmEntry> Alarms { get; set; } = [];
    [JsonPropertyName("active_notifications")] public List<long> ActiveNotifications { get; set; } = [];
    [JsonPropertyName("notification_previews")] public List<NotificationPreview> NotificationPreviews { get; set; } = [];
}

internal sealed class NotificationPreview
{
    [JsonPropertyName("id")] public long Id { get; set; }
    [JsonPropertyName("title")] public string Title { get; set; } = "";
    [JsonPropertyName("body")] public string Body { get; set; } = "";
    [JsonPropertyName("kind")] public string Kind { get; set; } = "";
}

internal sealed class PendingAction
{
    public long AlarmId { get; set; }
    public long ExpectedAt { get; set; }
    public long TargetAt { get; set; }
    public long MeetingId { get; set; }
    public string Action { get; set; } = "dismiss";
}

internal sealed class CompanionState
{
    public string SessionId { get; set; } = "";
    public string CsrfToken { get; set; } = "";
    public long Owner { get; set; }
    public List<AlarmEntry> Alarms { get; set; } = [];
    public List<PendingAction> PendingActions { get; set; } = [];
    public HashSet<string> FiredRevisions { get; set; } = [];
    public HashSet<long> SeenNotifications { get; set; } = [];
    public bool NotificationBaselineReady { get; set; }
    public Dictionary<string, byte[]> CachedSounds { get; set; } = [];
    public bool StartAtLogin { get; set; }
    public bool BrowserProfileInitialized { get; set; }
}
