"""
Microsoft Teams integration.

Inbound: Bot Framework posts to POST /api/teams/messages with an Activity.
  - We save the user's ConversationReference on every message (for proactive messaging later).
  - Intercept sentinel values for button clicks (troubleshooting Yes/No, rating, approve/reject).
  - Otherwise route through agent.process_query() — same code path as web UI.

Outbound (proactive): app/services/teams_notifications.py calls send_proactive_message()
  with a stored ConversationReference to DM approvers when a request lands in their queue.
"""
import json
import logging
import uuid
from fastapi import APIRouter, Request, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from botbuilder.core import (
    BotFrameworkAdapter,
    BotFrameworkAdapterSettings,
    TurnContext,
    MessageFactory,
)
from botbuilder.schema import Activity, ActivityTypes, ChannelAccount, ConversationReference

from app.config import settings
from app.database import get_db, AsyncSessionLocal
from app.models.user import User, UserRole, EmploymentType
from app.core.auth import hash_password
from app.services import agent
from app.services.access_request_service import decide_approval

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/teams", tags=["teams"])

_adapter_settings = BotFrameworkAdapterSettings(
    app_id=settings.TEAMS_APP_ID,
    app_password=settings.TEAMS_APP_PASSWORD,
    channel_auth_tenant=settings.TEAMS_APP_TENANT_ID,
)
_adapter = BotFrameworkAdapter(_adapter_settings)


def adapter() -> BotFrameworkAdapter:
    """Public accessor for the adapter (used by notification service)."""
    return _adapter


async def _get_or_provision_user(activity: Activity, db: AsyncSession) -> User:
    sender: ChannelAccount = activity.from_property
    teams_user_id = sender.aad_object_id or sender.id
    email = f"teams-{teams_user_id}@teams.local"

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user:
        return user

    user = User(
        email=email,
        name=sender.name or "Teams User",
        role=UserRole.USER,
        employment_type=EmploymentType.FULL_TIME,
        hashed_password=hash_password(str(uuid.uuid4())),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    logger.info("Auto-provisioned Teams user: %s (%s)", sender.name, email)
    return user


def _ref_to_dict(ref: ConversationReference) -> dict:
    """Serialize a ConversationReference to a JSON-safe dict."""
    def account_dict(a):
        if not a:
            return None
        return {
            "id": getattr(a, "id", None),
            "name": getattr(a, "name", None),
            "aad_object_id": getattr(a, "aad_object_id", None),
            "role": getattr(a, "role", None),
        }
    def conv_dict(c):
        if not c:
            return None
        return {
            "id": getattr(c, "id", None),
            "name": getattr(c, "name", None),
            "conversation_type": getattr(c, "conversation_type", None),
            "tenant_id": getattr(c, "tenant_id", None),
            "is_group": getattr(c, "is_group", None),
        }
    return {
        "channel_id": ref.channel_id,
        "service_url": ref.service_url,
        "conversation": conv_dict(ref.conversation),
        "bot": account_dict(ref.bot),
        "user": account_dict(ref.user),
        "activity_id": ref.activity_id,
        "locale": ref.locale,
    }


async def _save_conversation_reference(user: User, activity: Activity, db: AsyncSession) -> None:
    """Save the user's ConversationReference so we can DM them proactively later."""
    try:
        ref = TurnContext.get_conversation_reference(activity)
        user.teams_conversation_reference = _ref_to_dict(ref)
        await db.commit()
        logger.info("Saved conversation reference for %s", user.email)
    except Exception:
        logger.exception("Failed to save conversation reference")


def _build_teams_response(result) -> Activity:
    text = result.answer

    if result.is_troubleshooting:
        message = MessageFactory.text(text)
        message.suggested_actions = {
            "actions": [
                {"type": "imBack", "title": "Yes, fixed", "value": "__step_resolved_yes__"},
                {"type": "imBack", "title": "No, still an issue", "value": "__step_resolved_no__"},
            ]
        }
        return message

    if result.show_rating:
        message = MessageFactory.text(text + "\n\nHow would you rate this interaction?")
        message.suggested_actions = {
            "actions": [
                {"type": "imBack", "title": f"{n} ⭐", "value": f"__rate_{n}__"}
                for n in range(1, 6)
            ]
        }
        return message

    return MessageFactory.text(text)


async def _handle_approval_click(message_text: str, user: User, turn_context: TurnContext, db: AsyncSession) -> bool:
    """Handle Approve/Reject button clicks from Teams. Returns True if this was an approval action."""
    if not (message_text.startswith("__approve_") or message_text.startswith("__reject_")):
        return False

    approve = message_text.startswith("__approve_")
    token = message_text.removeprefix("__approve_").removeprefix("__reject_").removesuffix("__")
    try:
        approval_id = uuid.UUID(token)
    except ValueError:
        await turn_context.send_activity(MessageFactory.text("I couldn't process that button. Please try again."))
        return True

    try:
        req = await decide_approval(
            approval_id=approval_id,
            approve=approve, comment=None,
            approver=user, db=db,
        )
        verb = "Approved" if approve else "Rejected"
        status_msg = {
            "approved": "all approvals received — access granted.",
            "rejected": "request has been rejected.",
            "pending_approval": "decision recorded, awaiting other approvers.",
        }.get(req.status.value, f"request now {req.status.value}")
        await turn_context.send_activity(
            MessageFactory.text(f"✓ {verb}. The {status_msg}")
        )
    except PermissionError as e:
        await turn_context.send_activity(MessageFactory.text(f"Sorry — {e}"))
    except ValueError as e:
        await turn_context.send_activity(MessageFactory.text(f"Couldn't process that: {e}"))
    except Exception:
        logger.exception("Approval click failed")
        await turn_context.send_activity(MessageFactory.text("Something went wrong processing that approval."))
    return True


_conversation_to_session: dict[str, uuid.UUID] = {}


# Intents that trigger the "Riya joins video meeting" flow
_CALL_ME_PATTERNS = (
    "call me", "video call", "start a call", "face to face", "let's talk", "lets talk",
    "can i see you", "can you come on call", "come on call", "join a call",
    "video chat", "see you", "meet me", "riya on call",
)


async def _handle_call_me_intent(text: str, turn_context: TurnContext) -> bool:
    """If user asks for a video call with Riya, spawn a headless session and reply with the link."""
    if not text:
        return False
    t = text.lower().strip()
    if not any(p in t for p in _CALL_ME_PATTERNS):
        return False

    try:
        from app.services import avatar_runner
        from app.config import settings as _s

        # Resolve meeting URL: fallback URL first (Graph path needs org AAD + policy)
        meeting_url = _s.AVATAR_FALLBACK_MEETING_URL
        if not meeting_url:
            await turn_context.send_activity(MessageFactory.text(
                "I'd love to hop on a video call, but my video meeting link isn't configured yet. "
                "Please ask an admin to set AVATAR_FALLBACK_MEETING_URL in the backend config."
            ))
            return True

        await turn_context.send_activity(MessageFactory.text(
            "Sure! Let me get set up — I'll join you on video in a few seconds. "
            f"Join this meeting and you'll see me there:\n\n{meeting_url}"
        ))

        # Stop any existing Riya sessions so we don't stack up zombies
        for existing in avatar_runner.list_sessions():
            logger.info("Stopping existing Riya session %s before launching new one",
                        existing["session_id"])
            await avatar_runner.stop_session(existing["session_id"])

        # Spawn Riya in a background task so we don't block the reply
        import asyncio
        asyncio.create_task(avatar_runner.launch_riya_in_meeting(
            meeting_url=meeting_url,
            avatar_page_base=_s.AVATAR_PAGE_BASE,
        ))
        return True
    except Exception as e:
        logger.exception("Call-me intent failed")
        await turn_context.send_activity(MessageFactory.text(
            f"Hmm, I couldn't start the video call — {e}. You can still chat with me here though."
        ))
        return True


async def _handle_turn(turn_context: TurnContext, db: AsyncSession) -> None:
    activity = turn_context.activity

    if activity.type != ActivityTypes.message:
        if activity.type == ActivityTypes.conversation_update:
            members = activity.members_added or []
            for m in members:
                if m.id != activity.recipient.id:
                    await turn_context.send_activity(MessageFactory.text(
                        "Hi! I'm the IT Help Desk Agent. Ask me any IT question — "
                        "Wi-Fi, laptop issues, access requests, anything."
                    ))
        return

    user = await _get_or_provision_user(activity, db)
    await _save_conversation_reference(user, activity, db)

    message_text = (activity.text or "").strip()

    # Approve/Reject button clicks from proactive DMs
    if await _handle_approval_click(message_text, user, turn_context, db):
        return

    # "Call me" intent — spawn a video session with Riya
    if await _handle_call_me_intent(message_text, turn_context):
        return

    step_resolved = None
    if message_text == "__step_resolved_yes__":
        step_resolved = True
        message_text = "Yes"
    elif message_text == "__step_resolved_no__":
        step_resolved = False
        message_text = "No"
    elif message_text.startswith("__rate_") and message_text.endswith("__"):
        try:
            rating = int(message_text.removeprefix("__rate_").removesuffix("__"))
            conv_id = activity.conversation.id
            session_uuid = _conversation_to_session.get(conv_id)
            if session_uuid:
                await agent.submit_rating(
                    session_id=session_uuid, rating=rating, user_id=user.id, db=db,
                )
            await turn_context.send_activity(MessageFactory.text("Thanks for the feedback!"))
            return
        except (ValueError, KeyError):
            pass

    conversation_id = activity.conversation.id
    session_uuid = _conversation_to_session.get(conversation_id)

    result = await agent.process_query(
        query=message_text,
        session_id=session_uuid,
        user=user,
        db=db,
        user_confirmed_step_resolved=step_resolved,
    )
    _conversation_to_session[conversation_id] = uuid.UUID(result.session_id)

    reply = _build_teams_response(result)
    await turn_context.send_activity(reply)


@router.post("/messages")
async def messages(request: Request, db: AsyncSession = Depends(get_db)):
    if "application/json" not in request.headers.get("Content-Type", ""):
        raise HTTPException(status_code=415, detail="Expected application/json")

    body = await request.json()
    activity = Activity().deserialize(body)
    auth_header = request.headers.get("Authorization", "")

    async def on_turn(turn_context: TurnContext):
        await _handle_turn(turn_context, db)

    try:
        response = await _adapter.process_activity(activity, auth_header, on_turn)
        if response:
            return response.body
        return {"status": "ok"}
    except Exception as e:
        logger.exception("Teams message handling failed")
        raise HTTPException(status_code=500, detail=str(e))
