import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.session import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # One-to-one profile relationships
    student_profile: Mapped[Optional["StudentProfile"]] = relationship(
        "StudentProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    personal_information: Mapped[Optional["PersonalInformation"]] = relationship(
        "PersonalInformation",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    academic_information: Mapped[Optional["AcademicInformation"]] = relationship(
        "AcademicInformation",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    family_information: Mapped[Optional["FamilyInformation"]] = relationship(
        "FamilyInformation",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    contact_information: Mapped[Optional["ContactInformation"]] = relationship(
        "ContactInformation",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    enrollment_number: Mapped[Optional[str]] = mapped_column(
        String(100), index=True, nullable=True
    )
    program: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    semester: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    admission_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    admission_session: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    is_profile_complete: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User", back_populates="student_profile")


class PersonalInformation(Base):
    __tablename__ = "personal_information"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    full_name_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    date_of_birth_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    nationality: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    blood_group: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User", back_populates="personal_information")


class AcademicInformation(Base):
    __tablename__ = "academic_information"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    class_10_board: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    class_10_school: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    class_10_percentage_encrypted: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True
    )
    class_10_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    class_12_board: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    class_12_school: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    class_12_percentage_encrypted: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True
    )
    class_12_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    graduation_university: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True
    )
    graduation_degree: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    graduation_percentage_encrypted: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True
    )
    graduation_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    current_cgpa_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User", back_populates="academic_information")


class FamilyInformation(Base):
    __tablename__ = "family_information"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    father_name_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mother_name_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    guardian_name_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    guardian_relation: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    guardian_phone_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User", back_populates="family_information")


class ContactInformation(Base):
    __tablename__ = "contact_information"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    permanent_address_encrypted: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True
    )
    correspondence_address_encrypted: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True
    )
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    pincode: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User", back_populates="contact_information")
