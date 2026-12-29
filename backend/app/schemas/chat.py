"""Conversational AI, multi-agent orchestrator, and session schemas."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class AgentStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    RUNNING = "running"
    RETRY = "retry"


class ChatRequest(BaseModel):
    """Request payload for student chat query."""

    message: str = Field(..., min_length=1, description="Student's prompt or question")
    session_id: Optional[UUID] = Field(default=None, description="Chat session ID (new session created if omitted)")
    filters: Optional[dict[str, Any]] = Field(default=None, description="Optional context filters or agent hints")


class ChatResponse(BaseModel):
    """Agent response to a student question."""

    message: str = Field(..., description="Assistant answer content")
    sources: list[Any] = Field(default_factory=list, description="Referenced knowledge sources, circulars, or links")
    agent_used: Optional[str] = Field(default=None, description="Name of the specialized subagent that fulfilled the prompt")
    session_id: UUID = Field(..., description="Active session ID")
    created_at: Optional[datetime] = None


class ChatSessionResponse(BaseModel):
    """Metadata response for a chat conversation session."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: Optional[str] = Field(default=None, description="Auto-generated or user-assigned session title")
    messages_count: int = Field(ge=0, default=0, description="Total messages exchanged in this session")
    created_at: datetime
    updated_at: Optional[datetime] = None


class ChatMessageResponse(BaseModel):
    """Individual message item within a chat session history."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: MessageRole | str = Field(..., description="Speaker role: user, assistant, system")
    content: str = Field(..., description="Body of the message")
    sources: list[Any] = Field(default_factory=list, description="Citations and evidence for the answer")
    created_at: datetime


class AgentLogResponse(BaseModel):
    """Telemetry log for agent reasoning step or tool execution."""

    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None
    agent_name: str = Field(..., description="Name of the agent (e.g. AttendanceAgent, RAGAgent)")
    action: str = Field(..., description="Action or tool called by the agent")
    status: AgentStatus | str = Field(..., description="Status of the agent execution")
    duration_ms: float = Field(ge=0.0, description="Execution duration in milliseconds")
    created_at: datetime
    error_message: Optional[str] = Field(default=None, description="Error details if status is failed")
    metadata: Optional[dict[str, Any]] = Field(default=None, description="Additional context or tool inputs/outputs")
