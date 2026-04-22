import enum
import uuid
from datetime import datetime

from sqlalchemy import String, Enum, ForeignKey, DateTime, Integer, Text, Boolean, Table, Column
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from pgvector.sqlalchemy import Vector

from app.config import settings
from app.database import Base


class ResourceType(str, enum.Enum):
    REPO = "repo"
    AWS_ACCOUNT = "aws_account"
    AZURE_RG = "azure_rg"
    DRIVE = "drive"
    DB = "db"
    VPN = "vpn"
    SOFTWARE = "software"
    OTHER = "other"


class ResourceStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    PUBLISHED = "published"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class ApprovalMode(str, enum.Enum):
    ANY_OWNER = "any_owner"
    ALL_OWNERS = "all_owners"


class ResourceRiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ResourceScope(str, enum.Enum):
    PERMANENT = "permanent"
    TEMPORARY = "temporary"
    EVENT_SCOPED = "event_scoped"


resource_owners_table = Table(
    "resource_owners",
    Base.metadata,
    Column("resource_id", UUID(as_uuid=True), ForeignKey("resource_approvers.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True),
)


class ResourceApprover(Base):
    __tablename__ = "resource_approvers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resource_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    resource_name: Mapped[str] = mapped_column(String(255), nullable=False)
    resource_type: Mapped[ResourceType] = mapped_column(Enum(ResourceType), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(settings.EMBEDDING_DIMENSION), nullable=True)

    approval_mode: Mapped[ApprovalMode] = mapped_column(Enum(ApprovalMode), default=ApprovalMode.ANY_OWNER)
    require_manager: Mapped[bool] = mapped_column(Boolean, default=False)
    require_ops_lead: Mapped[bool] = mapped_column(Boolean, default=False)
    risk_level: Mapped[ResourceRiskLevel] = mapped_column(Enum(ResourceRiskLevel), default=ResourceRiskLevel.MEDIUM)
    default_scope: Mapped[ResourceScope] = mapped_column(Enum(ResourceScope), default=ResourceScope.PERMANENT)
    default_duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)

    status: Mapped[ResourceStatus] = mapped_column(Enum(ResourceStatus), default=ResourceStatus.DRAFT, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewer_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    creator: Mapped["User"] = relationship("User", foreign_keys=[created_by], lazy="selectin")
    reviewer: Mapped["User | None"] = relationship("User", foreign_keys=[reviewed_by], lazy="selectin")
    owners: Mapped[list["User"]] = relationship("User", secondary=resource_owners_table, lazy="selectin")


class ApprovalRole(str, enum.Enum):
    OWNER = "owner"
    MANAGER = "manager"
    OPS_LEAD = "ops_lead"


class ApprovalDecision(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class AccessRequestApproval(Base):
    __tablename__ = "access_request_approvals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    access_request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("access_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    approver_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    approver_role: Mapped[ApprovalRole] = mapped_column(Enum(ApprovalRole), nullable=False)
    decision: Mapped[ApprovalDecision] = mapped_column(Enum(ApprovalDecision), default=ApprovalDecision.PENDING, index=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    approver: Mapped["User"] = relationship("User", foreign_keys=[approver_id])
