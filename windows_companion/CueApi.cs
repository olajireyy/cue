using System.Net;
using System.Net.Http.Json;
using System.Text.Json;

namespace Cue.Companion;

internal sealed class CueApi : IDisposable
{
    private readonly Uri origin = new("https://cue-nb8t.onrender.com/");
    private CookieContainer cookies = new();
    private HttpClient client;

    public CueApi() => client = CreateClient();

    private HttpClient CreateClient() => new(new HttpClientHandler
    {
        CookieContainer = cookies,
        UseCookies = true,
        AutomaticDecompression = DecompressionMethods.GZip | DecompressionMethods.Deflate,
    }) { BaseAddress = origin, Timeout = TimeSpan.FromSeconds(20) };

    public void Restore(CompanionState state)
    {
        cookies = new CookieContainer();
        if (state.SessionId.Length > 0) cookies.Add(origin, new Cookie("sessionid", state.SessionId));
        if (state.CsrfToken.Length > 0) cookies.Add(origin, new Cookie("csrftoken", state.CsrfToken));
        client.Dispose();
        client = CreateClient();
    }

    public void AdoptBrowserSession(string session, string csrf)
    {
        Restore(new CompanionState { SessionId = session, CsrfToken = csrf });
    }

    private string CookieValue(string name) => cookies.GetCookies(origin)[name]?.Value ?? "";

    public void SaveCookies(CompanionState state)
    {
        state.SessionId = CookieValue("sessionid");
        state.CsrfToken = CookieValue("csrftoken");
    }

    private async Task<string> GetCsrfAsync()
    {
        using var response = await client.GetAsync("api/auth/csrf/");
        response.EnsureSuccessStatusCode();
        using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        return json.RootElement.GetProperty("csrf_token").GetString() ?? "";
    }

    public async Task<long> GetOwnerAsync()
    {
        using var response = await client.GetAsync("api/auth/me/");
        response.EnsureSuccessStatusCode();
        using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        if (!json.RootElement.GetProperty("authenticated").GetBoolean())
            throw new UnauthorizedAccessException("The Cue session is not signed in.");
        return json.RootElement.GetProperty("user").GetProperty("id").GetInt64();
    }

    public async Task<SyncCheckResult> CheckSyncAsync(string version)
    {
        using var response = await client.GetAsync($"api/native/sync-check/?v={Uri.EscapeDataString(version)}");
        if (response.StatusCode == HttpStatusCode.Unauthorized) throw new UnauthorizedAccessException("Sign in again to synchronize Cue.");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<SyncCheckResult>() ?? new SyncCheckResult { Changed = true };
    }

    public async Task<AlarmSnapshot> GetAlarmsAsync()
    {
        using var response = await client.GetAsync("api/native/alarm-state/");
        if (response.StatusCode == HttpStatusCode.Unauthorized) throw new UnauthorizedAccessException("Sign in again to synchronize Cue.");
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<AlarmSnapshot>() ?? throw new InvalidOperationException("Cue returned an empty alarm schedule.");
    }

    public async Task SendActionAsync(PendingAction action)
    {
        string csrf = await GetCsrfAsync();
        using var request = new HttpRequestMessage(HttpMethod.Post, "api/native/alarm-action/")
        {
            Content = JsonContent.Create(new {
                alarm_id = action.AlarmId, expected_at = action.ExpectedAt,
                target_at = action.TargetAt, action = action.Action,
            }),
        };
        request.Headers.Add("X-CSRFToken", csrf);
        request.Headers.Referrer = origin;
        request.Headers.TryAddWithoutValidation("Origin", origin.GetLeftPart(UriPartial.Authority));
        using var response = await client.SendAsync(request);
        if (response.StatusCode == HttpStatusCode.Unauthorized) throw new UnauthorizedAccessException("Sign in again to synchronize Cue.");
        response.EnsureSuccessStatusCode();
    }

    public async Task PostDiscoveryActionAsync(long notificationId, string action)
    {
        string csrf = await GetCsrfAsync();
        using var request = new HttpRequestMessage(HttpMethod.Post, "api/native/discovery-action/")
        {
            Content = JsonContent.Create(new {
                notification_id = notificationId,
                action = action,
            }),
        };
        request.Headers.Add("X-CSRFToken", csrf);
        request.Headers.Referrer = origin;
        request.Headers.TryAddWithoutValidation("Origin", origin.GetLeftPart(UriPartial.Authority));
        using var response = await client.SendAsync(request);
        if (response.StatusCode == HttpStatusCode.Unauthorized) throw new UnauthorizedAccessException("Sign in again to synchronize Cue.");
        response.EnsureSuccessStatusCode();
    }

    public async Task<byte[]> GetSoundAsync(string sound)
    {
        using var response = await client.GetAsync($"api/sounds/audio/{Uri.EscapeDataString(sound)}/10/");
        response.EnsureSuccessStatusCode();
        byte[] bytes = await response.Content.ReadAsByteArrayAsync();
        if (bytes.Length is < 44 or > 320044) throw new InvalidOperationException("Cue returned an invalid sound clip.");
        return bytes;
    }

    public void Dispose() => client.Dispose();
}
