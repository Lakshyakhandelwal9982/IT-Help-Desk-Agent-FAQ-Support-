"""
Tool execution engine.
Loads a published tool from the registry, checks eligibility,
calls the external API, logs result to audit trail.
"""
import uuid
from datetime import datetime

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.audit import AuditEventType
from app.models.tool import Tool, ToolStatus, AuthType, ApprovalLevel
from app.models.user import User, UserRole
from app.models.access_request import AccessRequest, AccessRequestStatus, AccessRiskLevel
from app.services import audit_logger


class EligibilityError(Exception):
    pass


class ApprovalRequiredError(Exception):
    def __init__(self, request_id: uuid.UUID):
        self.request_id = request_id
        super().__init__("Approval required before tool can execute.")


def _check_eligibility(tool: Tool, user: User) -> None:
    for rule in (tool.eligibility_rules or []):
        field = rule.get("field", "")
        operator = rule.get("operator", "is_not")
        value = rule.get("value", "")
        user_value = getattr(user, field.replace("user.", ""), None)
        if user_value is None:
            continue
        user_val_str = str(user_value.value if hasattr(user_value, "value") else user_value)
        if operator == "is" and user_val_str != value:
            raise EligibilityError(f"You are not eligible for this resource. Required: {field} = {value}.")
        if operator == "is_not" and user_val_str == value:
            raise EligibilityError(f"You are not eligible for this resource. Restriction: {field} cannot be {value}.")


def _risk_level_for_approval(level: ApprovalLevel) -> AccessRiskLevel:
    mapping = {
        ApprovalLevel.AUTO: AccessRiskLevel.LOW,
        ApprovalLevel.MANAGER: AccessRiskLevel.MEDIUM,
        ApprovalLevel.IT_OPS_LEAD: AccessRiskLevel.HIGH,
        ApprovalLevel.MANAGER_AND_LEAD: AccessRiskLevel.HIGH,
    }
    return mapping.get(level, AccessRiskLevel.MEDIUM)


async def execute_tool(
    tool_name: str,
    inputs: dict,
    user: User,
    db: AsyncSession,
    session_id: uuid.UUID | None = None,
) -> dict:
    if tool_name == "request_resource_access":
        from app.services.access_request_service import (
            request_access_to_resource, ResourceNotFoundError, AlreadyApprovedError,
        )
        query = inputs.get("resource") or inputs.get("query") or ""
        reason = inputs.get("reason") or "Access requested via chat"
        try:
            req = await request_access_to_resource(
                user=user, query_or_key=query, reason=reason,
                db=db, session_id=session_id,
            )
        except ResourceNotFoundError as e:
            return {"status": "not_found", "message": str(e)}
        except AlreadyApprovedError as e:
            return {"status": "duplicate", "message": f"You already have an open or approved request (id {e.request_id})."}
        return {
            "status": "submitted",
            "request_id": str(req.id),
            "resource": req.resource,
            "risk_level": req.risk_level.value,
            "message": f"Your access request for '{req.resource}' has been submitted. Approvers have been notified.",
        }

    result = await db.execute(
        select(Tool).where(Tool.name == tool_name, Tool.status == ToolStatus.PUBLISHED)
    )
    tool = result.scalar_one_or_none()
    if not tool:
        raise ValueError(f"Tool '{tool_name}' not found or not published.")

    _check_eligibility(tool, user)

    # Auto-approve level skips approval gate
    if tool.approval_required and tool.approval_level != ApprovalLevel.AUTO:
        # Check if an approved request already exists
        existing = await db.execute(
            select(AccessRequest).where(
                AccessRequest.user_id == user.id,
                AccessRequest.resource == tool_name,
                AccessRequest.status == AccessRequestStatus.APPROVED,
            )
        )
        approved = existing.scalar_one_or_none()
        if not approved:
            req = AccessRequest(
                user_id=user.id,
                resource=tool_name,
                reason=f"Tool execution request: {tool_name}",
                scope="permanent",
                risk_level=_risk_level_for_approval(tool.approval_level),
                tool_id=tool.id,
            )
            db.add(req)
            await db.flush()
            await audit_logger.log_event(
                db, AuditEventType.ACCESS_REQUESTED,
                user_id=user.id, session_id=session_id,
                detail=f"tool={tool_name}",
            )
            await db.commit()
            raise ApprovalRequiredError(req.id)

    headers = _build_auth_headers(tool)
    response_data = await _call_api(tool, inputs, headers)

    tool.call_count = (tool.call_count or 0) + 1
    if response_data.get("status_code", 200) >= 400:
        tool.failure_count = (tool.failure_count or 0) + 1

    await audit_logger.log_event(
        db, AuditEventType.TOOL_CALLED,
        user_id=user.id, session_id=session_id,
        outcome=f"{tool_name}:{response_data.get('status_code')}",
        detail=str(inputs)[:500],
    )
    await db.commit()
    return response_data


def _build_auth_headers(tool: Tool) -> dict:
    headers: dict = {}
    cfg = tool.auth_config or {}
    if tool.auth_type == AuthType.API_KEY:
        key = cfg.get("api_key", "")
        header = cfg.get("header_name", "X-API-Key")
        headers[header] = key
    elif tool.auth_type == AuthType.BEARER_TOKEN:
        headers["Authorization"] = f"Bearer {cfg.get('token', '')}"
    return headers


async def _call_api(tool: Tool, inputs: dict, headers: dict) -> dict:
    async with httpx.AsyncClient(timeout=30.0) as client:
        method = tool.http_method.upper()
        if method == "POST":
            r = await client.post(tool.endpoint, json=inputs, headers=headers)
        elif method == "GET":
            r = await client.get(tool.endpoint, params=inputs, headers=headers)
        elif method == "PUT":
            r = await client.put(tool.endpoint, json=inputs, headers=headers)
        elif method == "PATCH":
            r = await client.patch(tool.endpoint, json=inputs, headers=headers)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")
        try:
            data = r.json()
        except Exception:
            data = {"raw": r.text}
        return {"status_code": r.status_code, "data": data}
