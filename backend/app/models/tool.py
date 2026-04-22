import enum
import uuid
from datetime import datetime

from sqlalchemy import String, Enum, ForeignKey, DateTime, Text, JSON, Boolean, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class ToolStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    PUBLISHED = "published"
    REJECTED = "rejected"
    DEPRECATED = "deprecated"


class ApprovalLevel(str, enum.Enum):
    AUTO = "auto"
    MANAGER = "manager"
    IT_OPS_LEAD = "it_ops_lead"
    MANAGER_AND_LEAD = "manager_and_lead"


class AuthType(str, enum.Enum):
    API_KEY = "api_key"
    BEARER_TOKEN = "bearer_token"
    OAUTH2 = "oauth2"
    NONE = "none"


class Tool(Base):
    __tablename__ = "tools"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(500), nullable=False)
    http_method: Mapped[str] = mapped_column(String(10), default="POST")
    auth_type: Mapped[AuthType] = mapped_column(Enum(AuthType), default=AuthType.API_KEY)
    auth_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    params: Mapped[list | None] = mapped_column(JSON, nullable=True)
    eligibility_rules: Mapped[list | None] = mapped_column(JSON, nullable=True)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=True)
    approval_level: Mapped[ApprovalLevel] = mapped_column(Enum(ApprovalLevel), default=ApprovalLevel.MANAGER)
    sla_hours: Mapped[int] = mapped_column(Integer, default=4)
    success_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    fallback_action: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[ToolStatus] = mapped_column(Enum(ToolStatus), default=ToolStatus.DRAFT, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    call_count: Mapped[int] = mapped_column(Integer, default=0)
    failure_count: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    creator: Mapped["User"] = relationship("User", foreign_keys=[created_by])
    reviewer: Mapped["User | None"] = relationship("User", foreign_keys=[reviewed_by])
