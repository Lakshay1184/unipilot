"""Automated form detection, field mapping, and autofill schemas."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional, Union
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator


class FieldType(str, Enum):
    TEXT = "text"
    EMAIL = "email"
    PHONE = "phone"
    DATE = "date"
    NUMBER = "number"
    SELECT = "select"
    RADIO = "radio"
    CHECKBOX = "checkbox"
    TEXTAREA = "textarea"
    FILE = "file"
    OTHER = "other"


class AutofillStatus(str, Enum):
    DETECTED = "detected"
    MAPPED = "mapped"
    IN_PROGRESS = "in_progress"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"


class MappingAction(str, Enum):
    AUTO_FILL = "auto_fill"
    MANUAL_INPUT = "manual_input"
    SKIP = "skip"
    DERIVED = "derived"
    ASK_USER = "ask_user"


class FormDetectionRequest(BaseModel):
    """Request to inspect and parse a web or document form."""

    url: str = Field(..., min_length=1, description="URL of the form (e.g. Google Form or university portal)")
    html_content: Optional[str] = Field(default=None, description="Optional raw HTML content if already retrieved")


class FormFieldSchema(BaseModel):
    """Detected single input field within a form."""

    model_config = ConfigDict(from_attributes=True)

    field_index: int = Field(ge=0, description="Zero-based index of the field in the form layout")
    field_type: FieldType | str = Field(..., description="HTML or logical input type")
    field_name: str = Field(..., description="Form input name attribute or identifier")
    field_label: Optional[str] = Field(default=None, description="Visible human-readable question or label")
    is_required: bool = Field(default=False, description="Whether the field is required for submission")
    options: Optional[list[str]] = Field(default=None, description="Selectable options for select/radio/checkbox")
    placeholder: Optional[str] = Field(default=None, description="Placeholder text")


class DetectedFormResponse(BaseModel):
    """Response returned after parsing form fields."""

    model_config = ConfigDict(from_attributes=True)

    form_title: Optional[str] = Field(default=None, description="Extracted title of the form")
    fields: list[FormFieldSchema] = Field(default_factory=list, description="Parsed fields from the form")
    field_count: int = Field(default=0, ge=0, description="Total number of detected fields")

    @model_validator(mode="before")
    @classmethod
    def set_field_count(cls, data: Any) -> Any:
        if isinstance(data, dict):
            fields = data.get("fields", [])
            if "field_count" not in data or data["field_count"] == 0:
                data["field_count"] = len(fields)
        return data


class FieldMappingResponse(BaseModel):
    """Mapping between a form field and a student profile attribute."""

    model_config = ConfigDict(from_attributes=True)

    form_field: Union[FormFieldSchema, str] = Field(..., description="Target form field schema or field name")
    profile_field: Optional[str] = Field(default=None, description="Source profile attribute path (e.g. personal_info.first_name)")
    mapped_value_preview: Optional[str] = Field(default=None, description="Value preview to be filled")
    confidence: float = Field(ge=0.0, le=1.0, description="Match confidence score between 0.0 and 1.0")
    action: MappingAction | str = Field(default=MappingAction.AUTO_FILL, description="Action to take for this field")
    reason: Optional[str] = Field(default=None, description="Explanation or reasoning for this mapping")


class AutofillSessionResponse(BaseModel):
    """State of an automated form-filling session."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Autofill session ID")
    url: str = Field(..., description="Form URL")
    status: AutofillStatus | str = Field(..., description="Current session lifecycle status")
    mappings: list[FieldMappingResponse] = Field(default_factory=list, description="Resolved field mappings")
    unmapped_fields: list[Union[FormFieldSchema, str]] = Field(default_factory=list, description="Fields that could not be mapped")
    requires_approval: bool = Field(default=True, description="Whether human review is required before submission")
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class AutofillApproval(BaseModel):
    """Student approval request to proceed with autofill submission."""

    session_id: UUID = Field(..., description="ID of the autofill session")
    approved_fields: list[str] = Field(default_factory=list, description="List of approved field names or keys")
    manual_values: dict[str, Any] = Field(default_factory=dict, description="Values manually supplied for unmapped/adjusted fields")


class GeneratedAnswer(BaseModel):
    """AI-synthesized long-form answer for essay / open questions."""

    question: str = Field(..., description="The original question or prompt")
    answer: str = Field(..., description="Synthesized answer text")
    based_on: list[str] = Field(default_factory=list, description="Sources or student profile data points used")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score")
    explanation: Optional[str] = Field(default=None, description="Reasoning or citations supporting the answer")
