"""Deadlines, tasks, reminders, and notification schemas."""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class SourceType(str, Enum):
    EMAIL = "email"
    MANUAL = "manual"
    SYLLABUS = "syllabus"
    CIRCULAR = "circular"
    FORM = "form"
    SYSTEM = "system"


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class TaskCategory(str, Enum):
    ASSIGNMENT = "assignment"
    EXAM = "exam"
    PROJECT = "project"
    FEE = "fee"
    APPLICATION = "application"
    EVENT = "event"
    PERSONAL = "personal"
    GENERAL = "general"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class NotificationType(str, Enum):
    DEADLINE = "deadline"
    ATTENDANCE = "attendance"
    UPDATE = "update"
    ACTION_REQUIRED = "action_required"
    SYSTEM = "system"
    REMINDER = "reminder"


# --- Deadlines ---
class DeadlineCreate(BaseModel):
    """Create a new academic or university deadline."""

    title: str = Field(..., min_length=1, max_length=200, description="Title of the deadline")
    description: Optional[str] = Field(default=None, description="Detailed description or requirements")
    deadline_date: datetime = Field(..., description="Due date and time (UTC)")
    source_type: SourceType | str = Field(default=SourceType.MANUAL, description="Where the deadline originated")
    priority: Priority | str = Field(default=Priority.MEDIUM, description="Priority level")
    category: TaskCategory | str = Field(default=TaskCategory.GENERAL, description="Category classification")
    subject_id: Optional[UUID] = Field(default=None, description="Associated subject ID if relevant")


class DeadlineResponse(BaseModel):
    """Response representation for a deadline."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: Optional[str] = None
    deadline_date: datetime
    source_type: SourceType | str
    priority: Priority | str
    category: TaskCategory | str
    is_completed: bool = False
    subject_id: Optional[UUID] = None
    created_at: Optional[datetime] = None


# --- Tasks ---
class TaskCreate(BaseModel):
    """Create a new action item or student task."""

    title: str = Field(..., min_length=1, max_length=200, description="Task title")
    description: Optional[str] = Field(default=None, description="Optional description")
    deadline_date: Optional[datetime] = Field(default=None, description="Optional due date")
    priority: Priority | str = Field(default=Priority.MEDIUM, description="Task priority")
    category: TaskCategory | str = Field(default=TaskCategory.GENERAL, description="Category")
    status: TaskStatus | str = Field(default=TaskStatus.PENDING, description="Initial status")
    deadline_id: Optional[UUID] = Field(default=None, description="Linked deadline ID if applicable")


class TaskUpdate(BaseModel):
    """Update task attributes."""

    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    deadline_date: Optional[datetime] = None
    priority: Optional[Priority | str] = None
    category: Optional[TaskCategory | str] = None
    status: Optional[TaskStatus | str] = None


class TaskResponse(BaseModel):
    """Response representation for a task."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: Optional[str] = None
    deadline_date: Optional[datetime] = None
    priority: Priority | str
    category: TaskCategory | str
    status: TaskStatus | str
    deadline_id: Optional[UUID] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# --- Reminders ---
class ReminderCreate(BaseModel):
    """Set a reminder for a task or deadline."""

    message: str = Field(..., min_length=1, max_length=255, description="Notification reminder message")
    remind_at: datetime = Field(..., description="When to dispatch the reminder")
    is_recurring: bool = Field(default=False, description="Whether this reminder repeats")
    recurrence_rule: Optional[str] = Field(default=None, description="Recurrence pattern (e.g. DAILY, WEEKLY)")
    task_id: Optional[UUID] = Field(default=None, description="Optional associated task ID")


class ReminderResponse(BaseModel):
    """Response representation for a reminder."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    message: str
    remind_at: datetime
    is_recurring: bool = False
    recurrence_rule: Optional[str] = None
    is_sent: bool = False
    task_id: Optional[UUID] = None
    created_at: Optional[datetime] = None


# --- Notifications ---
class NotificationResponse(BaseModel):
    """In-app or push notification response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str = Field(..., description="Notification title")
    message: str = Field(..., description="Notification body text")
    type: NotificationType | str = Field(..., description="Notification category")
    is_read: bool = Field(default=False, description="Read state")
    priority: Priority | str = Field(default=Priority.MEDIUM, description="Priority level")
    created_at: datetime
    action_url: Optional[str] = Field(default=None, description="Deep link or external URL for action")
