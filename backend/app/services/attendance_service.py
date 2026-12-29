"""Attendance management, analytics, projection, and warning service.

Allows university students to manually track and manage attendance records, calculate
minimum attendance compliance, project future attendance, and receive early warnings
without requiring direct or automated access to external university portals (e.g. MMDU).
"""

from __future__ import annotations

import datetime as dt
import math
import uuid
from dataclasses import dataclass
from typing import Any, List, Optional, Union

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

try:
    from backend.app.core.exceptions import NotFoundError, ValidationError
    from backend.app.models.attendance import (
        AttendanceRecord,
        AttendanceStatus as ModelAttendanceStatus,
        AttendanceSummary,
        AttendanceTarget,
        Subject,
    )
    from backend.app.schemas.attendance import (
        AttendanceAnalytics,
        AttendanceRecordCreate,
        AttendanceSummaryResponse,
        SubjectCreate,
        SubjectStatus,
    )
except ImportError:
    from app.core.exceptions import NotFoundError, ValidationError
    from app.models.attendance import (
        AttendanceRecord,
        AttendanceStatus as ModelAttendanceStatus,
        AttendanceSummary,
        AttendanceTarget,
        Subject,
    )
    from app.schemas.attendance import (
        AttendanceAnalytics,
        AttendanceRecordCreate,
        AttendanceSummaryResponse,
        SubjectCreate,
        SubjectStatus,
    )


@dataclass
class AttendanceCalculation:
    """Attendance statistics and compliance calculation result."""

    total: int
    attended: int
    missed: int
    percentage: float
    target: float
    classes_needed_for_target: int
    classes_can_miss: int


@dataclass
class AttendanceWarning:
    """Warning or alert regarding student attendance compliance."""

    subject: str
    current_pct: float
    target_pct: float
    warning_message: str
    severity: str  # "info", "warning", or "critical"


@dataclass
class ProjectedAttendance:
    """Projected attendance estimation given upcoming and planned absences."""

    subject_id: uuid.UUID
    subject_name: str
    current_percentage: float
    projected_percentage: float
    upcoming_classes: int
    planned_absent: int
    target_percentage: float
    meets_target: bool


class AttendanceService:
    """Service handling subject registration, attendance logging, and analytics.

    Users manually enter and record class attendance. Live scraping or automated
    MMDU portal login is not required nor claimed.
    """

    def __init__(self, db: Optional[AsyncSession] = None) -> None:
        self.db = db

    def _get_session(self, db: Optional[AsyncSession] = None) -> AsyncSession:
        session = db or self.db
        if session is None:
            raise ValueError("An active database session is required to perform database operations.")
        return session

    def _ensure_uuid(self, val: Union[str, uuid.UUID, None]) -> Optional[uuid.UUID]:
        if val is None:
            return None
        if isinstance(val, uuid.UUID):
            return val
        return uuid.UUID(str(val))

    async def add_subject(
        self,
        user_id: Union[str, uuid.UUID],
        data: SubjectCreate,
        db: Optional[AsyncSession] = None,
    ) -> Subject:
        """Register a new course/subject for the student."""
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        if not uid:
            raise ValidationError("Valid user_id is required.")

        subject = Subject(
            user_id=uid,
            name=data.name.strip(),
            code=data.code.strip().upper(),
            semester=data.semester,
            department=data.department.strip() if data.department else None,
            instructor=data.instructor.strip() if data.instructor else None,
            total_classes=0,
            is_active=True,
        )
        session.add(subject)
        await session.commit()
        await session.refresh(subject)
        return subject

    async def get_subjects(
        self,
        user_id: Union[str, uuid.UUID],
        db: Optional[AsyncSession] = None,
    ) -> list[Subject]:
        """Fetch all active subjects for the user."""
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        stmt = (
            select(Subject)
            .where(Subject.user_id == uid, Subject.is_active.is_(True))
            .order_by(Subject.name.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def record_attendance(
        self,
        user_id: Union[str, uuid.UUID],
        subject_id: Union[str, uuid.UUID],
        date: Union[dt.date, dt.datetime, str],
        status: Union[ModelAttendanceStatus, str],
        notes: Optional[str] = None,
        db: Optional[AsyncSession] = None,
    ) -> AttendanceRecord:
        """Manually record or update an attendance entry for a subject.

        Student enters attendance manually.
        """
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        sid = self._ensure_uuid(subject_id)

        # Verify subject ownership
        sub_stmt = select(Subject).where(Subject.id == sid, Subject.user_id == uid)
        sub_res = await session.execute(sub_stmt)
        subject = sub_res.scalar_one_or_none()
        if not subject:
            raise NotFoundError("Subject not found or does not belong to the user.")

        # Normalize date
        record_date: dt.date
        if isinstance(date, dt.datetime):
            record_date = date.date()
        elif isinstance(date, dt.date):
            record_date = date
        else:
            record_date = dt.date.fromisoformat(str(date).split("T")[0])

        # Normalize status
        status_str = status.value if hasattr(status, "value") else str(status).lower()
        if status_str in ("present", "attended", "late"):
            model_status = ModelAttendanceStatus.PRESENT
        elif status_str in ("absent", "missed", "bunked"):
            model_status = ModelAttendanceStatus.ABSENT
        elif status_str in ("cancelled", "canceled", "off"):
            model_status = ModelAttendanceStatus.CANCELLED
        elif status_str in ("holiday", "leave"):
            model_status = ModelAttendanceStatus.HOLIDAY
        else:
            model_status = ModelAttendanceStatus.PRESENT

        # Check existing record for that subject and date to prevent duplicate collisions
        rec_stmt = select(AttendanceRecord).where(
            AttendanceRecord.subject_id == sid,
            AttendanceRecord.user_id == uid,
            AttendanceRecord.date == record_date,
        )
        rec_res = await session.execute(rec_stmt)
        record = rec_res.scalar_one_or_none()

        if record:
            record.status = model_status
            if notes is not None:
                record.notes = notes
        else:
            record = AttendanceRecord(
                subject_id=sid,
                user_id=uid,
                date=record_date,
                status=model_status,
                notes=notes,
            )
            session.add(record)

        # Flush to persist attendance record
        await session.flush()

        # Recalculate summary and update total_classes on subject
        await self.calculate_attendance(uid, sid, db=session)
        await session.commit()
        await session.refresh(record)
        return record

    async def bulk_record(
        self,
        user_id: Union[str, uuid.UUID],
        records: list[Any],
        db: Optional[AsyncSession] = None,
    ) -> list[AttendanceRecord]:
        """Bulk log multiple attendance records for the user."""
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        created_records: list[AttendanceRecord] = []
        affected_subjects: set[uuid.UUID] = set()

        for item in records:
            if isinstance(item, dict):
                sid = self._ensure_uuid(item.get("subject_id"))
                r_date = item.get("date")
                r_status = item.get("status")
                r_notes = item.get("notes") or item.get("remarks")
            elif hasattr(item, "subject_id"):
                sid = self._ensure_uuid(item.subject_id)
                r_date = getattr(item, "date", None)
                r_status = getattr(item, "status", None)
                r_notes = getattr(item, "remarks", None) or getattr(item, "notes", None)
            else:
                continue

            if not sid or not r_date or not r_status:
                continue

            record_date: dt.date
            if isinstance(r_date, dt.datetime):
                record_date = r_date.date()
            elif isinstance(r_date, dt.date):
                record_date = r_date
            else:
                record_date = dt.date.fromisoformat(str(r_date).split("T")[0])

            status_str = r_status.value if hasattr(r_status, "value") else str(r_status).lower()
            if status_str in ("present", "attended", "late"):
                model_status = ModelAttendanceStatus.PRESENT
            elif status_str in ("absent", "missed", "bunked"):
                model_status = ModelAttendanceStatus.ABSENT
            elif status_str in ("cancelled", "canceled", "off"):
                model_status = ModelAttendanceStatus.CANCELLED
            elif status_str in ("holiday", "leave"):
                model_status = ModelAttendanceStatus.HOLIDAY
            else:
                model_status = ModelAttendanceStatus.PRESENT

            rec_stmt = select(AttendanceRecord).where(
                AttendanceRecord.subject_id == sid,
                AttendanceRecord.user_id == uid,
                AttendanceRecord.date == record_date,
            )
            rec_res = await session.execute(rec_stmt)
            record = rec_res.scalar_one_or_none()

            if record:
                record.status = model_status
                if r_notes is not None:
                    record.notes = r_notes
            else:
                record = AttendanceRecord(
                    subject_id=sid,
                    user_id=uid,
                    date=record_date,
                    status=model_status,
                    notes=r_notes,
                )
                session.add(record)

            created_records.append(record)
            affected_subjects.add(sid)

        await session.flush()

        # Recalculate summary for all affected subjects
        for sid in affected_subjects:
            await self.calculate_attendance(uid, sid, db=session)

        await session.commit()
        for r in created_records:
            await session.refresh(r)
        return created_records

    async def calculate_attendance(
        self,
        user_id: Union[str, uuid.UUID],
        subject_id: Union[str, uuid.UUID],
        db: Optional[AsyncSession] = None,
    ) -> AttendanceCalculation:
        """Calculate attendance metrics and update AttendanceSummary for a subject.

        Calculations:
        - Attendance % = (attended / total) * 100
        - Classes needed = ceil((target * total - 100 * attended) / (100 - target))
        - Classes can miss = floor((100 * attended - target * total) / target)
        """
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        sid = self._ensure_uuid(subject_id)

        # Fetch subject
        sub_stmt = select(Subject).where(Subject.id == sid, Subject.user_id == uid)
        sub_res = await session.execute(sub_stmt)
        subject = sub_res.scalar_one_or_none()
        if not subject:
            raise NotFoundError("Subject not found.")

        # Fetch all records for this subject
        rec_stmt = select(AttendanceRecord).where(
            AttendanceRecord.subject_id == sid,
            AttendanceRecord.user_id == uid,
        )
        rec_res = await session.execute(rec_stmt)
        records = rec_res.scalars().all()

        attended = sum(1 for r in records if r.status == ModelAttendanceStatus.PRESENT)
        missed = sum(1 for r in records if r.status == ModelAttendanceStatus.ABSENT)
        total = attended + missed

        # Calculate percentage
        percentage = round((attended / total) * 100.0, 2) if total > 0 else 0.0

        # Retrieve target for subject or user default
        target_stmt = select(AttendanceTarget).where(
            AttendanceTarget.user_id == uid,
            (AttendanceTarget.subject_id == sid) | (AttendanceTarget.subject_id.is_(None)),
        ).order_by(AttendanceTarget.subject_id.desc().nullslast())
        target_res = await session.execute(target_stmt)
        target_row = target_res.scalars().first()
        target = target_row.target_percentage if target_row else 75.0

        # Classes needed: ceil((target * total - 100 * attended) / (100 - target))
        if target >= 100.0:
            if total > 0 and attended == total:
                classes_needed = 0
            elif total == 0:
                classes_needed = 0
            else:
                classes_needed = 999  # Cannot reach 100% after missing a class
        else:
            diff_needed = (target * total - 100.0 * attended) / (100.0 - target)
            classes_needed = max(0, math.ceil(diff_needed))

        # Classes can miss: floor((100 * attended - target * total) / target)
        if target <= 0.0:
            classes_can_miss = 0
        else:
            diff_miss = (100.0 * attended - target * total) / target
            classes_can_miss = max(0, math.floor(diff_miss))

        # Update subject total_classes
        subject.total_classes = total

        # Update or create AttendanceSummary
        sum_stmt = select(AttendanceSummary).where(
            AttendanceSummary.subject_id == sid,
            AttendanceSummary.user_id == uid,
        )
        sum_res = await session.execute(sum_stmt)
        summary = sum_res.scalar_one_or_none()
        now_utc = dt.datetime.now(dt.timezone.utc)

        if summary:
            summary.total_classes = total
            summary.attended = attended
            summary.missed = missed
            summary.percentage = percentage
            summary.classes_needed_for_target = classes_needed
            summary.classes_can_miss = classes_can_miss
            summary.last_calculated_at = now_utc
        else:
            summary = AttendanceSummary(
                user_id=uid,
                subject_id=sid,
                total_classes=total,
                attended=attended,
                missed=missed,
                percentage=percentage,
                classes_needed_for_target=classes_needed,
                classes_can_miss=classes_can_miss,
                last_calculated_at=now_utc,
            )
            session.add(summary)

        await session.flush()

        return AttendanceCalculation(
            total=total,
            attended=attended,
            missed=missed,
            percentage=percentage,
            target=target,
            classes_needed_for_target=classes_needed,
            classes_can_miss=classes_can_miss,
        )

    async def get_summary(
        self,
        user_id: Union[str, uuid.UUID],
        subject_id: Optional[Union[str, uuid.UUID]] = None,
        db: Optional[AsyncSession] = None,
    ) -> Union[AttendanceSummary, list[AttendanceSummary]]:
        """Get calculated attendance summary for a specific subject or all user subjects."""
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)

        if subject_id is not None:
            sid = self._ensure_uuid(subject_id)
            # Ensure summary is freshly calculated
            await self.calculate_attendance(uid, sid, db=session)
            await session.commit()
            stmt = select(AttendanceSummary).where(
                AttendanceSummary.user_id == uid,
                AttendanceSummary.subject_id == sid,
            )
            res = await session.execute(stmt)
            summary = res.scalar_one_or_none()
            if not summary:
                raise NotFoundError("Attendance summary not found.")
            return summary

        # Return summaries across all active subjects
        subjects = await self.get_subjects(uid, db=session)
        for s in subjects:
            await self.calculate_attendance(uid, s.id, db=session)
        await session.commit()

        stmt = (
            select(AttendanceSummary)
            .where(AttendanceSummary.user_id == uid)
            .order_by(AttendanceSummary.percentage.asc())
        )
        res = await session.execute(stmt)
        return list(res.scalars().all())

    async def set_target(
        self,
        user_id: Union[str, uuid.UUID],
        subject_id: Optional[Union[str, uuid.UUID]],
        target_pct: float,
        warning_threshold: float,
        db: Optional[AsyncSession] = None,
    ) -> AttendanceTarget:
        """Set or update an attendance target and warning threshold."""
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        sid = self._ensure_uuid(subject_id)

        if warning_threshold < target_pct:
            raise ValidationError("warning_threshold must be greater than or equal to target_pct.")

        stmt = select(AttendanceTarget).where(
            AttendanceTarget.user_id == uid,
            AttendanceTarget.subject_id == sid if sid else AttendanceTarget.subject_id.is_(None),
        )
        res = await session.execute(stmt)
        target = res.scalar_one_or_none()

        if target:
            target.target_percentage = target_pct
            target.warning_threshold = warning_threshold
        else:
            target = AttendanceTarget(
                user_id=uid,
                subject_id=sid,
                target_percentage=target_pct,
                warning_threshold=warning_threshold,
            )
            session.add(target)

        await session.commit()
        await session.refresh(target)
        return target

    async def check_warnings(
        self,
        user_id: Union[str, uuid.UUID],
        db: Optional[AsyncSession] = None,
    ) -> list[AttendanceWarning]:
        """Evaluate attendance for all subjects and produce alerts."""
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        subjects = await self.get_subjects(uid, db=session)
        warnings: list[AttendanceWarning] = []

        for sub in subjects:
            calc = await self.calculate_attendance(uid, sub.id, db=session)

            # Retrieve target and warning threshold
            target_stmt = select(AttendanceTarget).where(
                AttendanceTarget.user_id == uid,
                (AttendanceTarget.subject_id == sub.id) | (AttendanceTarget.subject_id.is_(None)),
            ).order_by(AttendanceTarget.subject_id.desc().nullslast())
            target_res = await session.execute(target_stmt)
            target_row = target_res.scalars().first()

            target_pct = target_row.target_percentage if target_row else 75.0
            warning_thresh = target_row.warning_threshold if target_row else 80.0

            if calc.total == 0:
                continue

            if calc.percentage < target_pct:
                if calc.percentage < target_pct - 10.0 or calc.percentage < 65.0:
                    severity = "critical"
                    msg = (
                        f"Critical detention risk in {sub.name} ({sub.code}): "
                        f"Current attendance is {calc.percentage:.1f}% (required {target_pct:.1f}%). "
                        f"Must attend the next {calc.classes_needed_for_target} consecutive classes to recover."
                    )
                else:
                    severity = "warning"
                    msg = (
                        f"Attendance below requirement in {sub.name} ({sub.code}): "
                        f"{calc.percentage:.1f}% vs target {target_pct:.1f}%. "
                        f"Must attend next {calc.classes_needed_for_target} classes."
                    )
                warnings.append(
                    AttendanceWarning(
                        subject=f"{sub.name} ({sub.code})",
                        current_pct=calc.percentage,
                        target_pct=target_pct,
                        warning_message=msg,
                        severity=severity,
                    )
                )
            elif calc.percentage < warning_thresh:
                msg = (
                    f"Attendance buffer warning for {sub.name} ({sub.code}): "
                    f"Current {calc.percentage:.1f}% is nearing threshold {warning_thresh:.1f}%. "
                    f"You can only afford to miss {calc.classes_can_miss} more classes."
                )
                warnings.append(
                    AttendanceWarning(
                        subject=f"{sub.name} ({sub.code})",
                        current_pct=calc.percentage,
                        target_pct=target_pct,
                        warning_message=msg,
                        severity="warning",
                    )
                )
            else:
                msg = (
                    f"Attendance healthy in {sub.name} ({sub.code}): "
                    f"{calc.percentage:.1f}% (target {target_pct:.1f}%). Safe to miss {calc.classes_can_miss} classes."
                )
                warnings.append(
                    AttendanceWarning(
                        subject=f"{sub.name} ({sub.code})",
                        current_pct=calc.percentage,
                        target_pct=target_pct,
                        warning_message=msg,
                        severity="info",
                    )
                )

        await session.commit()
        return warnings

    async def project_attendance(
        self,
        user_id: Union[str, uuid.UUID],
        subject_id: Union[str, uuid.UUID],
        upcoming_classes: int,
        planned_absent: int = 0,
        db: Optional[AsyncSession] = None,
    ) -> ProjectedAttendance:
        """Project future attendance percentage given expected classes and planned absences.

        Formula:
        Projected = (attended + upcoming - planned_absent) / (total + upcoming) * 100
        """
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        sid = self._ensure_uuid(subject_id)

        sub_stmt = select(Subject).where(Subject.id == sid, Subject.user_id == uid)
        sub_res = await session.execute(sub_stmt)
        subject = sub_res.scalar_one_or_none()
        if not subject:
            raise NotFoundError("Subject not found.")

        calc = await self.calculate_attendance(uid, sid, db=session)

        safe_upcoming = max(0, upcoming_classes)
        safe_planned_absent = max(0, min(planned_absent, safe_upcoming))

        new_total = calc.total + safe_upcoming
        new_attended = calc.attended + (safe_upcoming - safe_planned_absent)

        projected_pct = (
            round((new_attended / new_total) * 100.0, 2) if new_total > 0 else 0.0
        )
        meets_target = projected_pct >= calc.target

        return ProjectedAttendance(
            subject_id=sid,
            subject_name=subject.name,
            current_percentage=calc.percentage,
            projected_percentage=projected_pct,
            upcoming_classes=safe_upcoming,
            planned_absent=safe_planned_absent,
            target_percentage=calc.target,
            meets_target=meets_target,
        )

    async def get_analytics(
        self,
        user_id: Union[str, uuid.UUID],
        db: Optional[AsyncSession] = None,
    ) -> AttendanceAnalytics:
        """Aggregate comprehensive attendance analytics and health across all enrolled subjects."""
        session = self._get_session(db)
        uid = self._ensure_uuid(user_id)
        subjects = await self.get_subjects(uid, db=session)

        if not subjects:
            return AttendanceAnalytics(
                overall_percentage=0.0,
                subjects=[],
                at_risk_subjects=[],
                warnings=[],
                target_percentage=75.0,
            )

        total_classes_all = 0
        total_attended_all = 0
        subject_summaries: list[AttendanceSummaryResponse] = []
        at_risk: list[str] = []

        # Get global default target
        target_stmt = select(AttendanceTarget).where(
            AttendanceTarget.user_id == uid,
            AttendanceTarget.subject_id.is_(None),
        )
        target_res = await session.execute(target_stmt)
        default_target = target_res.scalar_one_or_none()
        global_target = default_target.target_percentage if default_target else 75.0

        for sub in subjects:
            calc = await self.calculate_attendance(uid, sub.id, db=session)
            total_classes_all += calc.total
            total_attended_all += calc.attended

            if calc.percentage < calc.target:
                status = SubjectStatus.CRITICAL if calc.percentage < calc.target - 10 else SubjectStatus.WARNING
                at_risk.append(f"{sub.name} ({sub.code})")
            else:
                status = SubjectStatus.SAFE

            subject_summaries.append(
                AttendanceSummaryResponse(
                    subject=f"{sub.name} ({sub.code})",
                    subject_id=sub.id,
                    total=calc.total,
                    attended=calc.attended,
                    missed=calc.missed,
                    percentage=calc.percentage,
                    target=calc.target,
                    classes_needed=calc.classes_needed_for_target,
                    classes_can_miss=calc.classes_can_miss,
                    projected=calc.percentage,
                    status=status,
                )
            )

        overall_pct = (
            round((total_attended_all / total_classes_all) * 100.0, 2)
            if total_classes_all > 0
            else 0.0
        )

        all_warnings = await self.check_warnings(uid, db=session)
        warning_messages = [
            w.warning_message for w in all_warnings if w.severity in ("critical", "warning")
        ]

        await session.commit()

        return AttendanceAnalytics(
            overall_percentage=overall_pct,
            subjects=subject_summaries,
            at_risk_subjects=at_risk,
            warnings=warning_messages,
            target_percentage=global_target,
        )
