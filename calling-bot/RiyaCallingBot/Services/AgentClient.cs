using System.Net.Http.Json;
using Microsoft.Extensions.Options;

namespace RiyaCallingBot.Services;

public class AgentClient
{
    private readonly AgentOptions _opts;
    private readonly IHttpClientFactory _http;
    private readonly ILogger<AgentClient> _log;

    public AgentClient(IOptions<AgentOptions> opts, IHttpClientFactory http, ILogger<AgentClient> log)
    {
        _opts = opts.Value;
        _http = http;
        _log = log;
    }

    public async Task<string> AskAsync(string sessionKey, string question, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(_opts.BaseUrl))
        {
            _log.LogWarning("Agent BaseUrl not configured — returning stub");
            return "I'm not connected to my knowledge base right now, but I heard you say: " + question;
        }

        var client = _http.CreateClient();
        client.Timeout = TimeSpan.FromSeconds(45);
        client.DefaultRequestHeaders.Add("X-Voice-Secret", _opts.SharedSecret);

        var url = _opts.BaseUrl.TrimEnd('/') + "/api/voice/call-turn";
        try
        {
            using var resp = await client.PostAsJsonAsync(url, new
            {
                session_key = sessionKey,
                text = question
            }, ct);

            if (!resp.IsSuccessStatusCode)
            {
                var err = await resp.Content.ReadAsStringAsync(ct);
                _log.LogError("Agent call failed {Status}: {Err}", resp.StatusCode, err);
                return "Sorry, I'm having trouble reaching my knowledge base. Please try again in a moment.";
            }

            var payload = await resp.Content.ReadFromJsonAsync<AgentResponse>(cancellationToken: ct);
            return payload?.answer ?? "Sorry, I couldn't generate an answer.";
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "Agent call exception");
            return "Sorry, something went wrong while I was thinking. Could you repeat that?";
        }
    }

    private class AgentResponse
    {
        public string answer { get; set; } = "";
        public string? confidence { get; set; }
    }
}
