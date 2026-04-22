using Microsoft.CognitiveServices.Speech;
using Microsoft.CognitiveServices.Speech.Audio;
using Microsoft.Extensions.Options;

namespace RiyaCallingBot.Services;

public class SpeechBridge
{
    private readonly SpeechOptions _opts;
    private readonly ILogger<SpeechBridge> _log;

    public SpeechBridge(IOptions<SpeechOptions> opts, ILogger<SpeechBridge> log)
    {
        _opts = opts.Value;
        _log = log;
    }

    public async Task<string> TranscribeWavAsync(byte[] wavBytes, CancellationToken ct = default)
    {
        var tempPath = Path.Combine(Path.GetTempPath(), $"stt-{Guid.NewGuid()}.wav");
        try
        {
            await File.WriteAllBytesAsync(tempPath, wavBytes, ct);

            var config = SpeechConfig.FromSubscription(_opts.Key, _opts.Region);
            config.SpeechRecognitionLanguage = "en-IN";

            using var audioInput = AudioConfig.FromWavFileInput(tempPath);
            using var recognizer = new SpeechRecognizer(config, audioInput);

            var result = await recognizer.RecognizeOnceAsync();
            if (result.Reason == ResultReason.RecognizedSpeech)
            {
                _log.LogInformation("STT result: {Text}", result.Text);
                return result.Text;
            }
            if (result.Reason == ResultReason.NoMatch)
            {
                _log.LogInformation("STT no match");
                return "";
            }

            _log.LogWarning("STT unexpected reason: {Reason}", result.Reason);
            return "";
        }
        finally
        {
            try { File.Delete(tempPath); } catch { }
        }
    }

    public async Task<byte[]> SynthesizeAsync(string text, CancellationToken ct = default)
    {
        var config = SpeechConfig.FromSubscription(_opts.Key, _opts.Region);
        config.SpeechSynthesisVoiceName = _opts.Voice;
        config.SetSpeechSynthesisOutputFormat(
            SpeechSynthesisOutputFormat.Riff16Khz16BitMonoPcm);

        using var synth = new SpeechSynthesizer(config, null);
        using var result = await synth.SpeakTextAsync(text);
        if (result.Reason == ResultReason.SynthesizingAudioCompleted)
        {
            _log.LogInformation("TTS produced {Bytes} bytes for text: {Text}", result.AudioData.Length, Truncate(text, 80));
            return result.AudioData;
        }

        var details = SpeechSynthesisCancellationDetails.FromResult(result);
        _log.LogError("TTS failed: {Reason} {Error}", details.Reason, details.ErrorDetails);
        throw new InvalidOperationException($"TTS failed: {details.Reason} {details.ErrorDetails}");
    }

    private static string Truncate(string s, int n) => s.Length <= n ? s : s[..n] + "…";
}
