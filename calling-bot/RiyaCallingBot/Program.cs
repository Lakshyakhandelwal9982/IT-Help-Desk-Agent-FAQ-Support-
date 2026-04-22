using RiyaCallingBot.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.Configure<BotOptions>(builder.Configuration.GetSection("Bot"));
builder.Services.Configure<SpeechOptions>(builder.Configuration.GetSection("Speech"));
builder.Services.Configure<AgentOptions>(builder.Configuration.GetSection("Agent"));

builder.Services.AddHttpClient();
builder.Services.AddSingleton<TokenProvider>();
builder.Services.AddSingleton<GraphCallingClient>();
builder.Services.AddSingleton<SpeechBridge>();
builder.Services.AddSingleton<AgentClient>();
builder.Services.AddSingleton<CallStore>();

builder.Services.AddControllers().AddJsonOptions(o =>
{
    o.JsonSerializerOptions.PropertyNameCaseInsensitive = true;
});

var app = builder.Build();

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapControllers();
app.MapGet("/", () => "Riya Calling Bot OK");
app.MapGet("/health", () => Results.Ok(new { status = "ok", service = "riya-calling-bot" }));

app.Run();
