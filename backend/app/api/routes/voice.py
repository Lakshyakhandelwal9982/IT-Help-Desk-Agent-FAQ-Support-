"""
Voice chat route.

Three endpoints:
  - POST /api/voice/transcribe  — audio in → text out (STT only)
  - POST /api/voice/speak        — text in → audio out (TTS only)
  - POST /api/voice/chat         — audio in → agent response → audio out (full round-trip)

The /chat endpoint is the one that lets you talk to Riya. Upload a wav/mp3/m4a of your
question, you get back a wav of her spoken answer plus the transcript and intent.
"""
import asyncio
import logging
import uuid
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, Header
from fastapi.responses import Response, JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.auth import get_current_user
from app.database import get_db
from app.models.user import User, UserRole
from app.services import agent
from app.services.voice import transcribe_audio, synthesize_speech

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/voice", tags=["voice"])


@router.post("/transcribe")
async def transcribe(
    audio: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """Audio → text."""
    data = await audio.read()
    try:
        text = await transcribe_audio(data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {e}")
    return {"transcript": text}


@router.post("/speak")
async def speak(
    text: str = Form(...),
    current_user: User = Depends(get_current_user),
):
    """Text → audio (WAV 16kHz mono)."""
    try:
        audio_bytes = await synthesize_speech(text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Synthesis failed: {e}")
    return Response(content=audio_bytes, media_type="audio/wav")


@router.post("/chat")
async def voice_chat(
    audio: UploadFile = File(...),
    session_id: str | None = Form(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Full voice round-trip: audio question → Riya's spoken answer.

    Response headers include the transcript, intent, and session_id.
    Response body is the audio WAV of Riya's spoken answer.
    """
    data = await audio.read()

    # 1. Speech → Text
    try:
        transcript = await transcribe_audio(data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not transcribe your audio: {e}")

    if not transcript.strip():
        err_audio = await synthesize_speech("I couldn't hear you clearly. Could you try again?")
        return Response(
            content=err_audio, media_type="audio/wav",
            headers={"X-Transcript": "", "X-Error": "no_speech_detected"},
        )

    # 2. Run through the agent (same code path as Teams/web chat)
    session_uuid = uuid.UUID(session_id) if session_id else None
    try:
        result = await agent.process_query(
            query=transcript, session_id=session_uuid,
            user=current_user, db=db,
        )
    except Exception as e:
        logger.exception("Voice chat agent failure")
        raise HTTPException(status_code=500, detail=f"Agent error: {e}")

    # 3. Text → Speech
    try:
        answer_audio = await synthesize_speech(result.answer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not synthesize response: {e}")

    def _safe_header(s: str | None, limit: int = 500) -> str:
        if not s: return ""
        # HTTP headers are latin-1 and must not contain CR/LF/tab controls
        cleaned = s.replace("\n", " ").replace("\r", " ").replace("\t", " ")
        # Strip any non-latin1 (emoji, etc.) by encoding/replacing
        cleaned = cleaned.encode("latin-1", errors="replace").decode("latin-1")
        return cleaned[:limit]

    return Response(
        content=answer_audio,
        media_type="audio/wav",
        headers={
            "X-Transcript": _safe_header(transcript, 300),
            "X-Answer": _safe_header(result.answer, 500),
            "X-Session-Id": str(result.session_id),
            "X-Intent": _safe_header(result.intent, 200),
            "X-Is-Troubleshooting": str(result.is_troubleshooting).lower(),
            "X-Is-Resolved": str(result.is_resolved).lower(),
            "X-Is-Escalated": str(result.is_escalated).lower(),
            "X-Confidence": result.confidence,
        },
    )


# ── Bridge endpoint for the .NET Teams Calling Bot ────────────────────────────
# The Teams calling bot uses Azure Speech directly (STT + TTS) and only needs
# text-in / text-out from the agent. Authenticated via a shared secret header
# instead of user JWT because the caller is a server-to-server integration.

class CallTurnRequest(BaseModel):
    session_key: str           # opaque per-call identifier from the calling bot
    text: str                  # transcribed user utterance


class CallTurnResponse(BaseModel):
    answer: str
    confidence: str
    session_id: str
    is_troubleshooting: bool
    is_escalated: bool


async def _get_or_provision_call_user(session_key: str, db: AsyncSession) -> User:
    """A synthetic user per call session, so each call has its own DB session."""
    email = f"call-{session_key[:16]}@teams.local"
    existing = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing:
        return existing
    user = User(
        email=email,
        name="Teams Voice Caller",
        hashed_password="",
        role=UserRole.USER,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/call-turn", response_model=CallTurnResponse)
async def call_turn(
    body: CallTurnRequest,
    x_voice_secret: str | None = Header(default=None, alias="X-Voice-Secret"),
    db: AsyncSession = Depends(get_db),
):
    """Text-in / text-out turn for the .NET Teams Calling Bot."""
    if not settings.VOICE_BRIDGE_SECRET:
        raise HTTPException(status_code=503, detail="Voice bridge secret not configured")
    if x_voice_secret != settings.VOICE_BRIDGE_SECRET:
        raise HTTPException(status_code=401, detail="Invalid voice bridge secret")

    if not body.text.strip():
        return CallTurnResponse(
            answer="I didn't catch that. Could you say it again?",
            confidence="NONE", session_id="", is_troubleshooting=False, is_escalated=False,
        )

    caller = await _get_or_provision_call_user(body.session_key, db)
    try:
        result = await agent.process_query(
            query=body.text, session_id=None,
            user=caller, db=db,
        )
    except Exception as e:
        logger.exception("call-turn agent failure")
        raise HTTPException(status_code=500, detail=f"Agent error: {e}")

    return CallTurnResponse(
        answer=result.answer,
        confidence=result.confidence,
        session_id=str(result.session_id),
        is_troubleshooting=result.is_troubleshooting,
        is_escalated=result.is_escalated,
    )
