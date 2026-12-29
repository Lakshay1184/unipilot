"""Knowledge base, semantic search, and university regulation update schemas."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional, Union
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class DocumentCategory(str, Enum):
    ACADEMIC_REGULATION = "academic_regulation"
    EXAM_CIRCULAR = "exam_circular"
    ADMISSION_POLICY = "admission_policy"
    FEE_STRUCTURE = "fee_structure"
    SYLLABUS = "syllabus"
    HOSTEL_GUIDELINE = "hostel_guideline"
    SCHOLARSHIP = "scholarship"
    CALENDAR = "calendar"
    GENERAL = "general"


class ChangeType(str, Enum):
    NEW_POLICY = "new_policy"
    DEADLINE_CHANGE = "deadline_change"
    CURRICULUM_UPDATE = "curriculum_update"
    EXAM_SCHEDULE = "exam_schedule"
    FEE_UPDATE = "fee_update"
    GENERAL_NOTICE = "general_notice"


class SearchQuery(BaseModel):
    """Query model for vector / hybrid knowledge search."""

    query: str = Field(..., min_length=1, description="Natural language search text or question")
    filters: Optional[dict[str, Any]] = Field(default=None, description="Metadata filters (category, dates, department)")
    limit: int = Field(default=10, ge=1, le=100, description="Maximum number of results to return")
    offset: int = Field(default=0, ge=0, description="Offset for pagination")


class SearchResult(BaseModel):
    """Individual retrieved document or chunk result."""

    content: str = Field(..., description="Chunk content or excerpt matching the search query")
    source_url: Optional[str] = Field(default=None, description="URL of the source document or portal notice")
    source_title: str = Field(..., description="Title of the source document or circular")
    relevance_score: float = Field(ge=0.0, le=1.0, description="Cosine similarity or rerank score")
    publication_date: Optional[datetime] = Field(default=None, description="Original publication or effective date")
    document_category: Optional[str] = Field(default=None, description="Category of the document")
    chunk_id: Optional[str] = Field(default=None, description="Identifier of the specific chunk")
    metadata: Optional[dict[str, Any]] = Field(default=None, description="Additional metadata key-value pairs")


class SearchResponse(BaseModel):
    """Composite response envelope for semantic search results."""

    results: list[SearchResult] = Field(default_factory=list, description="Ranked list of search results")
    total: int = Field(ge=0, description="Total matching documents count")
    query: str = Field(..., description="Original search query")
    execution_time_ms: Optional[float] = Field(default=None, description="Execution time in milliseconds")


class DocumentResponse(BaseModel):
    """Metadata response for an ingested knowledge base document."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str = Field(..., description="Document title")
    category: str = Field(..., description="Document category")
    summary: Optional[str] = Field(default=None, description="Auto-generated or official summary")
    publication_date: Optional[datetime] = Field(default=None, description="Date of notice or policy publication")
    version: Optional[str] = Field(default="1.0", description="Document version string")
    source_url: Optional[str] = Field(default=None, description="Origin URL of document")
    file_type: Optional[str] = Field(default=None, description="File type (pdf, docx, html)")
    created_at: Optional[datetime] = None


class UniversityUpdate(BaseModel):
    """Schema for detected updates or changes in university policies and notices."""

    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None
    title: str = Field(..., description="Title of the circular or regulation update")
    summary: str = Field(..., description="Key summary of what changed")
    change_type: ChangeType | str = Field(..., description="Classification of change")
    source_url: Optional[str] = Field(default=None, description="Link to source circular or announcement")
    detected_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when change was detected by crawler",
    )
    affected_students: Optional[Union[str, list[str]]] = Field(
        default=None,
        description="Target student groups affected (e.g. ['Semester 6', 'CSE'])",
    )
    severity: Optional[str] = Field(default="normal", description="Impact severity: low, normal, high, critical")
