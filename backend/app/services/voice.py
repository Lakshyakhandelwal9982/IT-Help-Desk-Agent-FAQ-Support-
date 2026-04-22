"""
Voice pipeline — Speech-to-Text + Text-to-Speech via Azure Speech Services.

Used by:
  - /api/voice/chat endpoint (HTTP, good for standalone testing and browser-based mic input)
  - Teams calling bot (once media bot is deployed) — same underlying primitives

The pipeline is: audio in → Azure STT → our existing agent.process_query() → Azure TTS → audio out.
"""
import io
import logging
import os
import tempfile

import azure.cognitiveservices.speech as speechsdk

from app.config import settings

logger = logging.getLogger(__name__)


def _speech_config() -> speechsdk.SpeechConfig:
    config = speechsdk.SpeechConfig(
        subscription=settings.AZURE_SPEECH_KEY,
        region=settings.AZURE_SPEECH_REGION,
    )
    # Use a warm Indian-accent English female voice for Riya
    config.speech_synthesis_voice_name = settings.AZURE_SPEECH_VOICE
    config.speech_recognition_language = "en-IN"
    return config


async def transcribe_audio(audio_bytes: bytes) -> str:
    """Convert audio bytes → text using Azure Speech-to-Text."""
    if not settings.AZURE_SPEECH_KEY:
        raise RuntimeError("AZURE_SPEECH_KEY not configured")

    # Write audio to a temp file (SDK prefers file input for PushStream simplicity)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(audio_bytes)
        tmp_path = f.name

    try:
        audio_config = speechsdk.AudioConfig(filename=tmp_path)
        recognizer = speechsdk.SpeechRecognizer(
            speech_config=_speech_config(), audio_config=audio_config,
        )
        result = recognizer.recognize_once()
        if result.reason == speechsdk.ResultReason.RecognizedSpeech:
            return result.text
        if result.reason == speechsdk.ResultReason.NoMatch:
            return ""
        if result.reason == speechsdk.ResultReason.Canceled:
            details = speechsdk.CancellationDetails(result)
            raise RuntimeError(f"Speech recognition canceled: {details.reason} · {details.error_details}")
        return ""
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass


async def synthesize_speech(text: str) -> bytes:
    """Convert text → audio bytes (16kHz mono WAV)."""
    if not settings.AZURE_SPEECH_KEY:
        raise RuntimeError("AZURE_SPEECH_KEY not configured")

    # SSML for more natural speech — add subtle pauses
    clean = text.replace("&", "and").replace("<", "").replace(">", "")
    ssml = (
        f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-IN">'
        f'<voice name="{settings.AZURE_SPEECH_VOICE}">'
        f'<prosody rate="+0%" pitch="+0%">{clean}</prosody>'
        f'</voice></speak>'
    )

    config = _speech_config()
    config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Riff16Khz16BitMonoPcm
    )
    synthesizer = speechsdk.SpeechSynthesizer(speech_config=config, audio_config=None)
    result = synthesizer.speak_ssml_async(ssml).get()

    if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
        return bytes(result.audio_data)
    if result.reason == speechsdk.ResultReason.Canceled:
        details = speechsdk.CancellationDetails(result)
        raise RuntimeError(f"Speech synthesis canceled: {details.reason} · {details.error_details}")
    raise RuntimeError(f"Speech synthesis unknown state: {result.reason}")
