using System.Collections.Concurrent;

namespace RiyaCallingBot.Services;

public class CallState
{
    public string CallId { get; set; } = "";
    public string SessionKey { get; set; } = Guid.NewGuid().ToString("N");
    public int TurnCount { get; set; } = 0;
    public bool WelcomePlayed { get; set; } = false;
    public DateTime StartedAt { get; set; } = DateTime.UtcNow;
}

public class CallStore
{
    private readonly ConcurrentDictionary<string, CallState> _calls = new();

    public CallState GetOrCreate(string callId)
        => _calls.GetOrAdd(callId, _ => new CallState { CallId = callId });

    public CallState? Get(string callId)
        => _calls.TryGetValue(callId, out var s) ? s : null;

    public void Remove(string callId) => _calls.TryRemove(callId, out _);
}
