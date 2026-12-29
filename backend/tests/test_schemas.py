"""Comprehensive unit tests for UniPilot Pydantic v2 schemas."""

import datetime as dt
import unittest
from types import SimpleNamespace
from uuid import uuid4

from pydantic import ValidationError

from backend.app.schemas.attendance import (
    AttendanceAnalytics,
    AttendanceRecordBulkCreate,
    AttendanceRecordCreate,
    AttendanceRecordResponse,
    AttendanceStatus,
    AttendanceSummaryResponse,
    AttendanceTargetUpdate,
    SubjectCreate,
    SubjectResponse,
    SubjectStatus,
    SubjectUpdate,
)
from backend.app.schemas.chat import (
    AgentLogResponse,
    AgentStatus,
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ChatSessionResponse,
    MessageRole,
)
from backend.app.schemas.common import (
    BaseSchema,
    EmailStr,
    ErrorResponse,
    HealthResponse,
    ORMBaseSchema,
    PaginatedResponse,
    SuccessResponse,
)
from backend.app.schemas.email import (
    ActionApproval,
    ActionStatus,
    ActionType,
    EmailActionResponse,
    EmailClassification,
    EmailMessageResponse,
    GmailConnectRequest,
    GmailConnectResponse,
)
from backend.app.schemas.forms import (
    AutofillApproval,
    AutofillSessionResponse,
    AutofillStatus,
    DetectedFormResponse,
    FieldMappingResponse,
    FieldType,
    FormFieldSchema,
    FormDetectionRequest,
    GeneratedAnswer,
    MappingAction,
)
from backend.app.schemas.knowledge import (
    ChangeType,
    DocumentCategory,
    DocumentResponse as KnowledgeDocumentResponse,
    SearchQuery,
    SearchResponse,
    SearchResult,
    UniversityUpdate,
)
from backend.app.schemas.profile import (
    AcademicInfoCreate,
    AcademicInfoResponse,
    AcademicInfoUpdate,
    ContactInfoCreate,
    ContactInfoResponse,
    ContactInfoUpdate,
    DocumentResponse as ProfileDocumentResponse,
    DocumentType,
    DocumentUpload,
    FamilyInfoCreate,
    FamilyInfoResponse,
    FamilyInfoUpdate,
    Gender,
    PersonalInfoCreate,
    PersonalInfoResponse,
    PersonalInfoUpdate,
    ProfileCompleteness,
    StudentProfileCreate,
    StudentProfileResponse,
    StudentProfileUpdate,
)
from backend.app.schemas.task import (
    DeadlineCreate,
    DeadlineResponse,
    NotificationResponse,
    NotificationType,
    Priority,
    ReminderCreate,
    ReminderResponse,
    SourceType,
    TaskCategory,
    TaskCreate,
    TaskResponse,
    TaskStatus,
    TaskUpdate,
)
from backend.app.schemas.user import (
    Token,
    TokenData,
    UserCreate,
    UserLogin,
    UserResponse,
    UserRole,
    UserUpdate,
)


class TestCommonSchemas(unittest.TestCase):
    def test_paginated_response(self):
        resp = PaginatedResponse[str](
            items=["item1", "item2"],
            total=2,
            page=1,
            page_size=10,
            pages=1,
        )
        self.assertEqual(resp.total, 2)
        self.assertEqual(len(resp.items), 2)
        self.assertEqual(resp.pages, 1)

    def test_error_response(self):
        err = ErrorResponse(
            detail="Item not found",
            error_code="NOT_FOUND",
        )
        self.assertEqual(err.error_code, "NOT_FOUND")
        self.assertIsInstance(err.timestamp, dt.datetime)

    def test_health_response(self):
        health = HealthResponse()
        self.assertEqual(health.status, "healthy")
        self.assertEqual(health.database, "connected")
        self.assertEqual(health.redis, "connected")
        self.assertEqual(health.version, "1.0.0")

    def test_success_response(self):
        success = SuccessResponse[dict](
            message="Created",
            data={"id": "123"},
        )
        self.assertTrue(success.success)
        self.assertEqual(success.data["id"], "123")


class TestUserSchemas(unittest.TestCase):
    def test_user_create_success(self):
        user = UserCreate(
            email="STUDENT@University.EDU ",
            password="securePassword123",
            full_name="  Aarav Sharma  ",
        )
        self.assertEqual(user.email, "student@university.edu")
        self.assertEqual(user.full_name, "Aarav Sharma")

    def test_user_create_invalid_password(self):
        with self.assertRaises(ValidationError):
            UserCreate(
                email="student@univ.edu",
                password="short",
                full_name="Test Student",
            )

    def test_user_login(self):
        login = UserLogin(
            email="  student@univ.edu",
            password="secretPassword",
        )
        self.assertEqual(login.email, "student@univ.edu")

    def test_user_response_from_orm(self):
        user_id = uuid4()
        now = dt.datetime.now(dt.timezone.utc)
        mock_user = SimpleNamespace(
            id=user_id,
            email="test@univ.edu",
            full_name="Test User",
            is_active=True,
            created_at=now,
            updated_at=None,
        )
        resp = UserResponse.model_validate(mock_user)
        self.assertEqual(resp.id, user_id)
        self.assertEqual(resp.email, "test@univ.edu")

    def test_token_and_token_data(self):
        uid = uuid4()
        t = Token(access_token="xyz.abc.123", token_type="bearer", expires_in=3600)
        td = TokenData(user_id=uid, email="test@univ.edu")
        self.assertEqual(t.token_type, "bearer")
        self.assertEqual(td.user_id, uid)


class TestProfileSchemas(unittest.TestCase):
    def test_personal_info_create_and_validation(self):
        p = PersonalInfoCreate(
            first_name="Rohan",
            last_name="Verma",
            date_of_birth=dt.date(2003, 5, 15),
            gender="male",
            blood_group="O+",
            aadhaar_last_four="1234",
        )
        self.assertEqual(p.first_name, "Rohan")
        self.assertEqual(p.aadhaar_last_four, "1234")

        # Invalid aadhaar last 4
        with self.assertRaises(ValidationError):
            PersonalInfoCreate(
                first_name="Rohan",
                last_name="Verma",
                aadhaar_last_four="123",
            )

    def test_academic_info_create(self):
        a = AcademicInfoCreate(
            roll_number="CS21B001",
            institution_name="National Institute of Technology",
            department="Computer Science and Engineering",
            degree_program="B.Tech",
            current_semester=6,
            current_year=3,
            cgpa=8.75,
            batch_year=2021,
            expected_graduation_year=2025,
        )
        self.assertEqual(a.cgpa, 8.75)
        self.assertEqual(a.current_semester, 6)

    def test_academic_info_invalid_cgpa(self):
        with self.assertRaises(ValidationError):
            AcademicInfoCreate(
                roll_number="CS21B001",
                institution_name="NIT",
                department="CSE",
                degree_program="B.Tech",
                current_semester=6,
                current_year=3,
                cgpa=11.5,
            )

    def test_contact_and_family_info(self):
        c = ContactInfoCreate(
            primary_email="rohan@univ.edu",
            phone_number="+91-9876543210",
            city="Bengaluru",
            state="Karnataka",
        )
        self.assertEqual(c.country, "India")

        f = FamilyInfoCreate(
            father_name="Sanjay Verma",
            father_occupation="Engineer",
            mother_name="Sunita Verma",
            annual_family_income=1200000.0,
        )
        self.assertEqual(f.father_name, "Sanjay Verma")

    def test_nested_student_profile(self):
        uid = uuid4()
        pid = uuid4()
        profile = StudentProfileCreate(
            personal_info=PersonalInfoCreate(first_name="Aarav", last_name="Kumar"),
            academic_info=AcademicInfoCreate(
                roll_number="21CS101",
                institution_name="IIT",
                department="CSE",
                degree_program="B.Tech",
                current_semester=5,
                current_year=3,
            ),
        )
        self.assertEqual(profile.personal_info.first_name, "Aarav")

        mock_profile = SimpleNamespace(
            id=pid,
            user_id=uid,
            personal_info=SimpleNamespace(
                first_name="Aarav",
                last_name="Kumar",
                date_of_birth=None,
                gender=None,
                blood_group=None,
                nationality="Indian",
                aadhaar_last_four=None,
                pan_number=None,
                id=uuid4(),
            ),
            academic_info=None,
            family_info=None,
            contact_info=None,
            completeness_percentage=45.0,
            created_at=dt.datetime.now(dt.timezone.utc),
            updated_at=None,
        )
        resp = StudentProfileResponse.model_validate(mock_profile)
        self.assertEqual(resp.id, pid)
        self.assertEqual(resp.personal_info.first_name, "Aarav")

    def test_profile_completeness_and_document(self):
        comp = ProfileCompleteness(
            percentage=85.0,
            missing_fields=["family_info.annual_family_income"],
            completed_sections=["personal_info", "academic_info"],
            incomplete_sections=["family_info"],
        )
        self.assertEqual(comp.percentage, 85.0)

        doc = DocumentUpload(
            document_name="Aadhaar Card",
            document_type=DocumentType.AADHAAR,
            description="Verified ID card copy",
        )
        self.assertEqual(doc.document_type, DocumentType.AADHAAR)


class TestKnowledgeSchemas(unittest.TestCase):
    def test_search_query_and_response(self):
        sq = SearchQuery(
            query="attendance criteria for semester exams",
            limit=5,
            offset=0,
        )
        self.assertEqual(sq.limit, 5)

        res = SearchResult(
            content="Students must maintain a minimum of 75% attendance.",
            source_url="https://univ.edu/rules/attendance.pdf",
            source_title="Academic Regulations 2024",
            relevance_score=0.94,
            document_category="academic_regulation",
        )
        resp = SearchResponse(
            results=[res],
            total=1,
            query=sq.query,
            execution_time_ms=12.4,
        )
        self.assertEqual(len(resp.results), 1)
        self.assertEqual(resp.results[0].relevance_score, 0.94)

    def test_university_update(self):
        upd = UniversityUpdate(
            title="Revised End-Semester Exam Schedule Announced",
            summary="Examinations delayed by one week due to annual convocation.",
            change_type=ChangeType.EXAM_SCHEDULE,
            affected_students=["Sem 4", "Sem 6", "Sem 8"],
        )
        self.assertEqual(upd.change_type, ChangeType.EXAM_SCHEDULE)


class TestEmailSchemas(unittest.TestCase):
    def test_email_connect_and_message(self):
        req = GmailConnectRequest(authorization_code="4/0AWgavT...")
        self.assertTrue(len(req.authorization_code) > 0)

        conn = GmailConnectResponse(
            email_address="student@gmail.com",
            is_connected=True,
        )
        self.assertTrue(conn.is_connected)

        msg = EmailMessageResponse(
            id="msg_18fa394bc2",
            subject="Urgent: Submit Elective Preference Form",
            sender="academic_office@univ.edu",
            received_at=dt.datetime.now(dt.timezone.utc),
            summary="Deadline for choosing open electives is Friday 5 PM.",
            is_actionable=True,
            classification=EmailClassification.ACADEMIC,
        )
        self.assertTrue(msg.is_actionable)
        self.assertEqual(msg.classification, EmailClassification.ACADEMIC)

    def test_email_action_and_approval(self):
        aid = uuid4()
        action = EmailActionResponse(
            id=aid,
            action_type=ActionType.FORM_FILL,
            description="Fill out elective choice Google Form",
            deadline=dt.datetime.now(dt.timezone.utc),
            status=ActionStatus.PENDING,
            form_url="https://forms.gle/xyz123",
        )
        self.assertEqual(action.status, ActionStatus.PENDING)

        approval = ActionApproval(
            action_id=aid,
            approved=True,
            notes="Please choose Machine Learning as priority 1",
        )
        self.assertTrue(approval.approved)


class TestFormSchemas(unittest.TestCase):
    def test_form_detection_and_field_count(self):
        fields = [
            FormFieldSchema(
                field_index=0,
                field_type=FieldType.TEXT,
                field_name="student_name",
                field_label="Full Name",
                is_required=True,
            ),
            FormFieldSchema(
                field_index=1,
                field_type=FieldType.EMAIL,
                field_name="email",
                field_label="College Email",
                is_required=True,
            ),
        ]
        resp = DetectedFormResponse(
            form_title="Hostel Room Application 2025",
            fields=fields,
        )
        self.assertEqual(resp.field_count, 2)

    def test_autofill_session_and_approval(self):
        sid = uuid4()
        mapping = FieldMappingResponse(
            form_field="student_name",
            profile_field="personal_info.first_name",
            mapped_value_preview="Aarav",
            confidence=0.98,
            action=MappingAction.AUTO_FILL,
            reason="Direct match on student full name",
        )
        session = AutofillSessionResponse(
            id=sid,
            url="https://forms.gle/abc",
            status=AutofillStatus.WAITING_APPROVAL,
            mappings=[mapping],
            unmapped_fields=[],
            requires_approval=True,
        )
        self.assertEqual(session.status, AutofillStatus.WAITING_APPROVAL)

        approval = AutofillApproval(
            session_id=sid,
            approved_fields=["student_name"],
            manual_values={"room_type": "Single AC"},
        )
        self.assertIn("student_name", approval.approved_fields)

    def test_generated_answer(self):
        ans = GeneratedAnswer(
            question="Why are you applying for this student research scholarship?",
            answer="I am applying to advance my work in distributed AI systems under Dr. Rao.",
            based_on=["academic_info.cgpa", "research_interests"],
            confidence=0.92,
        )
        self.assertEqual(ans.confidence, 0.92)


class TestAttendanceSchemas(unittest.TestCase):
    def test_subject_create_and_response(self):
        sub = SubjectCreate(
            name="Distributed Systems",
            code="CS402",
            semester=7,
            department="Computer Science",
            instructor="Dr. Anjali Gupta",
        )
        self.assertEqual(sub.code, "CS402")

        sid = uuid4()
        s_resp = SubjectResponse(
            id=sid,
            name=sub.name,
            code=sub.code,
            total_classes=40,
            attended=34,
            missed=6,
            percentage=85.0,
            status=SubjectStatus.SAFE,
        )
        self.assertEqual(s_resp.percentage, 85.0)

    def test_attendance_records(self):
        sid = uuid4()
        rec = AttendanceRecordCreate(
            subject_id=sid,
            date=dt.date(2026, 11, 18),
            status=AttendanceStatus.PRESENT,
        )
        bulk = AttendanceRecordBulkCreate(records=[rec])
        self.assertEqual(len(bulk.records), 1)

    def test_attendance_summary_and_analytics(self):
        summ = AttendanceSummaryResponse(
            subject="Compiler Design",
            total=30,
            attended=21,
            missed=9,
            percentage=70.0,
            target=75.0,
            classes_needed=6,
            classes_can_miss=0,
            projected=74.5,
            status=SubjectStatus.WARNING,
        )
        self.assertEqual(summ.classes_needed, 6)

        analytics = AttendanceAnalytics(
            overall_percentage=78.2,
            subjects=[summ],
            at_risk_subjects=["Compiler Design"],
            warnings=["Compiler Design is below target (70% < 75%)"],
        )
        self.assertEqual(len(analytics.warnings), 1)

    def test_attendance_target_update(self):
        t = AttendanceTargetUpdate(
            target_percentage=75.0,
            warning_threshold=80.0,
        )
        self.assertEqual(t.target_percentage, 75.0)

        # Invalid: warning threshold < target percentage
        with self.assertRaises(ValidationError):
            AttendanceTargetUpdate(
                target_percentage=85.0,
                warning_threshold=75.0,
            )


class TestTaskSchemas(unittest.TestCase):
    def test_deadline_and_task(self):
        dl = DeadlineCreate(
            title="Submit Operating Systems Lab 4",
            deadline_date=dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=2),
            source_type=SourceType.EMAIL,
            priority=Priority.HIGH,
            category=TaskCategory.ASSIGNMENT,
        )
        self.assertEqual(dl.priority, Priority.HIGH)

        t = TaskCreate(
            title="Complete Shell scripting part",
            priority=Priority.MEDIUM,
            category=TaskCategory.ASSIGNMENT,
        )
        self.assertEqual(t.status, TaskStatus.PENDING)

    def test_reminder_and_notification(self):
        rem = ReminderCreate(
            message="OS Lab deadline in 2 hours",
            remind_at=dt.datetime.now(dt.timezone.utc),
            is_recurring=False,
        )
        self.assertFalse(rem.is_recurring)

        nid = uuid4()
        notif = NotificationResponse(
            id=nid,
            title="Low Attendance Alert",
            message="Your attendance in Compiler Design dropped to 70%.",
            type=NotificationType.ATTENDANCE,
            is_read=False,
            priority=Priority.URGENT,
            created_at=dt.datetime.now(dt.timezone.utc),
        )
        self.assertFalse(notif.is_read)


class TestChatSchemas(unittest.TestCase):
    def test_chat_lifecycle(self):
        sid = uuid4()
        req = ChatRequest(
            message="What is the grace period for semester tuition fee payment?",
            session_id=sid,
        )
        self.assertEqual(req.session_id, sid)

        resp = ChatResponse(
            message="According to Circular 42, the grace period is 10 days with a ₹500 late fee.",
            sources=["https://univ.edu/circulars/fee_2024.pdf"],
            agent_used="KnowledgeAgent",
            session_id=sid,
        )
        self.assertEqual(resp.agent_used, "KnowledgeAgent")

        msg = ChatMessageResponse(
            id=uuid4(),
            role=MessageRole.USER,
            content=req.message,
            created_at=dt.datetime.now(dt.timezone.utc),
        )
        self.assertEqual(msg.role, MessageRole.USER)

        log = AgentLogResponse(
            agent_name="KnowledgeAgent",
            action="vector_search",
            status=AgentStatus.SUCCESS,
            duration_ms=45.2,
            created_at=dt.datetime.now(dt.timezone.utc),
        )
        self.assertEqual(log.duration_ms, 45.2)


if __name__ == "__main__":
    unittest.main()
