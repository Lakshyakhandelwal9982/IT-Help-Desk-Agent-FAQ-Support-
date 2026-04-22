"""
Teams calling bot — service-hosted media via Microsoft Graph REST API.

Flow when a user calls Riya in Teams:
  1. Teams sends a 'call' notification to our webhook (POST /api/teams/calls)
  2. We answer the call via POST https://graph.microsoft.com/v1.0/communications/calls/{id}/answer
  3. We use /playPrompt to speak Riya's greeting
  4. We use /recordResponse to capture the user's question (~10 seconds or until silence)
  5. We fetch the recording, transcribe via Azure Speech, run through our agent
  6. We synthesize the response and /playPrompt it back
  7. Loop until the user hangs up

Service-hosted media: the Graph service handles the RTP media for us. We just give URLs
to audio files and the service plays/records. No MediaPlatform SDK needed.
"""
import asyncio
import base64
import logging
import os
import tempfile
import uuid
from typing import Optional

import httpx
import msal

from app.config import settings

logger = logging.getLogger(__name__)

GRAPH_BASE = "https://graph.microsoft.com/v1.0"

# In-memory call state. Production would use Redis.
_calls: dict[str, dict] = {}

# Audio files we serve to Teams service. Keyed by UUID → wav bytes.
_audio_cache: dict[str, bytes] = {}


def _token() -> str:
    """Get an app-only access token for Microsoft Graph."""
    app = msal.ConfidentialClientApplication(
        client_id=settings.TEAMS_APP_ID,
        client_credential=settings.TEAMS_APP_PASSWORD,
        authority=f"https://login.microsoftonline.com/{settings.TEAMS_APP_TENANT_ID}",
    )
    result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
    if "access_token" not in result:
        raise RuntimeError(f"Could not obtain Graph token: {result}")
    return result["access_token"]


async def _graph_post(path: str, body: dict) -> dict:
    token = _token()
    url = f"{GRAPH_BASE}{path}"
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(url, json=body, headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        })
        if r.status_code >= 400:
            logger.error("Graph POST %s failed: %s %s", path, r.status_code, r.text)
        return r.json() if r.content else {}


async def _graph_get(path: str) -> dict:
    token = _token()
    url = f"{GRAPH_BASE}{path}"
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(url, headers={"Authorization": f"Bearer {token}"})
        return r.json() if r.content else {}


def register_audio(wav_bytes: bytes) -> str:
    """Register a WAV file for serving; returns the public URL Teams will fetch."""
    audio_id = str(uuid.uuid4())
    _audio_cache[audio_id] = wav_bytes
    base = os.environ.get("PUBLIC_BASE_URL", "https://grimacing-untried-survey.ngrok-free.dev")
    return f"{base}/api/teams/calls/audio/{audio_id}"


def get_audio(audio_id: str) -> Optional[bytes]:
    return _audio_cache.get(audio_id)


async def answer_call(call_id: str, greeting_audio_url: str) -> None:
    """Accept an incoming call and immediately queue a greeting."""
    body = {
        "callbackUri": f"{os.environ.get('PUBLIC_BASE_URL', '')}/api/teams/calls",
        "acceptedModalities": ["audio"],
        "mediaConfig": {
            "@odata.type": "#microsoft.graph.serviceHostedMediaConfig",
            "preFetchMedia": [
                {"uri": greeting_audio_url, "resourceId": str(uuid.uuid4())}
            ],
        },
    }
    await _graph_post(f"/communications/calls/{call_id}/answer", body)
    logger.info("Answered call %s", call_id)


async def play_prompt(call_id: str, audio_url: str) -> str:
    """Play audio in the call. Returns the operation ID."""
    body = {
        "prompts": [{
            "@odata.type": "#microsoft.graph.mediaPrompt",
            "mediaInfo": {
                "@odata.type": "#microsoft.graph.mediaInfo",
                "uri": audio_url,
                "resourceId": str(uuid.uuid4()),
            },
        }],
    }
    result = await _graph_post(f"/communications/calls/{call_id}/playPrompt", body)
    return result.get("id", "")


async def record_response(call_id: str, max_seconds: int = 10) -> str:
    """Record the caller's response. Returns operation ID (recording fetched later)."""
    body = {
        "bargeInAllowed": False,
        "clientContext": str(uuid.uuid4()),
        "maxSilenceTimeoutInSeconds": 3,
        "maxRecordDurationInSeconds": max_seconds,
        "playBeep": True,
    }
    result = await _graph_post(f"/communications/calls/{call_id}/recordResponse", body)
    return result.get("id", "")


async def fetch_recording(recording_location: str) -> bytes:
    """Download a recording from the Graph-provided URL."""
    token = _token()
    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.get(recording_location, headers={"Authorization": f"Bearer {token}"})
        return r.content


async def hang_up(call_id: str) -> None:
    token = _token()
    async with httpx.AsyncClient(timeout=15.0) as client:
        await client.delete(
            f"{GRAPH_BASE}/communications/calls/{call_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
    logger.info("Hung up call %s", call_id)
