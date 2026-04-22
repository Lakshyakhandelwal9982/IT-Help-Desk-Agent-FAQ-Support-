using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;

namespace RiyaCallingBot.Services;

public class GraphCallingClient
{
    private const string GraphBase = "https://graph.microsoft.com/v1.0";

    private readonly TokenProvider _tokens;
    private readonly IHttpClientFactory _http;
    private readonly ILogger<GraphCallingClient> _log;

    public GraphCallingClient(TokenProvider tokens, IHttpClientFactory http, ILogger<GraphCallingClient> log)
    {
        _tokens = tokens;
        _http = http;
        _log = log;
    }

    public async Task AnswerAsync(string callId, string callbackUri, CancellationToken ct = default)
    {
        var body = new
        {
            callbackUri,
            acceptedModalities = new[] { "audio" },
            mediaConfig = new Dictionary<string, object>
            {
                ["@odata.type"] = "#microsoft.graph.serviceHostedMediaConfig"
            }
        };
        await PostAsync($"/communications/calls/{callId}/answer", body, ct);
    }

    public async Task PlayPromptAsync(string callId, string clientContext, string audioUrl, CancellationToken ct = default)
    {
        var body = new
        {
            clientContext,
            prompts = new object[]
            {
                new Dictionary<string, object>
                {
                    ["@odata.type"] = "#microsoft.graph.mediaPrompt",
                    ["mediaInfo"] = new Dictionary<string, object>
                    {
                        ["@odata.type"] = "#microsoft.graph.mediaInfo",
                        ["uri"] = audioUrl,
                        ["resourceId"] = Guid.NewGuid().ToString()
                    }
                }
            }
        };
        await PostAsync($"/communications/calls/{callId}/playPrompt", body, ct);
    }

    public async Task RecordResponseAsync(string callId, string clientContext, CancellationToken ct = default)
    {
        var body = new
        {
            clientContext,
            maxRecordDurationInSeconds = 15,
            initialSilenceTimeoutInSeconds = 5,
            maxSilenceTimeoutInSeconds = 2,
            playBeep = true,
            stopTones = new[] { "#", "*" }
        };
        await PostAsync($"/communications/calls/{callId}/recordResponse", body, ct);
    }

    public async Task HangUpAsync(string callId, CancellationToken ct = default)
    {
        var token = await _tokens.GetGraphTokenAsync(ct);
        using var client = _http.CreateClient();
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);
        var resp = await client.DeleteAsync($"{GraphBase}/communications/calls/{callId}", ct);
        if (!resp.IsSuccessStatusCode)
        {
            var err = await resp.Content.ReadAsStringAsync(ct);
            _log.LogWarning("Hangup failed {Status}: {Err}", resp.StatusCode, err);
        }
    }

    public async Task<byte[]> DownloadRecordingAsync(string url, string? recordingAccessToken, CancellationToken ct = default)
    {
        // The recording URL points at the Teams Media Paas service (not Graph) — it needs
        // the per-recording accessToken from the notification payload, NOT the bot's Graph token.
        var token = recordingAccessToken ?? await _tokens.GetGraphTokenAsync(ct);
        using var client = _http.CreateClient();
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);
        var resp = await client.GetAsync(url, ct);
        if (!resp.IsSuccessStatusCode)
        {
            var err = await resp.Content.ReadAsStringAsync(ct);
            _log.LogError("Download recording failed {Status}: {Body}", resp.StatusCode, err);
            resp.EnsureSuccessStatusCode();
        }
        return await resp.Content.ReadAsByteArrayAsync(ct);
    }

    private async Task PostAsync(string path, object body, CancellationToken ct)
    {
        var token = await _tokens.GetGraphTokenAsync(ct);
        using var client = _http.CreateClient();
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);

        var json = JsonSerializer.Serialize(body);
        _log.LogDebug("POST {Path} → {Body}", path, json);

        using var resp = await client.PostAsJsonAsync($"{GraphBase}{path}", body, ct);
        if (!resp.IsSuccessStatusCode)
        {
            var err = await resp.Content.ReadAsStringAsync(ct);
            _log.LogError("Graph POST {Path} failed {Status}: {Err}", path, resp.StatusCode, err);
            throw new HttpRequestException($"Graph POST {path} failed: {resp.StatusCode} {err}");
        }
        _log.LogInformation("Graph POST {Path} → {Status}", path, resp.StatusCode);
    }
}
