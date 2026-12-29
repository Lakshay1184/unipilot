import enum
import uuid
from datetime import datetime
from typing import Any, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.session import Base


class AutofillSessionStatus(str, enum.Enum):
    DETECTING = "detecting"
    MAPPING = "mapping"
    READY = "ready"
    FILLING = "filling"
    REVIEW = "review"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SessionInitiatedBy(str, enum.Enum):
    EMAIL = "email"
    MANUAL = "manual"
    AGENT = "agent"


class FieldMappingAction(str, enum.Enum):
    FILL = "fill"
    SKIP = "skip"
    MANUAL = "manual"
    UNKNOWN = "unknown"


class AutomationStepStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ApprovalRequestStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    EXPIRED = "expired"


class AutofillSession(Base):
    __tablename__ = "autofill_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    form_title: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[AutofillSessionStatus] = mapped_column(
        SAEnum(AutofillSessionStatus, name="autofill_session_status_enum"),
        default=AutofillSessionStatus.DETECTING,
        nullable=False,
    )
    initiated_by: Mapped[SessionInitiatedBy] = mapped_column(
        SAEnum(SessionInitiatedBy, name="session_initiated_by_enum"),
        default=SessionInitiatedBy.MANUAL,
        nullable=False,
    )
    source_action_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("extracted_actions.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    detected_forms: Mapped[List["DetectedForm"]] = relationship(
        "DetectedForm", back_populates="session", cascade="all, delete-orphan"
    )
    field_mappings: Mapped[List["FieldMapping"]] = relationship(
        "FieldMapping", back_populates="session", cascade="all, delete-orphan"
    )
    steps: Mapped[List["AutomationStep"]] = relationship(
        "AutomationStep", back_populates="session", cascade="all, delete-orphan"
    )
    approval_requests: Mapped[List["ApprovalRequest"]] = relationship(
        "ApprovalRequest", back_populates="session", cascade="all, delete-orphan"
    )


class DetectedForm(Base):
    __tablename__ = "detected_forms"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("autofill_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    page_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    page_title: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    form_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    form_action: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    form_method: Mapped[Optional[str]] = mapped_column(
        String(10), default="POST", nullable=True
    )
    field_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped["AutofillSession"] = relationship(
        "AutofillSession", back_populates="detected_forms"
    )
    fields: Mapped[List["FormField"]] = relationship(
        "FormField", back_populates="form", cascade="all, delete-orphan"
    )


class FormField(Base):
    __tablename__ = "form_fields"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    form_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("detected_forms.id", ondelete="CASCADE"),
        nullable=False,
    )
    field_index: Mapped[int] = mapped_column(Integer, nullable=False)
    field_type: Mapped[str] = mapped_column(String(50), nullable=False)
    field_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    field_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    field_label: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    placeholder: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    options_json: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)
    accessible_name: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    form: Mapped["DetectedForm"] = relationship(
        "DetectedForm", back_populates="fields"
    )
    mappings: Mapped[List["FieldMapping"]] = relationship(
        "FieldMapping", back_populates="field", cascade="all, delete-orphan"
    )


class FieldMapping(Base):
    __tablename__ = "field_mappings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("form_fields.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("autofill_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    profile_field_path: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True
    )
    mapped_value_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    action: Mapped[FieldMappingAction] = mapped_column(
        SAEnum(FieldMappingAction, name="field_mapping_action_enum"),
        default=FieldMappingAction.FILL,
        nullable=False,
    )
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    field: Mapped["FormField"] = relationship(
        "FormField", back_populates="mappings"
    )
    session: Mapped["AutofillSession"] = relationship(
        "AutofillSession", back_populates="field_mappings"
    )


class AutomationStep(Base):
    __tablename__ = "automation_steps"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("autofill_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    step_number: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    target_field: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    value_preview: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[AutomationStepStatus] = mapped_column(
        SAEnum(AutomationStepStatus, name="automation_step_status_enum"),
        default=AutomationStepStatus.PENDING,
        nullable=False,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    screenshot_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped["AutofillSession"] = relationship(
        "AutofillSession", back_populates="steps"
    )


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("autofill_sessions.id", ondelete="CASCADE"),
        nullable=True,
    )
    action_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("extracted_actions.id", ondelete="SET NULL"),
        nullable=True,
    )
    request_type: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ApprovalRequestStatus] = mapped_column(
        SAEnum(ApprovalRequestStatus, name="approval_request_status_enum"),
        default=ApprovalRequestStatus.PENDING,
        nullable=False,
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    responded_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    action_data: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)
    reminder_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    decision_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[Optional["AutofillSession"]] = relationship(
        "AutofillSession", back_populates="approval_requests"
    )
    audit_logs: Mapped[List["ApprovalAuditLog"]] = relationship(
        "ApprovalAuditLog", back_populates="request", cascade="all, delete-orphan"
    )


class ApprovalAuditLog(Base):
    __tablename__ = "approval_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("approval_requests.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    previous_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    new_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    details: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    request: Mapped["ApprovalRequest"] = relationship(
        "ApprovalRequest", back_populates="audit_logs"
    )
