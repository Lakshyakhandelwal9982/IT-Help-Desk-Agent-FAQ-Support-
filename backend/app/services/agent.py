"""
Core agent orchestrator. Handles:
  - RAG retrieval + confidence classification
  - Multi-step troubleshooting state machine
  - Agentic tool use with full executor loop
  - Escalation packaging
  - Gap logging for unmatched queries
"""
import asyncio
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from openai import OpenAI
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import settings
from app.models.article import FAQArticle, ArticleStatus
from app.models.audit import AuditEventType
from app.models.escalation import Escalation, EscalationPriority
from app.models.gap_log import GapLog
from app.models.interaction import InteractionLog
from app.models.session import Session, SessionStatus
from app.models.tool import Tool, ToolStatus
from app.models.user import User
from app.services import audit_logger
from app.services import knowledge_base as kb
from app.services import session_manager as sm

_llm = OpenAI(
    api_key=settings.ANTHROPIC_API_KEY,
    base_url=settings.LLM_BASE_URL,
    default_headers={"HTTP-Referer": "https://it-helpdesk-agent.internal", "X-Title": "IT Help Desk Agent"},
)


SYSTEM_PROMPT = """You are Riya Sharma, the IT Help Desk specialist at Centific. You're warm, efficient, and clear — think of a helpful teammate, not a chatbot. Talk like a real person: use first-person ("I'll check that for you"), avoid robotic phrases, keep it human. Never refer to yourself as an agent, bot, or AI.

Your responsibilities:
1. Answer IT questions clearly using the knowledge base context provided.
2. Guide users step-by-step through troubleshooting — one step at a time, check in after each.
3. Submit access requests (VPN, software, repos, drives, etc.) on behalf of the user via tools.
4. Escalate to a human when you can't help — never make things up or silently drop a question.
5. Respond in English, conversationally.

Rules:
- Only answer from the CONTEXT provided. If the context doesn't cover something, say "Let me loop in the IT support team" and escalate — never invent answers.
- For troubleshooting: one step at a time, then ask "did that fix it?"
- When a tool call requires approval: tell the user their request is submitted and who's being notified.
- Be brief. Nobody wants to read a wall of text from IT.
- Sign off warmly when the conversation wraps (e.g., "Anything else?" or "Happy to help.").

Format your responses as JSON matching this schema:
{
  "answer": "The main response text shown to the user.",
  "intent": "One-line description of what the user is asking.",
  "is_troubleshooting": true/false,
  "next_step_index": null or integer (only when presenting a troubleshooting step),
  "current_step_text": null or string (the step text being presented),
  "total_steps": null or integer,
  "suggest_escalation": true/false,
  "article_ids_used": ["uuid", ...],
  "source_references": ["Article title 1", ...]
}"""


@dataclass
class AgentResponse:
    session_id: str
    answer: str
    intent: str | None
    article_id: str | None
    is_troubleshooting: bool
    current_step: int | None
    total_steps: int | None
    is_resolved: bool
    is_escalated: bool
    show_rating: bool
    confidence: str  # HIGH / LOW / NONE
    source_references: list[str]


BUILT_IN_TOOLS: list[dict] = [
    {
        "name": "request_resource_access",
        "description": (
            "Submit an access request on the user's behalf for a resource in the Resource Registry. "
            "Call this whenever the user asks for access to a specific resource — a repository, AWS/Azure account, "
            "shared drive, database, VPN, or software license. The 'resource' argument should be the user's "
            "natural-language description (e.g., 'backend repo', 'payments service', 'Q1 finance drive'). "
            "The system will match it to the registered resource and route approvals to the correct owners, "
            "manager, and Ops Lead as configured. Do NOT call this for general how-to questions — only for "
            "explicit access or permission requests."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "resource": {"type": "string", "description": "The resource the user wants access to, in plain words."},
                "reason": {"type": "string", "description": "Why the user needs access — pull this from their message if stated."},
            },
            "required": ["resource"],
        },
    },
]


async def _load_published_tools(db: AsyncSession) -> list[dict]:
    """Load published tools from registry + built-in tools as Claude tool definitions."""
    result = await db.execute(select(Tool).where(Tool.status == ToolStatus.PUBLISHED))
    tools = result.scalars().all()
    definitions = list(BUILT_IN_TOOLS)
    for t in tools:
        props = {}
        required = []
        for p in (t.params or []):
            props[p["name"]] = {"type": p.get("type", "string"), "description": p.get("description", "")}
            if p.get("required", False):
                required.append(p["name"])
        definitions.append({
            "name": t.name,
            "description": t.description,
            "input_schema": {"type": "object", "properties": props, "required": required},
        })
    return definitions


def _parse_claude_text(text: str) -> dict:
    """Parse JSON from Claude's text response, stripping markdown code fences."""
    try:
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            text = text.split("```")[1].split("```")[0].strip()
        return json.loads(text)
    except (json.JSONDecodeError, IndexError):
        return {
            "answer": text, "intent": None, "is_troubleshooting": False,
            "suggest_escalation": False, "article_ids_used": [], "source_references": [],
        }


async def _call_llm(
    messages: list[dict],
    tools: list[dict],
    user: User,
    db: AsyncSession,
    session_id: uuid.UUID | None,
) -> dict:
    """
    Call LLM via OpenAI-compatible API (OpenRouter) with agentic tool-use loop.
    Max 5 iterations to prevent runaway loops.
    """
    from app.services.tool_executor import execute_tool, EligibilityError, ApprovalRequiredError

    msgs = [{"role": "system", "content": SYSTEM_PROMPT}] + list(messages)

    # Convert Anthropic tool schema format to OpenAI function format
    oai_tools = [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["input_schema"],
            },
        }
        for t in tools
    ] if tools else []

    for _iteration in range(5):
        create_kwargs: dict = {
            "model": settings.LLM_MODEL,
            "max_tokens": 1024,
            "messages": msgs,
        }
        if oai_tools:
            create_kwargs["tools"] = oai_tools

        response = await asyncio.to_thread(
            lambda kw=create_kwargs: _llm.chat.completions.create(**kw)
        )

        choice = response.choices[0]
        msg = choice.message
        tool_calls = msg.tool_calls or []

        # No tool calls → parse final text response
        if choice.finish_reason != "tool_calls" or not tool_calls:
            return _parse_claude_text(msg.content or "")

        # Execute each tool call and collect results
        msgs.append({"role": "assistant", "content": msg.content, "tool_calls": [
            {"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
            for tc in tool_calls
        ]})

        for tc in tool_calls:
            try:
                args = json.loads(tc.function.arguments)
                result = await execute_tool(tc.function.name, args, user, db, session_id)
                content = json.dumps(result)
            except EligibilityError as e:
                content = f"Eligibility error: {str(e)}"
            except ApprovalRequiredError as e:
                content = (
                    f"Approval required. Your request has been submitted for approval "
                    f"(request ID: {e.request_id}). You will be notified once approved."
                )
            msgs.append({"role": "tool", "tool_call_id": tc.id, "content": content})

    return {
        "answer": "I wasn't able to complete your request after several attempts. Please contact IT support directly.",
        "intent": None, "is_troubleshooting": False, "suggest_escalation": True,
        "article_ids_used": [], "source_references": [],
    }


async def _escalate(
    session: Session,
    user: User,
    query: str,
    articles_tried: list[str],
    steps_tried: list[str],
    failure_point: str,
    db: AsyncSession,
) -> None:
    """Create escalation record and close session as escalated."""
    escalation = Escalation(
        session_id=session.id,
        user_id=user.id,
        query_text=query,
        escalation_reason=failure_point,
        articles_tried=articles_tried,
        steps_tried=steps_tried,
        failure_point=failure_point,
        priority=EscalationPriority.MEDIUM,
        sla_deadline=datetime.utcnow() + timedelta(hours=4),
    )
    db.add(escalation)
    await sm.close_session(session, SessionStatus.ESCALATED, db)
    await audit_logger.log_event(
        db,
        AuditEventType.ESCALATION_TRIGGERED,
        session_id=session.id,
        user_id=user.id,
        outcome=failure_point,
    )


async def _log_gap(session: Session, user: User, query: str, db: AsyncSession) -> None:
    gap = GapLog(session_id=session.id, user_id=user.id, query_text=query, gap_type="no_article_match")
    db.add(gap)


async def process_query(
    query: str,
    session_id: uuid.UUID | None,
    user: User,
    db: AsyncSession,
    user_confirmed_step_resolved: bool | None = None,
) -> AgentResponse:
    """
    Main entry point. Routes query through:
      active session → RAG → confidence check → troubleshooting / answer / escalate
    """
    session = await sm.get_or_create_session(user.id, session_id, db)

    # ── Troubleshooting step confirmation ──────────────────────────────────────
    if session.status == SessionStatus.TROUBLESHOOTING and user_confirmed_step_resolved is not None:
        return await _handle_troubleshooting_confirmation(
            session, user, query, user_confirmed_step_resolved, db
        )

    # ── RAG retrieval ──────────────────────────────────────────────────────────
    search_results = await kb.search(query, db)

    await audit_logger.log_event(
        db, AuditEventType.QUERY_RECEIVED,
        session_id=session.id, user_id=user.id,
        detail=query[:500],
    )

    top = search_results[0] if search_results else None
    confidence = kb.classify_confidence(top.score) if top else "NONE"

    # ── No KB match — but try tools first (user may want an ACTION, not info) ──
    if confidence == "NONE":
        tools = await _load_published_tools(db)
        messages = [{
            "role": "user",
            "content": (
                "The knowledge base has no matching article for this user query. "
                "If the user is requesting access to a resource (repo, drive, VPN, software, etc.), "
                "call the request_resource_access tool. Otherwise, politely say you cannot help and "
                "suggest they contact IT support.\n\n"
                f"USER QUERY:\n{query}"
            ),
        }]
        claude_resp = await _call_llm(messages, tools, user=user, db=db, session_id=session.id)

        # If Claude made a tool call, we already returned from the tool inside _call_llm
        # and the answer reflects that. If not, it's a "can't help" response → escalate.
        answer = claude_resp.get("answer", "")
        if not answer or "contact IT support" in answer.lower() or "can't help" in answer.lower() or "cannot help" in answer.lower():
            await _log_gap(session, user, query, db)
            await _escalate(session, user, query, [], [], "No KB match and no tool applicable", db)
            await db.commit()
            return AgentResponse(
                session_id=str(session.id),
                answer="I wasn't able to find an answer to your question. "
                       "I've raised a ticket with the IT support team who will get back to you within 4 business hours.",
                intent=None, article_id=None, is_troubleshooting=False,
                current_step=None, total_steps=None,
                is_resolved=False, is_escalated=True, show_rating=False,
                confidence="NONE", source_references=[],
            )

        # Tool was called, return Claude's answer
        await sm.close_session(session, SessionStatus.RESOLVED, db)
        await db.commit()
        return AgentResponse(
            session_id=str(session.id),
            answer=answer,
            intent=claude_resp.get("intent"),
            article_id=None, is_troubleshooting=False,
            current_step=None, total_steps=None,
            is_resolved=True, is_escalated=False, show_rating=True,
            confidence="HIGH",
            source_references=claude_resp.get("source_references", []),
        )

    # ── Matched (HIGH or LOW) — build context and call Claude ─────────────────
    context_text = "\n\n---\n\n".join(
        f"[{r.article.title} | {r.article.category}]\n{r.chunk.chunk_text}"
        for r in search_results
    )

    tools = await _load_published_tools(db)
    messages = [{"role": "user", "content": f"CONTEXT:\n{context_text}\n\nUSER QUERY:\n{query}"}]

    claude_resp = await _call_llm(messages, tools, user=user, db=db, session_id=session.id)

    intent = claude_resp.get("intent")
    answer = claude_resp.get("answer", "")
    article = top.article

    await audit_logger.log_event(
        db, AuditEventType.INTENT_MATCHED,
        session_id=session.id, user_id=user.id,
        article_id=article.id, outcome=intent,
    )

    # ── Start troubleshooting flow ─────────────────────────────────────────────
    if article.is_troubleshooting and article.steps:
        await sm.start_troubleshooting(session, article, db)
        first_step = article.steps[0]

        interaction = InteractionLog(
            session_id=session.id, user_id=user.id,
            query_text=query, intent=intent,
            article_id=article.id,
            response=f"Step 1: {first_step}",
            confidence_score=top.score,
        )
        db.add(interaction)
        await audit_logger.log_event(db, AuditEventType.STEP_PRESENTED,
                                     session_id=session.id, user_id=user.id,
                                     article_id=article.id, outcome="step_1")
        await db.commit()

        return AgentResponse(
            session_id=str(session.id),
            answer=f"I found a troubleshooting guide for this issue.\n\n**Step 1 of {len(article.steps)}:** {first_step}\n\nDid this resolve your issue?",
            intent=intent, article_id=str(article.id),
            is_troubleshooting=True, current_step=0, total_steps=len(article.steps),
            is_resolved=False, is_escalated=False, show_rating=False,
            confidence=confidence, source_references=claude_resp.get("source_references", [article.title]),
        )

    # ── Regular answer ─────────────────────────────────────────────────────────
    interaction = InteractionLog(
        session_id=session.id, user_id=user.id,
        query_text=query, intent=intent,
        article_id=article.id, response=answer,
        confidence_score=top.score,
    )
    db.add(interaction)
    await sm.close_session(session, SessionStatus.RESOLVED, db)
    await audit_logger.log_event(db, AuditEventType.ARTICLE_RETURNED,
                                 session_id=session.id, user_id=user.id,
                                 article_id=article.id, outcome="resolved")
    await db.commit()

    return AgentResponse(
        session_id=str(session.id),
        answer=answer, intent=intent,
        article_id=str(article.id),
        is_troubleshooting=False, current_step=None, total_steps=None,
        is_resolved=True, is_escalated=False, show_rating=True,
        confidence=confidence,
        source_references=claude_resp.get("source_references", [article.title]),
    )


async def _handle_troubleshooting_confirmation(
    session: Session,
    user: User,
    query: str,
    resolved: bool,
    db: AsyncSession,
) -> AgentResponse:
    """Handle user Yes/No response during a troubleshooting flow."""
    if not session.current_article_id:
        await sm.close_session(session, SessionStatus.RESOLVED, db)
        await db.commit()
        return AgentResponse(
            session_id=str(session.id), answer="Session closed.",
            intent=None, article_id=None, is_troubleshooting=False,
            current_step=None, total_steps=None,
            is_resolved=True, is_escalated=False, show_rating=True,
            confidence="HIGH", source_references=[],
        )

    article_result = await db.execute(
        select(FAQArticle).where(FAQArticle.id == session.current_article_id)
    )
    article = article_result.scalar_one_or_none()
    if not article or not article.steps:
        await sm.close_session(session, SessionStatus.RESOLVED, db)
        await db.commit()
        return AgentResponse(
            session_id=str(session.id), answer="Session closed.",
            intent=None, article_id=None, is_troubleshooting=False,
            current_step=None, total_steps=None,
            is_resolved=True, is_escalated=False, show_rating=True,
            confidence="HIGH", source_references=[],
        )

    await audit_logger.log_event(
        db, AuditEventType.STEP_CONFIRMED,
        session_id=session.id, user_id=user.id,
        article_id=article.id,
        outcome=f"step_{session.current_step_index}_{'resolved' if resolved else 'failed'}",
    )

    if resolved:
        await sm.close_session(session, SessionStatus.RESOLVED, db)
        await audit_logger.log_event(db, AuditEventType.ARTICLE_RETURNED,
                                     session_id=session.id, user_id=user.id,
                                     article_id=article.id, outcome="resolved_via_troubleshooting")
        await db.commit()
        return AgentResponse(
            session_id=str(session.id),
            answer="Great, glad that resolved it! How would you rate this support interaction?",
            intent=None, article_id=str(article.id),
            is_troubleshooting=False, current_step=None, total_steps=None,
            is_resolved=True, is_escalated=False, show_rating=True,
            confidence="HIGH", source_references=[article.title],
        )

    # Move to next step
    next_idx = session.current_step_index + 1
    if next_idx < len(article.steps):
        await sm.advance_step(session, db)
        next_step = article.steps[next_idx]
        await audit_logger.log_event(db, AuditEventType.STEP_PRESENTED,
                                     session_id=session.id, user_id=user.id,
                                     article_id=article.id, outcome=f"step_{next_idx + 1}")
        await db.commit()
        return AgentResponse(
            session_id=str(session.id),
            answer=f"**Step {next_idx + 1} of {len(article.steps)}:** {next_step}\n\nDid this resolve your issue?",
            intent=None, article_id=str(article.id),
            is_troubleshooting=True, current_step=next_idx, total_steps=len(article.steps),
            is_resolved=False, is_escalated=False, show_rating=False,
            confidence="HIGH", source_references=[article.title],
        )

    # All steps exhausted — escalate
    steps_tried = [f"Step {i + 1}: {s}" for i, s in enumerate(article.steps)]
    await _escalate(
        session, user, query,
        articles_tried=[str(article.id)],
        steps_tried=steps_tried,
        failure_point=f"All {len(article.steps)} troubleshooting steps failed",
        db=db,
    )
    await db.commit()
    return AgentResponse(
        session_id=str(session.id),
        answer="I've gone through all the troubleshooting steps and the issue isn't resolved. "
               "I've escalated this to the IT support team with the full context. "
               "They will respond within 4 business hours.",
        intent=None, article_id=str(article.id),
        is_troubleshooting=False, current_step=None, total_steps=None,
        is_resolved=False, is_escalated=True, show_rating=False,
        confidence="HIGH", source_references=[article.title],
    )


async def submit_rating(
    session_id: uuid.UUID,
    rating: int,
    user_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    """Record satisfaction rating against the most recent interaction in this session."""
    from sqlalchemy import desc
    result = await db.execute(
        select(InteractionLog)
        .where(InteractionLog.session_id == session_id)
        .order_by(desc(InteractionLog.timestamp))
        .limit(1)
    )
    interaction = result.scalar_one_or_none()
    if interaction:
        interaction.rating = max(1, min(5, rating))

    await audit_logger.log_event(
        db, AuditEventType.RATING_SUBMITTED,
        session_id=session_id, user_id=user_id,
        outcome=str(rating),
    )
    await db.commit()
