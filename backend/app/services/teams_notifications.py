"""
Proactive Teams DM notifications.

When an AccessRequestApproval row is created, we ping the approver in Teams.
They can tap Approve / Reject buttons right in the DM — no need to open a browser.

For this to work the approver must have messaged the bot at least once (so we have
their ConversationReference stored on their User row). If not, notification is a no-op.
"""
import json
import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from botbuilder.core import MessageFactory, TurnContext
from botbuilder.schema import ConversationReference, ConversationAccount, ChannelAccount

from app.models.user import User
from app.models.resource_approver import AccessRequestApproval, ApprovalRole

logger = logging.getLogger(__name__)


_ROLE_LABEL = {
    ApprovalRole.OWNER:    "resource owner",
    ApprovalRole.MANAGER:  "the requester's manager",
    ApprovalRole.OPS_LEAD: "an IT Ops Lead",
}


def _dict_to_conversation_reference(d: dict) -> ConversationReference:
    """Deserialize a stored JSON dict back into a ConversationReference."""
    def conv(c):
        if not c: return None
        return ConversationAccount(
            id=c.get("id"), name=c.get("name"),
            conversation_type=c.get("conversation_type"),
            tenant_id=c.get("tenant_id"),
            is_group=c.get("is_group"),
        )
    def acct(a):
        if not a: return None
        return ChannelAccount(
            id=a.get("id"), name=a.get("name"),
            aad_object_id=a.get("aad_object_id"),
            role=a.get("role"),
        )
    return ConversationReference(
        channel_id=d.get("channel_id") or d.get("channelId"),
        service_url=d.get("service_url") or d.get("serviceUrl"),
        conversation=conv(d.get("conversation")),
        bot=acct(d.get("bot")),
        user=acct(d.get("user")),
        activity_id=d.get("activity_id") or d.get("activityId"),
        locale=d.get("locale"),
    )


async def notify_approver_of_pending_request(
    approver: User,
    approval: AccessRequestApproval,
    requester_name: str,
    resource: str,
    reason: str,
    risk_level: str,
) -> bool:
    """DM the approver in Teams about a new approval waiting for them.
    Returns True if the notification was sent, False if the user isn't reachable on Teams.
    """
    if not approver.teams_conversation_reference:
        logger.info("No Teams conversation reference for %s — skipping DM", approver.email)
        return False

    try:
        from app.api.routes.teams import adapter
        from app.config import settings

        ref_dict = approver.teams_conversation_reference
        if isinstance(ref_dict, str):
            ref_dict = json.loads(ref_dict)
        ref = _dict_to_conversation_reference(ref_dict)

        role_label = _ROLE_LABEL.get(approval.approver_role, approval.approver_role.value)
        text = (
            f"🔔 **New access request needs your decision**\n\n"
            f"**{requester_name}** has requested access to **{resource}**.\n\n"
            f"*Reason:* {reason}\n"
            f"*Risk level:* {risk_level}\n"
            f"*You're being asked as:* {role_label}"
        )

        async def callback(turn_context: TurnContext):
            message = MessageFactory.text(text)
            message.suggested_actions = {
                "actions": [
                    {"type": "imBack", "title": "✓ Approve",
                     "value": f"__approve_{approval.id}__"},
                    {"type": "imBack", "title": "✗ Reject",
                     "value": f"__reject_{approval.id}__"},
                ]
            }
            await turn_context.send_activity(message)

        await adapter().continue_conversation(ref, callback, bot_id=settings.TEAMS_APP_ID)
        logger.info("Sent Teams notification to %s for approval %s", approver.email, approval.id)
        return True
    except Exception:
        logger.exception("Failed to send Teams notification to %s", approver.email)
        return False


async def notify_all_approvers(
    db: AsyncSession,
    request_id: UUID,
    requester: User,
    resource_name: str,
    reason: str,
    risk_level: str,
) -> int:
    """Notify every approver assigned to a request. Returns count of successful notifications."""
    result = await db.execute(
        select(AccessRequestApproval).where(AccessRequestApproval.access_request_id == request_id)
    )
    approvals = list(result.scalars().all())

    sent = 0
    for a in approvals:
        approver_result = await db.execute(select(User).where(User.id == a.approver_id))
        approver = approver_result.scalar_one_or_none()
        if not approver:
            continue
        if await notify_approver_of_pending_request(
            approver=approver, approval=a,
            requester_name=requester.name, resource=resource_name,
            reason=reason, risk_level=risk_level,
        ):
            sent += 1
    return sent


async def notify_requester_of_decision(
    requester: User,
    resource: str,
    approved: bool,
    approver_name: str | None = None,
    comment: str | None = None,
) -> bool:
    """DM the requester in Teams when their request is finally approved or rejected.
    Returns True if the DM was sent, False if the user isn't reachable on Teams.
    """
    if not requester.teams_conversation_reference:
        logger.info("No Teams conversation reference for %s — skipping completion DM", requester.email)
        return False

    try:
        from app.api.routes.teams import adapter
        from app.config import settings

        ref_dict = requester.teams_conversation_reference
        if isinstance(ref_dict, str):
            ref_dict = json.loads(ref_dict)
        ref = _dict_to_conversation_reference(ref_dict)

        if approved:
            text = (
                f"✅ **Access approved — you're all set!**\n\n"
                f"Your request for **{resource}** has been approved"
            )
            if approver_name:
                text += f" by **{approver_name}**"
            text += ".\n\n"
            if comment:
                text += f"*Approver's note:* {comment}\n\n"
            text += "IT will provision the access shortly. You'll receive setup details via email once it's live."
        else:
            text = (
                f"❌ **Access request was not approved**\n\n"
                f"Your request for **{resource}** has been rejected"
            )
            if approver_name:
                text += f" by **{approver_name}**"
            text += ".\n\n"
            if comment:
                text += f"*Reason:* {comment}\n\n"
            text += "If you think this is an error, reach out to the resource owner directly or contact IT support."

        async def callback(turn_context: TurnContext):
            await turn_context.send_activity(MessageFactory.text(text))

        await adapter().continue_conversation(ref, callback, bot_id=settings.TEAMS_APP_ID)
        logger.info("Sent decision DM to %s (approved=%s)", requester.email, approved)
        return True
    except Exception:
        logger.exception("Failed to send decision DM to %s", requester.email)
        return False
