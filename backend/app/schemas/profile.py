"""Student profile schemas covering personal, academic, family, contact, and documents."""

from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.schemas.common import EmailStr


class Gender(str, Enum):
    MALE = "male"
    FEMALE = "female"
    NON_BINARY = "non_binary"
    OTHER = "other"
    PREFER_NOT_TO_SAY = "prefer_not_to_say"


class DocumentType(str, Enum):
    AADHAAR = "aadhaar"
    PAN = "pan"
    TRANSCRIPT = "transcript"
    GRADE_CARD = "grade_card"
    RESUME = "resume"
    COLLEGE_ID = "college_id"
    FEE_RECEIPT = "fee_receipt"
    BONAFIDE = "bonafide"
    OTHER = "other"


# --- Personal Info ---
class PersonalInfoBase(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    nationality: Optional[str] = "Indian"
    aadhaar_last_four: Optional[str] = Field(None, min_length=4, max_length=4)
    pan_number: Optional[str] = Field(None, max_length=10)

    @field_validator("aadhaar_last_four")
    @classmethod
    def validate_aadhaar_four(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if not v.isdigit() or len(v) != 4:
                raise ValueError("aadhaar_last_four must be exactly 4 digits")
        return v


class PersonalInfoCreate(PersonalInfoBase):
    pass


class PersonalInfoUpdate(BaseModel):
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    nationality: Optional[str] = None
    aadhaar_last_four: Optional[str] = Field(None, min_length=4, max_length=4)
    pan_number: Optional[str] = Field(None, max_length=10)

    @field_validator("aadhaar_last_four")
    @classmethod
    def validate_aadhaar_four(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if not v.isdigit() or len(v) != 4:
                raise ValueError("aadhaar_last_four must be exactly 4 digits")
        return v


class PersonalInfoResponse(PersonalInfoBase):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None


# --- Academic Info ---
class AcademicInfoBase(BaseModel):
    roll_number: str = Field(..., min_length=1, max_length=50)
    registration_number: Optional[str] = Field(None, max_length=50)
    institution_name: str = Field(..., min_length=1, max_length=200)
    department: str = Field(..., min_length=1, max_length=100)
    degree_program: str = Field(..., min_length=1, max_length=100)
    branch_or_specialization: Optional[str] = Field(None, max_length=100)
    current_semester: int = Field(..., ge=1, le=12)
    current_year: int = Field(..., ge=1, le=6)
    cgpa: Optional[float] = Field(None, ge=0.0, le=10.0)
    batch_year: Optional[int] = Field(None, ge=1990, le=2100)
    expected_graduation_year: Optional[int] = Field(None, ge=1990, le=2100)


class AcademicInfoCreate(AcademicInfoBase):
    pass


class AcademicInfoUpdate(BaseModel):
    roll_number: Optional[str] = Field(None, min_length=1, max_length=50)
    registration_number: Optional[str] = Field(None, max_length=50)
    institution_name: Optional[str] = Field(None, min_length=1, max_length=200)
    department: Optional[str] = Field(None, min_length=1, max_length=100)
    degree_program: Optional[str] = Field(None, min_length=1, max_length=100)
    branch_or_specialization: Optional[str] = Field(None, max_length=100)
    current_semester: Optional[int] = Field(None, ge=1, le=12)
    current_year: Optional[int] = Field(None, ge=1, le=6)
    cgpa: Optional[float] = Field(None, ge=0.0, le=10.0)
    batch_year: Optional[int] = Field(None, ge=1990, le=2100)
    expected_graduation_year: Optional[int] = Field(None, ge=1990, le=2100)


class AcademicInfoResponse(AcademicInfoBase):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None


# --- Family Info ---
class FamilyInfoBase(BaseModel):
    father_name: Optional[str] = Field(None, max_length=150)
    father_occupation: Optional[str] = Field(None, max_length=100)
    father_phone: Optional[str] = Field(None, max_length=20)
    mother_name: Optional[str] = Field(None, max_length=150)
    mother_occupation: Optional[str] = Field(None, max_length=100)
    mother_phone: Optional[str] = Field(None, max_length=20)
    guardian_name: Optional[str] = Field(None, max_length=150)
    guardian_phone: Optional[str] = Field(None, max_length=20)
    annual_family_income: Optional[float] = Field(None, ge=0.0)


class FamilyInfoCreate(FamilyInfoBase):
    pass


class FamilyInfoUpdate(BaseModel):
    father_name: Optional[str] = Field(None, max_length=150)
    father_occupation: Optional[str] = Field(None, max_length=100)
    father_phone: Optional[str] = Field(None, max_length=20)
    mother_name: Optional[str] = Field(None, max_length=150)
    mother_occupation: Optional[str] = Field(None, max_length=100)
    mother_phone: Optional[str] = Field(None, max_length=20)
    guardian_name: Optional[str] = Field(None, max_length=150)
    guardian_phone: Optional[str] = Field(None, max_length=20)
    annual_family_income: Optional[float] = Field(None, ge=0.0)


class FamilyInfoResponse(FamilyInfoBase):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None


# --- Contact Info ---
class ContactInfoBase(BaseModel):
    primary_email: EmailStr
    secondary_email: Optional[EmailStr] = None
    phone_number: str = Field(..., min_length=5, max_length=20)
    alternate_phone: Optional[str] = Field(None, max_length=20)
    current_address: Optional[str] = None
    permanent_address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: Optional[str] = Field(default="India", max_length=100)


class ContactInfoCreate(ContactInfoBase):
    pass


class ContactInfoUpdate(BaseModel):
    primary_email: Optional[EmailStr] = None
    secondary_email: Optional[EmailStr] = None
    phone_number: Optional[str] = Field(None, min_length=5, max_length=20)
    alternate_phone: Optional[str] = Field(None, max_length=20)
    current_address: Optional[str] = None
    permanent_address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: Optional[str] = Field(None, max_length=100)


class ContactInfoResponse(ContactInfoBase):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None


# --- Full Student Profile ---
class StudentProfileCreate(BaseModel):
    """Create request for student profile, supporting nested records."""

    personal_info: Optional[PersonalInfoCreate] = None
    academic_info: Optional[AcademicInfoCreate] = None
    family_info: Optional[FamilyInfoCreate] = None
    contact_info: Optional[ContactInfoCreate] = None


class StudentProfileUpdate(BaseModel):
    """Update request for student profile."""

    personal_info: Optional[PersonalInfoUpdate] = None
    academic_info: Optional[AcademicInfoUpdate] = None
    family_info: Optional[FamilyInfoUpdate] = None
    contact_info: Optional[ContactInfoUpdate] = None


class StudentProfileResponse(BaseModel):
    """Complete student profile representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    personal_info: Optional[PersonalInfoResponse] = None
    academic_info: Optional[AcademicInfoResponse] = None
    family_info: Optional[FamilyInfoResponse] = None
    contact_info: Optional[ContactInfoResponse] = None
    completeness_percentage: float = Field(ge=0.0, le=100.0, default=0.0)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# --- Document Upload & Metadata ---
class DocumentUpload(BaseModel):
    """Request model for student document upload and indexing."""

    document_name: str = Field(..., min_length=1, max_length=255)
    document_type: DocumentType | str = Field(default=DocumentType.OTHER)
    description: Optional[str] = None
    file_url: Optional[str] = None


class DocumentResponse(BaseModel):
    """Response model for uploaded profile document."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    document_name: str
    document_type: str
    description: Optional[str] = None
    file_url: Optional[str] = None
    file_size_bytes: Optional[int] = None
    mime_type: Optional[str] = None
    uploaded_at: datetime


# --- Completeness ---
class ProfileCompleteness(BaseModel):
    """Summary of profile completion status and gaps."""

    percentage: float = Field(ge=0.0, le=100.0, description="Percentage of profile fields filled")
    missing_fields: list[str] = Field(default_factory=list, description="List of required or recommended missing fields")
    completed_sections: list[str] = Field(default_factory=list, description="Sections that are 100% complete")
    incomplete_sections: list[str] = Field(default_factory=list, description="Sections with missing information")
