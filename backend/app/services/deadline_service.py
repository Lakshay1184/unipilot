"""Deadline tracking, NLP text extraction, deduplication, and status monitoring service.

Provides robust academic deadline management with date normalization across standard Indian
and international date formats, proximity-based priority classification, duplicate detection,
and strict rejection/flagging of ambiguous dates.
"""

from __future__ import annotations

import datetime as dt
import re
import uuid
from typing import Any, List, Optional, Tuple, Union

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

try:
    from backend.app.core.exceptions import NotFoundError, ValidationError
    from backend.app.models.task import (
        Deadline,
        DeadlineSourceType,
        DeadlineStatus,
        PriorityLevel,
    )
    from backend.app.schemas.task import (
        DeadlineCreate,
        Priority,
        SourceType,
        TaskCategory,
    )
except ImportError:
    from app.core.exceptions import NotFoundError, ValidationError
    from app.models.task import (
        Deadline,
        DeadlineSourceType,
        DeadlineStatus,
        PriorityLevel,
    )
    from app.schemas.task import (
        DeadlineCreate,
        Priority,
        SourceType,
        TaskCategory,
    )


class DeadlineService:
    """Service handling university deadlines, automatic text extraction, and reminders."""

    def __init__(self, db: Optional[AsyncSession] = None) -> None:
        self.db = db

    def _get_session(self, db: Optional[AsyncSession] = None) -> AsyncSession:
        session = db or self.db
        if session is None:
            raise ValueError("An active database session is required.")
        return session

    def _ensure_uuid(self, val: Union[str, uuid.UUID, None]) -> Optional[uuid.UUID]:
        if val is None:
            return None
        if isinstance(val, uuid.UUID):
            return val
        return uuid.UUID(str(val))

    @staticmethod
    def classify_priority(
        deadline_date: dt.datetime,
        reference_time: Optional[dt.datetime] = None,
    ) -> PriorityLevel:
        """Classify deadline priority according to time remaining until due date.

        - <= 24 hours: CRITICAL
        - <= 3 days (72 hours): HIGH
        - <= 7 days (168 hours): MEDIUM
        - > 7 days: LOW
        """
        now = reference_time or dt.datetime.now(dt.timezone.utc)
        if deadline_date.tzinfo is None:
            deadline_date = deadline_date.replace(tzinfo=dt.timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=dt.timezone.utc)

        time_delta = deadline_date - now
        hours_remaining = time_delta.total_seconds() / 3600.0

        if hours_remaining <= 24.0:
            return PriorityLevel.CRITICAL
        elif hours_remaining <= 72.0:
            return PriorityLevel.HIGH
        elif hours_remaining <= 168.0:
            return PriorityLevel.MEDIUM
        else:
            return PriorityLevel.LOW

    @staticmethod
    def normalize_date(
        raw_text: str,
        reference_year: Optional[int] = None,
    ) -> Tuple[Optional[dt.datetime], bool]:
        """Parse various date strings and detect ambiguity.

        Returns (parsed_datetime, is_ambiguous).

        Ambiguity conditions:
        - Missing explicit year.
        - Relative date terms ('tomorrow', 'next week', 'soon', 'TBD').
        - Ambiguous numeric day/month formats without clear delimiters.
        """
        text = raw_text.strip()
        ref_year = reference_year or dt.datetime.now().year

        # Check for explicitly ambiguous or vague terms
        vague_pattern = r"\b(soon|later|tbd|tentative|next week|next month|next monday|coming soon)\b"
        if re.search(vague_pattern, text, re.IGNORECASE):
            return None, True

        # Extract time component if present
        hour = 23
        minute = 59
        time_match = re.search(
            r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|AM|PM)?", text
        )

        time_str_match = re.search(
            r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm|AM|PM)?\b", text
        )
        if time_str_match:
            h = int(time_str_match.group(1))
            m = int(time_str_match.group(2))
            meridiem = time_str_match.group(4)
            if meridiem:
                if meridiem.lower() == "pm" and h < 12:
                    h += 12
                elif meridiem.lower() == "am" and h == 12:
                    h = 0
            if 0 <= h <= 23 and 0 <= m <= 59:
                hour = h
                minute = m

        # 1. ISO format: YYYY-MM-DD
        iso_match = re.search(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b", text)
        if iso_match:
            try:
                y = int(iso_match.group(1))
                m = int(iso_match.group(2))
                d = int(iso_match.group(3))
                return dt.datetime(y, m, d, hour, minute, tzinfo=dt.timezone.utc), False
            except ValueError:
                return None, True

        # 2. Written date: "25th November 2026", "25 Nov 2026", "November 25, 2026"
        month_names = {
            "jan": 1, "january": 1,
            "feb": 2, "february": 2,
            "mar": 3, "march": 3,
            "apr": 4, "april": 4,
            "may": 5,
            "jun": 6, "june": 6,
            "jul": 7, "july": 7,
            "aug": 8, "august": 8,
            "sep": 9, "september": 9,
            "oct": 10, "october": 10,
            "nov": 11, "november": 11,
            "dec": 12, "december": 12,
        }
        month_regex = "|".join(month_names.keys())

        # Pattern: 25th November 2026 or 25 Nov 2026
        written_match = re.search(
            rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({month_regex})\s+(\d{{4}})\b",
            text,
            re.IGNORECASE,
        )
        if written_match:
            try:
                d = int(written_match.group(1))
                m_str = written_match.group(2).lower()
                y = int(written_match.group(3))
                m = month_names[m_str]
                return dt.datetime(y, m, d, hour, minute, tzinfo=dt.timezone.utc), False
            except ValueError:
                return None, True

        # Pattern: November 25, 2026 or Nov 25 2026
        written_match2 = re.search(
            rf"\b({month_regex})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,)?\s+(\d{{4}})\b",
            text,
            re.IGNORECASE,
        )
        if written_match2:
            try:
                m_str = written_match2.group(1).lower()
                d = int(written_match2.group(2))
                y = int(written_match2.group(3))
                m = month_names[m_str]
                return dt.datetime(y, m, d, hour, minute, tzinfo=dt.timezone.utc), False
            except ValueError:
                return None, True

        # 3. Indian / British date with full 4-digit year: DD/MM/YYYY or DD-MM-YYYY
        dmy_match = re.search(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\b", text)
        if dmy_match:
            try:
                d = int(dmy_match.group(1))
                m = int(dmy_match.group(2))
                y = int(dmy_match.group(3))
                # Validate month and day
                if 1 <= m <= 12 and 1 <= d <= 31:
                    return dt.datetime(y, m, d, hour, minute, tzinfo=dt.timezone.utc), False
            except ValueError:
                return None, True

        # 4. Check for written date WITHOUT year (e.g. "25th Nov", "November 25")
        written_no_year = re.search(
            rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({month_regex})\b",
            text,
            re.IGNORECASE,
        )
        if written_no_year:
            # Missing year implies ambiguity
            return None, True

        written_no_year2 = re.search(
            rf"\b({month_regex})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b",
            text,
            re.IGNORECASE,
        )
        if written_no_year2:
            return None, True

        # 5. Check for 2-digit year format (e.g. 25/11/26) - ambiguous
        short_year = re.search(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2})\b", text)
        if short_year:
            return None, True

        return None, True

    async def extract_deadlines_from_text(
        self,
        text: str,
        source_type: str = "notice",
        allow_ambiguous: bool = False,
    ) -> list[DeadlineCreate]:
        """Extract deadline items from university announcements, emails, or syllabus text.

        Enforces: Never schedule from ambiguous dates without clarification flag.
        """
        extracted: list[DeadlineCreate] = []
        lines = [line.strip() for line in text.splitlines() if line.strip()]

        # Common trigger keywords for deadlines
        keyword_patterns = [
            r"(?:due\s*(?:date|on|by|before)?|deadline(?:\s*is)?|submit(?:\s*by|\s*before|\s*on)?|last\s*date(?:\s*for)?)\s*[:\-]?\s*(.+)",
            r"(.+?)\s*(?:due|deadline|submission)\s*(?:is|on|by)?\s*[:\-]?\s*(.+)",
        ]

        for line in lines:
            parsed_date: Optional[dt.datetime] = None
            is_ambiguous = True

            # Attempt normalization on full line or candidate segments
            parsed_date, is_ambiguous = self.normalize_date(line)

            # If not found directly, scan with keyword extraction
            if parsed_date is None:
                for pattern in keyword_patterns:
                    match = re.search(pattern, line, re.IGNORECASE)
                    if match:
                        candidate_segment = match.group(1) if match.lastindex == 1 else match.group(2)
                        parsed_date, is_ambiguous = self.normalize_date(candidate_segment)
                        if parsed_date is not None or is_ambiguous:
                            break

            # Strictly follow rule: Never schedule from ambiguous dates without clarification flag
            if is_ambiguous and not allow_ambiguous:
                continue

            if parsed_date is None:
                continue

            # Classify category based on text semantics
            line_lower = line.lower()
            if any(w in line_lower for w in ("assignment", "homework", "hw")):
                category = TaskCategory.ASSIGNMENT
            elif any(w in line_lower for w in ("exam", "midterm", "endsem", "quiz", "test")):
                category = TaskCategory.EXAM
            elif any(w in line_lower for w in ("project", "presentation", "report", "synopsis", "thesis")):
                category = TaskCategory.PROJECT
            elif any(w in line_lower for w in ("fee", "tuition", "fine", "dues", "payment")):
                category = TaskCategory.FEE
            elif any(w in line_lower for w in ("form", "application", "register", "scholarship")):
                category = TaskCategory.APPLICATION
            elif any(w in line_lower for w in ("event", "workshop", "webinar", "hackathon")):
                category = TaskCategory.EVENT
            else:
                category = TaskCategory.GENERAL

            # Clean and formulate title
            title = line[:180].strip()
            priority_enum = self.classify_priority(parsed_date)

            source_enum = SourceType.MANUAL
            if source_type.lower() in ("email", "gmail"):
                source_enum = SourceType.EMAIL
            elif source_type.lower() in ("notice", "circular"):
                source_enum = SourceType.CIRCULAR
            elif source_type.lower() in ("syllabus", "course"):
                source_enum = SourceType.SYLLABUS
            elif source_type.lower() in ("form", "application"):
                source_enum = SourceType.FORM

            extracted.append(
                DeadlineCreate(
                    title=title,
                    description=f"Auto-extracted from {source_type}: {line}",
                    deadline_date=parsed_date,
                    source_type=source_enum,
                    priority=priority_enum.value,
                    category=category,
                )
            )

        return extracted

    async def detect_duplicate(
        self,
        user_id: Union[str, uuid.UUID],
        title: str,
        date: Union[dt.datetime, dt.date, str],
        db: Optional[AsyncSession] = None,
    ) -> bool:
        """Check if an equivalent deadline already exists for the user.

        Compares title similarity and verifies if the deadline falls on the same calendar day.
        """
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        if not uid:
            return False

        # Parse target date
        target_dt: dt.datetime
        if isinstance(date, dt.datetime):
            target_dt = date
        elif isinstance(date, dt.date):
            target_dt = dt.datetime.combine(date, dt.time(23, 59), tzinfo=dt.timezone.utc)
        else:
            normalized, _ = self.normalize_date(str(date))
            target_dt = normalized or dt.datetime.now(dt.timezone.utc)

        if target_dt.tzinfo is None:
            target_dt = target_dt.replace(tzinfo=dt.timezone.utc)

        stmt = select(Deadline).where(Deadline.user_id == uid)
        res = await session.execute(stmt)
        existing = res.scalars().all()

        clean_new_title = re.sub(r"[^\w\s]", "", title.lower()).strip()
        new_words = set(clean_new_title.split())

        for item in existing:
            clean_item_title = re.sub(r"[^\w\s]", "", item.title.lower()).strip()
            item_words = set(clean_item_title.split())

            # Title similarity via Jaccard index or exact substring
            is_title_match = False
            if clean_new_title == clean_item_title:
                is_title_match = True
            elif clean_new_title in clean_item_title or clean_item_title in clean_new_title:
                is_title_match = True
            elif new_words and item_words:
                overlap = len(new_words.intersection(item_words)) / float(len(new_words.union(item_words)))
                if overlap >= 0.6:
                    is_title_match = True

            if not is_title_match:
                continue

            # Compare deadline dates within 24 hours
            item_date = item.deadline_date
            if item_date.tzinfo is None:
                item_date = item_date.replace(tzinfo=dt.timezone.utc)

            time_diff = abs((item_date - target_dt).total_seconds())
            if time_diff <= 86400.0:
                return True

        return False

    async def create_deadline(
        self,
        user_id: Union[str, uuid.UUID],
        data: DeadlineCreate,
        db: Optional[AsyncSession] = None,
    ) -> Deadline:
        """Create a new deadline with automatic priority classification and deduplication."""
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        if not uid:
            raise ValidationError("Valid user_id is required.")

        # Duplicate check
        is_dup = await self.detect_duplicate(uid, data.title, data.deadline_date, db=session)
        if is_dup:
            raise ValidationError(
                f"Duplicate deadline detected: A deadline with title '{data.title}' on this date already exists."
            )

        # Priority resolution
        computed_priority = self.classify_priority(data.deadline_date)

        # Source type mapping to DB enum
        source_str = (
            data.source_type.value
            if hasattr(data.source_type, "value")
            else str(data.source_type).lower()
        )
        if source_str in ("email", "gmail"):
            model_source = DeadlineSourceType.EMAIL
        elif source_str in ("notice", "circular", "syllabus"):
            model_source = DeadlineSourceType.NOTICE
        elif source_str in ("calendar", "gcal"):
            model_source = DeadlineSourceType.CALENDAR
        else:
            model_source = DeadlineSourceType.MANUAL

        category_str = (
            data.category.value
            if hasattr(data.category, "value")
            else str(data.category)
        )

        deadline = Deadline(
            user_id=uid,
            title=data.title.strip(),
            description=data.description,
            deadline_date=data.deadline_date,
            source_type=model_source,
            priority=computed_priority,
            status=DeadlineStatus.UPCOMING,
            category=category_str,
            is_auto_extracted=False,
        )
        session.add(deadline)
        await session.commit()
        await session.refresh(deadline)
        return deadline

    async def get_deadlines(
        self,
        user_id: Union[str, uuid.UUID],
        status: Optional[Union[DeadlineStatus, str]] = None,
        upcoming_days: Optional[int] = None,
        db: Optional[AsyncSession] = None,
    ) -> list[Deadline]:
        """Retrieve deadlines for user with optional status and horizon filters."""
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)

        stmt = select(Deadline).where(Deadline.user_id == uid)

        if status is not None:
            status_val = status.value if hasattr(status, "value") else str(status).lower()
            stmt = stmt.where(Deadline.status == status_val)

        now = dt.datetime.now(dt.timezone.utc)
        if upcoming_days is not None and upcoming_days > 0:
            horizon = now + dt.timedelta(days=upcoming_days)
            stmt = stmt.where(Deadline.deadline_date >= now, Deadline.deadline_date <= horizon)

        stmt = stmt.order_by(Deadline.deadline_date.asc())
        res = await session.execute(stmt)
        return list(res.scalars().all())

    async def update_status(
        self,
        deadline_id: Union[str, uuid.UUID],
        user_id: Union[str, uuid.UUID],
        status: Union[DeadlineStatus, str],
        db: Optional[AsyncSession] = None,
    ) -> Deadline:
        """Update deadline completion status."""
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        did = self._ensure_uuid(deadline_id)

        stmt = select(Deadline).where(Deadline.id == did, Deadline.user_id == uid)
        res = await session.execute(stmt)
        deadline = res.scalar_one_or_none()
        if not deadline:
            raise NotFoundError("Deadline not found.")

        status_str = status.value if hasattr(status, "value") else str(status).lower()
        if status_str in ("completed", "done"):
            deadline.status = DeadlineStatus.COMPLETED
        elif status_str in ("overdue", "missed"):
            deadline.status = DeadlineStatus.OVERDUE
        elif status_str in ("due", "pending"):
            deadline.status = DeadlineStatus.DUE
        else:
            deadline.status = DeadlineStatus.UPCOMING

        deadline.updated_at = dt.datetime.now(dt.timezone.utc)
        await session.commit()
        await session.refresh(deadline)
        return deadline

    async def check_overdue(
        self,
        user_id: Union[str, uuid.UUID],
        db: Optional[AsyncSession] = None,
    ) -> list[Deadline]:
        """Scan deadlines for the user and mark past-due deadlines as overdue."""
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        now = dt.datetime.now(dt.timezone.utc)

        stmt = select(Deadline).where(
            Deadline.user_id == uid,
            Deadline.deadline_date < now,
            Deadline.status != DeadlineStatus.COMPLETED,
        )
        res = await session.execute(stmt)
        overdue_deadlines = list(res.scalars().all())

        for dl in overdue_deadlines:
            if dl.status != DeadlineStatus.OVERDUE:
                dl.status = DeadlineStatus.OVERDUE
                dl.updated_at = now

        await session.commit()
        return overdue_deadlines
