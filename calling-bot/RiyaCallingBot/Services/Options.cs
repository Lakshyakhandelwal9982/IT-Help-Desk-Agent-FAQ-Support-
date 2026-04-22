namespace RiyaCallingBot.Services;

public class BotOptions
{
    public string AppId { get; set; } = "";
    public string AppPassword { get; set; } = "";
    public string TenantId { get; set; } = "";
    public string PublicBaseUrl { get; set; } = "";
}

public class SpeechOptions
{
    public string Key { get; set; } = "";
    public string Region { get; set; } = "";
    public string Voice { get; set; } = "en-IN-NeerjaNeural";
}

public class AgentOptions
{
    public string BaseUrl { get; set; } = "";
    public string SharedSecret { get; set; } = "";
}
