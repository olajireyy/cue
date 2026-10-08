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

    public async Task<long> SignInAsync(string username, string password)
    {
        cookies = new CookieContainer();
        client.Dispose();
        client = CreateClient();
        string csrf = await GetCsrfAsync();
        using var request = new HttpRequestMessage(HttpMethod.Post, "api/auth/login/")
        {
            Content = JsonContent.Create(new { username, password }),
        };
        request.Headers.Add("X-CSRFToken", csrf);
        request.Headers.Add("X-Requested-With", "XMLHttpRequest");
        using var response = await client.SendAsync(request);
        using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        if (!response.IsSuccessStatusCode) throw new InvalidOperationException(
            json.RootElement.TryGetProperty("error", out var error) ? error.GetString() : "Sign-in failed.");
        return json.RootElement.GetProperty("user").GetProperty("id").GetInt64();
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

    public void OpenCue() => System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(origin.ToString()) { UseShellExecute = true });
    public void Dispose() => client.Dispose();
}
