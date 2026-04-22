"""
Teams calling bot webhook route.

Service-hosted media — no MediaPlatform SDK required. All via Graph REST API.

CRITICAL: Teams expects the webhook to ACK fast (<1-2s). We launch async work
in background tasks and return 202 immediately, otherwise Teams terminates the
call as "callee could not be reached".
"""
import asyncio
import logging
import uuid
from fastapi import APIRouter, Request, Response, HTTPException
from fastapi.responses import Response as FastResponse

from app.services import teams_calls as tc
from app.services.voice import transcribe_audio, synthesize_speech
from app.database import AsyncSessionLocal
from app.models.user import User, UserRole, EmploymentType
from app.core.auth import hash_password
from app.services import agent
from sqlalchemy import select

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/teams/calls", tags=["teams-calls"])


@router.get("/audio/{audio_id}")
async def serve_audio(audio_id: str):
    data = tc.get_audio(audio_id)
    if not data:
        raise HTTPException(status_code=404, detail="Audio not found")
    return FastResponse(content=data, media_type="audio/wav")


async def _get_or_provision_caller(aad_object_id: str, display_name: str) -> User:
    email = f"teams-{aad_object_id}@teams.local"
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if user:
            return user
        user = User(
            email=email, name=display_name or "Teams Caller",
            role=UserRole.USER, employment_type=EmploymentType.FULL_TIME,
            hashed_password=hash_password(str(uuid.uuid4())),
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        logger.info("CALL: auto-provisioned user %s", email)
        return user


async def _handle_recording_complete(call_id: str, recording_url: str) -> None:
    try:
        wav_bytes = await tc.fetch_recording(recording_url)
        transcript = await transcribe_audio(wav_bytes)
        logger.info("CALL %s transcript: %s", call_id, transcript)

        if not transcript.strip():
            reply_audio = await synthesize_speech("I couldn't hear you clearly. Could you try again?")
            await tc.play_prompt(call_id, tc.register_audio(reply_audio))
            await tc.record_response(call_id)
            return

        call_state = tc._calls.get(call_id, {})
        user_id = call_state.get("user_id")
        session_uuid = call_state.get("session_id")

        async with AsyncSessionLocal() as db:
            user = None
            if user_id:
                r = await db.execute(select(User).where(User.id == user_id))
                user = r.scalar_one_or_none()
            if not user:
                return

            result = await agent.process_query(
                query=transcript, session_id=session_uuid, user=user, db=db,
            )
            tc._calls[call_id]["session_id"] = uuid.UUID(result.session_id)

        answer_audio = await synthesize_speech(result.answer)
        await tc.play_prompt(call_id, tc.register_audio(answer_audio))

        if not (result.is_resolved or result.is_escalated):
            await tc.record_response(call_id)
        else:
            follow_up = await synthesize_speech("Anything else I can help with?")
            await tc.play_prompt(call_id, tc.register_audio(follow_up))
            await tc.record_response(call_id)
    except Exception:
        logger.exception("CALL %s: turn handling failed", call_id)


async def _answer_incoming_call(call_id: str, aad_id: str, display_name: str) -> None:
    """Accept the call + greet. Runs in background so webhook returns fast."""
    try:
        logger.info("CALL %s: answering — caller=%s (%s)", call_id, display_name, aad_id)
        user = await _get_or_provision_caller(aad_id, display_name)
        tc._calls[call_id] = {"user_id": user.id, "session_id": None}

        greeting_bytes = await synthesize_speech(
            "Hi, Riya here from IT Support. What can I help you with today?"
        )
        greeting_url = tc.register_audio(greeting_bytes)
        logger.info("CALL %s: greeting audio at %s", call_id, greeting_url)

        await tc.answer_call(call_id, greeting_url)
        logger.info("CALL %s: answer request sent to Graph", call_id)
    except Exception:
        logger.exception("CALL %s: answer failed", call_id)


async def _process_notification(notification: dict) -> None:
    try:
        change = notification.get("changeType")
        resource = notification.get("resourceData", {})
        state = resource.get("state")
        resource_url = notification.get("resourceUrl") or notification.get("resource") or ""
        call_id = resource_url.rstrip("/").split("/")[-1]

        logger.info("CALL_WEBHOOK: change=%s state=%s call_id=%s", change, state, call_id)

        if change == "created" and state in ("incoming", "establishing"):
            src = resource.get("source", {}).get("identity", {}).get("user", {}) or {}
            aad_id = src.get("id", "")
            display_name = src.get("displayName", "Teams Caller")
            await _answer_incoming_call(call_id, aad_id, display_name)

        elif change == "updated" and state == "established":
            logger.info("CALL %s: established — starting to listen", call_id)
            await tc.record_response(call_id)

        elif change == "updated":
            # Could be a playPrompt/recordResponse operation completion
            odata = resource.get("@odata.type", "")
            if "recordOperation" in odata or "playPromptOperation" in odata:
                result_info = resource.get("resultInfo", {})
                location = result_info.get("recordingLocation")
                if location:
                    logger.info("CALL %s: recording ready at %s", call_id, location)
                    await _handle_recording_complete(call_id, location)
                else:
                    logger.info("CALL %s: operation completed: %s", call_id, odata)

        elif change == "deleted" or state == "terminated":
            reason = resource.get("resultInfo", {}).get("message", "")
            termination_reason = resource.get("terminationReason", "")
            logger.info("CALL %s: terminated — %s / %s", call_id, termination_reason, reason)
            tc._calls.pop(call_id, None)
    except Exception:
        logger.exception("CALL_WEBHOOK: failed to process notification")


@router.post("")
async def calling_webhook(request: Request):
    """Webhook from Graph Communications. ACK fast, process async."""
    try:
        body = await request.json()
    except Exception:
        logger.exception("CALL_WEBHOOK: couldn't parse body")
        return Response(status_code=202)

    for notif in body.get("value", []):
        asyncio.create_task(_process_notification(notif))

    return Response(status_code=202)
