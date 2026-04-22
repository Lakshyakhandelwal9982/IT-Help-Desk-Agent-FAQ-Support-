using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Options;
using RiyaCallingBot.Services;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace RiyaCallingBot.Controllers;

[ApiController]
[Route("api/calling")]
public class CallingController : ControllerBase
{
    private readonly GraphCallingClient _graph;
    private readonly SpeechBridge _speech;
    private readonly AgentClient _agent;
    private readonly CallStore _store;
    private readonly BotOptions _botOpts;
    private readonly ILogger<CallingController> _log;
    private readonly IWebHostEnvironment _env;

    public CallingController(
        GraphCallingClient graph,
        SpeechBridge speech,
        AgentClient agent,
        CallStore store,
        IOptions<BotOptions> botOpts,
        ILogger<CallingController> log,
        IWebHostEnvironment env)
    {
        _graph = graph;
        _speech = speech;
        _agent = agent;
        _store = store;
        _botOpts = botOpts.Value;
        _log = log;
        _env = env;
    }

    // Graph posts call notifications here.
    // We must ACK fast (202) and do work asynchronously.
    [HttpPost("notification")]
    public async Task<IActionResult> Notification()
    {
        string body;
        using (var reader = new StreamReader(Request.Body))
            body = await reader.ReadToEndAsync();

        _log.LogInformation("Incoming notification: {Body}", body);

        JsonNode? root;
        try
        {
            root = JsonNode.Parse(body);
        }
        catch (Exception ex)
        {
            _log.LogWarning(ex, "Non-JSON body, returning 204");
            return NoContent();
        }

        if (root is null)
            return NoContent();

        // Kick processing to background so we can return 202 fast
        _ = Task.Run(() => ProcessNotificationAsync(root));

        return Accepted();
    }

    private async Task ProcessNotificationAsync(JsonNode root)
    {
        try
        {
            var valueArr = root["value"]?.AsArray();
            if (valueArr is null)
            {
                _log.LogDebug("No 'value' array in payload");
                return;
            }

            foreach (var evtNode in valueArr)
            {
                if (evtNode is null) continue;
                await HandleEventAsync(evtNode);
            }
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "Notification processing failed");
        }
    }

    private async Task HandleEventAsync(JsonNode evt)
    {
        var changeType = evt["changeType"]?.GetValue<string>();
        var resourceUrl = evt["resourceUrl"]?.GetValue<string>() ?? evt["resource"]?.GetValue<string>() ?? "";
        var resource = evt["resourceData"];

        _log.LogInformation("Event changeType={ChangeType} resourceUrl={Url}", changeType, resourceUrl);

        if (resource is null)
        {
            _log.LogDebug("No resourceData");
            return;
        }

        var odataType = resource["@odata.type"]?.GetValue<string>();
        _log.LogInformation("resource @odata.type = {Type}", odataType);

        // Incoming call
        if (changeType == "created" && odataType == "#microsoft.graph.call")
        {
            await OnIncomingCallAsync(resource, resourceUrl);
            return;
        }

        // Call state change (established, terminated, etc.)
        if (changeType == "updated" && odataType == "#microsoft.graph.call")
        {
            var callId = ExtractCallId(resourceUrl);
            var state = resource["state"]?.GetValue<string>();
            _log.LogInformation("Call {CallId} state={State}", callId, state);

            if (state == "established")
            {
                await PlayWelcomeAsync(callId);
            }
            else if (state == "terminated")
            {
                _store.Remove(callId);
            }
            return;
        }

        // Operation results — Graph sends changeType=deleted when the operation finishes.
        // The operation is "deleted" from the active operations list once complete.
        if (odataType == "#microsoft.graph.playPromptOperation")
        {
            var status = resource["status"]?.GetValue<string>();
            var callId = ExtractCallId(resourceUrl);
            _log.LogInformation("playPrompt status={Status} changeType={Change} call={CallId}", status, changeType, callId);

            if (status == "completed")
            {
                // After playing anything (welcome or reply), listen for user
                await StartRecordingAsync(callId);
            }
            return;
        }

        if (odataType == "#microsoft.graph.recordOperation")
        {
            var status = resource["status"]?.GetValue<string>();
            var callId = ExtractCallId(resourceUrl);
            _log.LogInformation("recordResponse status={Status} changeType={Change} call={CallId}", status, changeType, callId);

            if (status == "completed")
            {
                var recordingUrl = resource["recordingLocation"]?.GetValue<string>()
                    ?? resource["resultInfo"]?["recordingLocation"]?.GetValue<string>();
                var recordingToken = resource["recordingAccessToken"]?.GetValue<string>()
                    ?? resource["recordResourceAccessToken"]?.GetValue<string>();

                if (string.IsNullOrEmpty(recordingUrl))
                {
                    _log.LogWarning("No recordingLocation in payload: {Payload}", resource?.ToJsonString());
                    await PlayTextAsync(callId, "I didn't catch that. Could you try again?");
                    return;
                }
                await HandleUserTurnAsync(callId, recordingUrl, recordingToken);
            }
            else if (status == "failed")
            {
                // initialSilenceTimeout, etc — user didn't speak. Re-prompt once, else hang up.
                var state = _store.GetOrCreate(callId);
                state.TurnCount++;
                if (state.TurnCount > 3)
                {
                    await PlayTextAsync(callId, "I'm not hearing anything. Please call back later. Goodbye.");
                    await Task.Delay(4000);
                    await _graph.HangUpAsync(callId);
                    return;
                }
                await PlayTextAsync(callId, "I didn't hear a question. Go ahead — ask me anything.");
            }
            return;
        }
    }

    private Task OnIncomingCallAsync(JsonNode call, string resourceUrl)
    {
        var callId = call["id"]?.GetValue<string>() ?? ExtractCallId(resourceUrl);
        if (string.IsNullOrEmpty(callId))
        {
            _log.LogWarning("Incoming call with no id");
            return Task.CompletedTask;
        }

        _store.GetOrCreate(callId);
        var callbackUri = $"{_botOpts.PublicBaseUrl.TrimEnd('/')}/api/calling/notification";
        _log.LogInformation("Answering call {CallId} with callback {Callback}", callId, callbackUri);
        return _graph.AnswerAsync(callId, callbackUri);
    }

    private async Task PlayWelcomeAsync(string callId)
    {
        var state = _store.GetOrCreate(callId);
        if (state.WelcomePlayed) return;
        state.WelcomePlayed = true;

        const string welcome = "Hi, I'm Riya from I T Support. How can I help you today?";
        await PlayTextAsync(callId, welcome);
    }

    private async Task PlayTextAsync(string callId, string text)
    {
        try
        {
            var wav = await _speech.SynthesizeAsync(text);
            var fileName = $"{Guid.NewGuid():N}.wav";
            var wwwroot = _env.WebRootPath ?? Path.Combine(_env.ContentRootPath, "wwwroot");
            var mediaDir = Path.Combine(wwwroot, "media");
            Directory.CreateDirectory(mediaDir);
            var filePath = Path.Combine(mediaDir, fileName);
            await System.IO.File.WriteAllBytesAsync(filePath, wav);

            var publicUrl = $"{_botOpts.PublicBaseUrl.TrimEnd('/')}/media/{fileName}";
            await _graph.PlayPromptAsync(callId, clientContext: Guid.NewGuid().ToString(), publicUrl);
            _log.LogInformation("Playing prompt for call {CallId}: {Url}", callId, publicUrl);
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "PlayTextAsync failed for call {CallId}", callId);
        }
    }

    private async Task StartRecordingAsync(string callId)
    {
        try
        {
            await _graph.RecordResponseAsync(callId, clientContext: Guid.NewGuid().ToString());
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "StartRecordingAsync failed for call {CallId}", callId);
        }
    }

    private async Task HandleUserTurnAsync(string callId, string recordingUrl, string? recordingToken)
    {
        var state = _store.GetOrCreate(callId);
        state.TurnCount++;

        byte[] audio;
        try
        {
            audio = await _graph.DownloadRecordingAsync(recordingUrl, recordingToken);
            _log.LogInformation("Downloaded {Bytes} bytes of audio for call {CallId}", audio.Length, callId);
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "Failed to download recording for call {CallId}", callId);
            await PlayTextAsync(callId, "Sorry, I lost your audio. Could you say that again?");
            return;
        }

        var transcript = "";
        try
        {
            transcript = await _speech.TranscribeWavAsync(audio);
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "STT failed for call {CallId}", callId);
        }

        if (string.IsNullOrWhiteSpace(transcript))
        {
            if (state.TurnCount > 3)
            {
                await PlayTextAsync(callId, "I'm having trouble hearing you. Please try calling again later. Goodbye.");
                await Task.Delay(4000);
                await _graph.HangUpAsync(callId);
                return;
            }
            await PlayTextAsync(callId, "I didn't catch that. Could you repeat your question?");
            return;
        }

        _log.LogInformation("Call {CallId} turn {Turn} transcript: {Text}", callId, state.TurnCount, transcript);

        var answer = await _agent.AskAsync(state.SessionKey, transcript);
        if (string.IsNullOrWhiteSpace(answer))
            answer = "I'm sorry, I couldn't find an answer for that.";

        await PlayTextAsync(callId, answer);
    }

    private static string ExtractCallId(string resourceUrl)
    {
        // Format: /communications/calls/{callId} or similar
        if (string.IsNullOrEmpty(resourceUrl)) return "";
        var parts = resourceUrl.Split('/', StringSplitOptions.RemoveEmptyEntries);
        for (int i = 0; i < parts.Length - 1; i++)
        {
            if (parts[i] == "calls") return parts[i + 1];
        }
        return parts.LastOrDefault() ?? "";
    }
}
