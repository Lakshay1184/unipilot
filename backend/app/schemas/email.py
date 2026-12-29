"""Email integration, action extraction, and approval schemas."""

from datetime import datetime
from enum import Enum
from typing import Optional, Union
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class EmailClassification(str, Enum):
    ACADEMIC = "academic"
    ADMINISTRATIVE = "administrative"
    URGENT = "urgent"
    EVENT = "event"
    FEE = "fee"
    PLACEMENT = "placement"
    SPAM = "spam"
    OTHER = "other"


class ActionType(str, Enum):
    FORM_FILL = "form_fill"
    FEE_PAYMENT = "fee_payment"
    SURVEY = "survey"
    ATTENDANCE_CONFIRMATION = "attendance_confirmation"
    COURSE_REGISTRATION = "course_registration"
    EVENT_RSVP = "event_rsvp"
    DOCUMENT_SUBMISSION = "document_submission"
    OTHER = "other"


class ActionStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    EXPIRED = "expired"


class GmailConnectRequest(BaseModel):
    """OAuth2 authorization request to connect Gmail."""

    authorization_code: str = Field(..., min_length=1, description="Google OAuth authorization code")
    redirect_uri: Optional[str] = Field(default=None, description="Redirect URI used in OAuth exchange")


class GmailConnectResponse(BaseModel):
    """Status response after connecting a Gmail account."""

    email_address: str = Field(..., description="Connected Gmail address")
    is_connected: bool = Field(..., description="Whether the connection is currently active")
    connected_at: Optional[datetime] = Field(default=None, description="Timestamp of connection")
    scopes: Optional[list[str]] = Field(default=None, description="Authorized OAuth scopes")


class EmailMessageResponse(BaseModel):
    """Processed email message details and classification."""

    model_config = ConfigDict(from_attributes=True)

    id: Union[str, UUID] = Field(..., description="Unique email identifier (Gmail ID or system UUID)")
    subject: str = Field(..., description="Subject line of the email")
    sender: str = Field(..., description="Sender email address or name")
    received_at: datetime = Field(..., description="Timestamp when the email was received")
    summary: Optional[str] = Field(default=None, description="AI-generated summary of the email")
    is_actionable: bool = Field(default=False, description="Whether this email requires student action")
    classification: EmailClassification | str = Field(..., description="Category of the email")
    snippet: Optional[str] = Field(default=None, description="Short body snippet")


class EmailActionResponse(BaseModel):
    """Action item extracted from an email requiring attention."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Action item unique ID")
    action_type: ActionType | str = Field(..., description="Type of required action")
    description: str = Field(..., description="Human-readable description of what to do")
    deadline: Optional[datetime] = Field(default=None, description="Extracted deadline if mentioned")
    status: ActionStatus | str = Field(default=ActionStatus.PENDING, description="Current approval or execution status")
    form_url: Optional[str] = Field(default=None, description="Extracted form or portal URL if applicable")
    email_id: Optional[Union[str, UUID]] = Field(default=None, description="Associated email identifier")
    created_at: Optional[datetime] = None


class ActionApproval(BaseModel):
    """Approval or rejection decision for an extracted email action."""

    action_id: UUID = Field(..., description="ID of the action being approved or rejected")
    approved: bool = Field(..., description="True if student approves the automated action, False if rejected")
    notes: Optional[str] = Field(default=None, description="Optional student feedback or notes")
