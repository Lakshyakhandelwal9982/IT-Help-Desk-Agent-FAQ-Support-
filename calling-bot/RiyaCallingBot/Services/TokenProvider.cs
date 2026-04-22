using System.Net.Http.Json;
using Microsoft.Extensions.Options;

namespace RiyaCallingBot.Services;

public class TokenProvider
{
    private readonly BotOptions _bot;
    private readonly IHttpClientFactory _http;
    private readonly ILogger<TokenProvider> _log;
    private readonly SemaphoreSlim _lock = new(1, 1);
    private string? _token;
    private DateTimeOffset _expiresAt = DateTimeOffset.MinValue;

    public TokenProvider(IOptions<BotOptions> bot, IHttpClientFactory http, ILogger<TokenProvider> log)
    {
        _bot = bot.Value;
        _http = http;
        _log = log;
    }

    public async Task<string> GetGraphTokenAsync(CancellationToken ct = default)
    {
        await _lock.WaitAsync(ct);
        try
        {
            if (_token is not null && DateTimeOffset.UtcNow < _expiresAt.AddMinutes(-2))
                return _token;

            var url = $"https://login.microsoftonline.com/{_bot.TenantId}/oauth2/v2.0/token";
            using var req = new HttpRequestMessage(HttpMethod.Post, url)
            {
                Content = new FormUrlEncodedContent(new Dictionary<string, string>
                {
                    ["client_id"] = _bot.AppId,
                    ["client_secret"] = _bot.AppPassword,
                    ["scope"] = "https://graph.microsoft.com/.default",
                    ["grant_type"] = "client_credentials"
                })
            };

            using var client = _http.CreateClient();
            using var resp = await client.SendAsync(req, ct);
            if (!resp.IsSuccessStatusCode)
            {
                var err = await resp.Content.ReadAsStringAsync(ct);
                _log.LogError("Token fetch failed: {Status} {Body}", resp.StatusCode, err);
                throw new InvalidOperationException($"Graph token fetch failed: {resp.StatusCode} {err}");
            }

            var payload = await resp.Content.ReadFromJsonAsync<TokenResponse>(cancellationToken: ct)
                ?? throw new InvalidOperationException("Empty token response");
            _token = payload.access_token;
            _expiresAt = DateTimeOffset.UtcNow.AddSeconds(payload.expires_in);
            _log.LogInformation("Acquired Graph token, expires in {Expires}s", payload.expires_in);
            return _token!;
        }
        finally
        {
            _lock.Release();
        }
    }

    private class TokenResponse
    {
        public string access_token { get; set; } = "";
        public int expires_in { get; set; }
    }
}
