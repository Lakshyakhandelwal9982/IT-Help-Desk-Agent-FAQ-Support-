"""
Avatar video session routes.

The Riya avatar runs in a browser page (served from /static/avatar.html). That page:
  - Calls GET /api/avatar/speech-token to get a short-lived Speech token
  - Uses Azure TTS Avatar SDK to render Riya's face to canvas
  - (Phase 3) Uses ACS SDK to join a Teams meeting with the canvas as its video
  - POSTs user speech to /api/voice/call-turn for answers

This route returns the ephemeral tokens and config the browser needs — never the
static Azure keys themselves (those stay server-side).
"""
import logging
import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/avatar", tags=["avatar"])


def _get_acs_identity_client():
    """Lazy import ACS — keeps backend bootable even if SDK not installed."""
    from azure.communication.identity import CommunicationIdentityClient
    if not settings.ACS_CONNECTION_STRING:
        raise HTTPException(status_code=503, detail="ACS connection string not configured")
    return CommunicationIdentityClient.from_connection_string(settings.ACS_CONNECTION_STRING)


@router.get("/speech-token")
async def speech_token():
    """Mint a short-lived Azure Speech token for the browser.

    We never ship the static AZURE_AVATAR_SPEECH_KEY to the browser — instead
    we exchange it server-side for a 10-minute JWT that the Speech SDK accepts.
    """
    key = settings.AZURE_AVATAR_SPEECH_KEY or settings.AZURE_SPEECH_KEY
    region = settings.AZURE_AVATAR_SPEECH_REGION or settings.AZURE_SPEECH_REGION

    if not key or not region:
        raise HTTPException(status_code=503, detail="Avatar speech credentials not configured")

    url = f"https://{region}.api.cognitive.microsoft.com/sts/v1.0/issueToken"
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(url, headers={"Ocp-Apim-Subscription-Key": key})
        if resp.status_code != 200:
            logger.error("Speech token fetch failed %s: %s", resp.status_code, resp.text[:200])
            raise HTTPException(status_code=502, detail="Speech token fetch failed")
        token = resp.text

    return JSONResponse({
        "token": token,
        "region": region,
        "voice": settings.AZURE_SPEECH_VOICE or "en-IN-NeerjaNeural",
        "avatar_character": "lisa",
        "avatar_style": "casual-sitting",
    })


@router.get("/config")
async def avatar_config():
    """Bootstrap config for the avatar browser page.

    NOTE: we include VOICE_BRIDGE_SECRET here because the browser needs it to
    call /api/voice/call-turn. This is acceptable for local demo use where the
    avatar page is only served to trusted users on localhost / same-origin.
    For production, replace with a session-scoped short-lived token.
    """
    return {
        "backend_base": "",  # relative — served from same origin
        "voice_bridge_endpoint": "/api/voice/call-turn",
        "voice_bridge_secret": settings.VOICE_BRIDGE_SECRET,
        "voice": settings.AZURE_SPEECH_VOICE or "en-IN-NeerjaNeural",
    }


@router.post("/acs-token")
async def acs_token():
    """Mint a short-lived ACS access token for the browser to join a Teams meeting.

    Creates a throwaway ACS identity (no persistent record — each call gets its own)
    and issues a token scoped to `voip` (audio/video calling). The browser uses this
    to authenticate with the ACS Calling SDK and join a Teams meeting via its URL.
    """
    try:
        client = _get_acs_identity_client()
        user = client.create_user()
        token_result = client.get_token(user, scopes=["voip"])
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("ACS token issuance failed")
        raise HTTPException(status_code=502, detail=f"ACS token issuance failed: {e}")

    # expires_on may be a datetime or a string depending on SDK version
    exp = token_result.expires_on
    if hasattr(exp, "isoformat"):
        exp = exp.isoformat()

    return JSONResponse({
        "token": token_result.token,
        "expires_on": exp,
        "user_id": user.properties["id"],
    })
