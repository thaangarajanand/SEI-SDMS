"""HR Intelligence models: Employees, Skill Matrix, Training, Appraisals."""
from __future__ import annotations

from datetime import date, datetime
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sei_sdis.extensions import db
from sei_sdis.models.core import utcnow


class Employee(db.Model):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    designation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    joining_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    exit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="Active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    department = relationship("Department", back_populates="employees")
    skills = relationship("SkillRecord", back_populates="employee", cascade="all, delete-orphan")
    trainings = relationship("TrainingRecord", back_populates="employee", cascade="all, delete-orphan")
    appraisals = relationship("AppraisalRecord", back_populates="employee", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "employee_code": self.employee_code,
            "full_name": self.full_name,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "designation": self.designation,
            "email": self.email,
            "joining_date": self.joining_date.isoformat() if self.joining_date else None,
            "exit_date": self.exit_date.isoformat() if self.exit_date else None,
            "status": self.status,
        }


class SkillRecord(db.Model):
    __tablename__ = "skill_matrix"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    skill_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    skill_category: Mapped[str] = mapped_column(String(60), default="Technical", nullable=False)
    skill_level: Mapped[str | None] = mapped_column(String(40), nullable=True)  # Only where documented
    certification: Mapped[str | None] = mapped_column(String(160), nullable=True)
    assessment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    supporting_file_id: Mapped[int | None] = mapped_column(ForeignKey("files.id", ondelete="SET NULL"), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(40), default="Needs Verification", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee = relationship("Employee", back_populates="skills")
    supporting_file = relationship("FileRecord")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "employee_id": self.employee_id,
            "employee_name": self.employee.full_name if self.employee else None,
            "department_name": self.employee.department.name if self.employee and self.employee.department else None,
            "skill_name": self.skill_name,
            "skill_category": self.skill_category,
            "skill_level": self.skill_level,
            "certification": self.certification,
            "assessment_date": self.assessment_date.isoformat() if self.assessment_date else None,
            "supporting_file_id": self.supporting_file_id,
            "supporting_filename": self.supporting_file.filename if self.supporting_file else None,
            "verification_status": self.verification_status,
        }


class TrainingRecord(db.Model):
    __tablename__ = "training_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    training_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    duration: Mapped[str | None] = mapped_column(String(60), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(160), nullable=True)
    certificate_ref: Mapped[str | None] = mapped_column(String(160), nullable=True)
    supporting_file_id: Mapped[int | None] = mapped_column(ForeignKey("files.id", ondelete="SET NULL"), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(40), default="Needs Verification", nullable=False)

    employee = relationship("Employee", back_populates="trainings")
    department = relationship("Department")
    supporting_file = relationship("FileRecord")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "employee_id": self.employee_id,
            "employee_name": self.employee.full_name if self.employee else None,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "subject": self.subject,
            "training_date": self.training_date.isoformat() if self.training_date else None,
            "duration": self.duration,
            "provider": self.provider,
            "certificate_ref": self.certificate_ref,
            "supporting_file_id": self.supporting_file_id,
            "supporting_filename": self.supporting_file.filename if self.supporting_file else None,
            "verification_status": self.verification_status,
        }


class AppraisalRecord(db.Model):
    __tablename__ = "appraisal_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    appraisal_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    appraisal_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    evaluation_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    rating: Mapped[str | None] = mapped_column(String(60), nullable=True)
    is_confidential: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    supporting_file_id: Mapped[int | None] = mapped_column(ForeignKey("files.id", ondelete="SET NULL"), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(40), default="Needs Verification", nullable=False)

    employee = relationship("Employee", back_populates="appraisals")
    department = relationship("Department")
    supporting_file = relationship("FileRecord")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "employee_id": self.employee_id,
            "employee_name": self.employee.full_name if self.employee else None,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "appraisal_year": self.appraisal_year,
            "appraisal_date": self.appraisal_date.isoformat() if self.appraisal_date else None,
            "evaluation_summary": self.evaluation_summary,
            "rating": self.rating,
            "is_confidential": self.is_confidential,
            "supporting_file_id": self.supporting_file_id,
            "supporting_filename": self.supporting_file.filename if self.supporting_file else None,
            "verification_status": self.verification_status,
        }
