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
from pydantic import BaseModel

from app.config import settings
from app.services import avatar_runner

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/avatar", tags=["avatar"])


async def _graph_token() -> str:
    """Fetch an application-only Graph access token using Teams bot app creds."""
    if not (settings.TEAMS_APP_ID and settings.TEAMS_APP_PASSWORD and settings.TEAMS_APP_TENANT_ID):
        raise HTTPException(status_code=503, detail="Teams bot creds not configured")
    url = f"https://login.microsoftonline.com/{settings.TEAMS_APP_TENANT_ID}/oauth2/v2.0/token"
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(url, data={
            "client_id": settings.TEAMS_APP_ID,
            "client_secret": settings.TEAMS_APP_PASSWORD,
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        })
        if resp.status_code != 200:
            logger.error("Graph token fetch failed %s: %s", resp.status_code, resp.text[:300])
            raise HTTPException(status_code=502, detail="Graph token fetch failed")
        return resp.json()["access_token"]


async def _create_teams_meeting() -> str | None:
    """Try to create a Teams meeting via Graph API (app-only).

    Returns the joinWebUrl on success, None on failure. On failure we fall back
    to AVATAR_FALLBACK_MEETING_URL.
    """
    if not settings.AVATAR_MEETING_ORGANIZER_AAD_ID:
        return None
    try:
        token = await _graph_token()
    except Exception as e:
        logger.warning("Graph token fetch failed: %s", e)
        return None

    url = f"https://graph.microsoft.com/v1.0/users/{settings.AVATAR_MEETING_ORGANIZER_AAD_ID}/onlineMeetings"
    body = {
        "subject": "Chat with Riya (IT Support)",
        "startDateTime": None,  # instant meeting
    }
    # Graph requires at least startDateTime to be set; use now+1min
    import datetime
    now = datetime.datetime.now(datetime.timezone.utc)
    body["startDateTime"] = now.isoformat().replace("+00:00", "Z")
    body["endDateTime"] = (now + datetime.timedelta(hours=2)).isoformat().replace("+00:00", "Z")
    body["lobbyBypassSettings"] = {"scope": "everyone", "isDialInBypassEnabled": True}

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            url,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=body,
        )
        if resp.status_code in (200, 201):
            data = resp.json()
            logger.info("Graph created meeting %s", data.get("id", "?"))
            return data.get("joinWebUrl")
        logger.warning("Graph meeting creation failed %s: %s",
                       resp.status_code, resp.text[:300])
        return None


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


class StartSessionRequest(BaseModel):
    # Optional — if not provided, we try Graph meeting creation then fall back
    # to settings.AVATAR_FALLBACK_MEETING_URL
    meeting_url: str | None = None


class StartSessionResponse(BaseModel):
    session_id: str
    meeting_url: str
    source: str  # "graph" | "fallback" | "provided"


@router.post("/start-session", response_model=StartSessionResponse)
async def start_session(body: StartSessionRequest = StartSessionRequest()):
    """Launch a headless Riya session that joins a Teams meeting.

    Precedence for the meeting URL:
      1. body.meeting_url (explicit)
      2. Graph-created meeting (if AVATAR_MEETING_ORGANIZER_AAD_ID configured)
      3. settings.AVATAR_FALLBACK_MEETING_URL
    """
    meeting_url: str | None = None
    source = "provided"

    if body.meeting_url:
        meeting_url = body.meeting_url
    else:
        meeting_url = await _create_teams_meeting()
        if meeting_url:
            source = "graph"
        elif settings.AVATAR_FALLBACK_MEETING_URL:
            meeting_url = settings.AVATAR_FALLBACK_MEETING_URL
            source = "fallback"

    if not meeting_url:
        raise HTTPException(
            status_code=400,
            detail="No meeting URL. Pass meeting_url, or configure AVATAR_FALLBACK_MEETING_URL, "
                   "or set AVATAR_MEETING_ORGANIZER_AAD_ID + grant Teams application access policy."
        )

    session = await avatar_runner.launch_riya_in_meeting(
        meeting_url=meeting_url,
        avatar_page_base=settings.AVATAR_PAGE_BASE,
    )

    return StartSessionResponse(
        session_id=session.session_id,
        meeting_url=meeting_url,
        source=source,
    )


@router.get("/sessions")
async def list_sessions():
    return {"sessions": avatar_runner.list_sessions()}


@router.post("/sessions/{session_id}/stop")
async def stop_session(session_id: str):
    stopped = await avatar_runner.stop_session(session_id)
    if not stopped:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"stopped": True}
