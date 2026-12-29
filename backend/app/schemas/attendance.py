"""Attendance tracking, analytics, and target management schemas."""

import datetime as dt
from enum import Enum
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator


class AttendanceStatus(str, Enum):
    PRESENT = "present"
    ABSENT = "absent"
    EXCUSED = "excused"
    LATE = "late"
    CANCELLED = "cancelled"


class SubjectStatus(str, Enum):
    SAFE = "safe"
    WARNING = "warning"
    CRITICAL = "critical"
    DETENTION_RISK = "detention_risk"


class SubjectCreate(BaseModel):
    """Request model for registering a subject / course."""

    name: str = Field(..., min_length=1, max_length=150, description="Subject name (e.g. Operating Systems)")
    code: str = Field(..., min_length=1, max_length=50, description="Subject code (e.g. CS301)")
    semester: int = Field(..., ge=1, le=12, description="Semester in which course is taken")
    department: str = Field(..., min_length=1, max_length=100, description="Department offering the subject")
    instructor: Optional[str] = Field(default=None, max_length=150, description="Instructor / Professor name")


class SubjectUpdate(BaseModel):
    """Request model for modifying subject details."""

    name: Optional[str] = Field(None, min_length=1, max_length=150)
    code: Optional[str] = Field(None, min_length=1, max_length=50)
    semester: Optional[int] = Field(None, ge=1, le=12)
    department: Optional[str] = Field(None, min_length=1, max_length=100)
    instructor: Optional[str] = Field(None, max_length=150)


class SubjectResponse(BaseModel):
    """Subject representation with aggregate attendance metrics."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str
    total_classes: int = Field(ge=0, default=0, description="Total classes held so far")
    attended: int = Field(ge=0, default=0, description="Classes attended by student")
    missed: int = Field(ge=0, default=0, description="Classes missed by student")
    percentage: float = Field(ge=0.0, le=100.0, default=0.0, description="Current attendance percentage")
    status: SubjectStatus | str = Field(default=SubjectStatus.SAFE, description="Attendance status classification")
    semester: Optional[int] = None
    department: Optional[str] = None
    instructor: Optional[str] = None


class AttendanceRecordCreate(BaseModel):
    """Log an attendance event for a single class session."""

    subject_id: UUID = Field(..., description="ID of the subject")
    date: dt.date = Field(..., description="Date of the class")
    status: AttendanceStatus | str = Field(..., description="Attendance status (present, absent, etc.)")
    remarks: Optional[str] = Field(default=None, max_length=255, description="Optional note or excuse details")


class AttendanceRecordBulkCreate(BaseModel):
    """Bulk log attendance records."""

    records: list[AttendanceRecordCreate] = Field(..., min_length=1, description="List of attendance records to add")


class AttendanceRecordResponse(BaseModel):
    """Response model for a logged attendance record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    subject_id: UUID
    date: dt.date
    status: AttendanceStatus | str
    remarks: Optional[str] = None
    created_at: Optional[dt.datetime] = None


class AttendanceSummaryResponse(BaseModel):
    """Detailed summary and predictive projections for a subject."""

    model_config = ConfigDict(from_attributes=True)

    subject: str = Field(..., description="Subject name or code")
    subject_id: Optional[UUID] = None
    total: int = Field(ge=0, description="Total classes conducted")
    attended: int = Field(ge=0, description="Total classes attended")
    missed: int = Field(ge=0, description="Total classes missed")
    percentage: float = Field(ge=0.0, le=100.0, description="Current attendance percentage")
    target: float = Field(ge=0.0, le=100.0, default=75.0, description="Target attendance percentage")
    classes_needed: int = Field(ge=0, default=0, description="Consecutive classes student must attend to reach target")
    classes_can_miss: int = Field(ge=0, default=0, description="Classes student can safely miss while staying above target")
    projected: Optional[float] = Field(default=None, ge=0.0, le=100.0, description="Projected end-of-term percentage")
    status: Optional[SubjectStatus | str] = None


class AttendanceAnalytics(BaseModel):
    """Overall attendance health metrics and risk warnings across all subjects."""

    overall_percentage: float = Field(ge=0.0, le=100.0, description="Aggregate attendance percentage across all subjects")
    subjects: list[AttendanceSummaryResponse] = Field(default_factory=list, description="Per-subject breakdowns")
    at_risk_subjects: list[str] = Field(default_factory=list, description="List of subjects below target or warning threshold")
    warnings: list[str] = Field(default_factory=list, description="Alert messages and recommendations")
    target_percentage: float = Field(default=75.0, ge=0.0, le=100.0, description="Student or college required target")


class AttendanceTargetUpdate(BaseModel):
    """Update user's personal attendance target and warning thresholds."""

    target_percentage: float = Field(default=75.0, ge=0.0, le=100.0, description="Minimum attendance threshold")
    warning_threshold: float = Field(default=80.0, ge=0.0, le=100.0, description="Buffer threshold triggering early warning alerts")

    @model_validator(mode="after")
    def validate_thresholds(self) -> "AttendanceTargetUpdate":
        if self.warning_threshold < self.target_percentage:
            raise ValueError("warning_threshold must be greater than or equal to target_percentage")
        return self
