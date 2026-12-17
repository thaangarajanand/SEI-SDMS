"""Classification, customer master, similarity, and approved file-move models."""
from __future__ import annotations

from datetime import date, datetime
from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sei_sdis.extensions import db
from sei_sdis.models.core import utcnow


class Customer(db.Model):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)
    code: Mapped[str | None] = mapped_column(String(40), unique=True, nullable=True)
    industry: Mapped[str | None] = mapped_column(String(120), nullable=True)
    contact_person: Mapped[str | None] = mapped_column(String(120), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    aliases = relationship("CustomerAlias", back_populates="customer", cascade="all, delete-orphan")
    classifications = relationship("DocumentClassification", back_populates="customer")
    projects = relationship("Project", back_populates="customer")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "code": self.code,
            "industry": self.industry,
            "contact_person": self.contact_person,
            "contact_email": self.contact_email,
            "aliases": [a.alias for a in self.aliases],
        }


class CustomerAlias(db.Model):
    __tablename__ = "customer_aliases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    alias: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)

    customer = relationship("Customer", back_populates="aliases")


class DocumentClassification(db.Model):
    __tablename__ = "document_classifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), unique=True, nullable=False)
    scope: Mapped[str] = mapped_column(String(32), default="Needs Verification", nullable=False, index=True)
    document_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    document_year: Mapped[str] = mapped_column(String(20), default="Unknown Year", nullable=False, index=True)
    financial_year: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True, index=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    document_category: Mapped[str] = mapped_column(String(80), default="General", nullable=False, index=True)
    document_type: Mapped[str] = mapped_column(String(80), default="Unclassified", nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(40), default="Needs Verification", nullable=False, index=True)
    classified_by: Mapped[str] = mapped_column(String(40), default="rule_engine", nullable=False)
    verified_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    file = relationship("FileRecord", back_populates="classification")
    department = relationship("Department", back_populates="classifications")
    customer = relationship("Customer", back_populates="classifications")
    employee = relationship("Employee")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "file_id": self.file_id,
            "scope": self.scope,
            "document_date": self.document_date.isoformat() if self.document_date else None,
            "document_year": self.document_year,
            "financial_year": self.financial_year,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "employee_id": self.employee_id,
            "employee_name": self.employee.full_name if self.employee else None,
            "document_category": self.document_category,
            "document_type": self.document_type,
            "confidence": round(self.confidence, 3),
            "verification_status": self.verification_status,
            "classified_by": self.classified_by,
            "verified_by": self.verified_by,
            "rationale": self.rationale,
        }


class SimilarityResult(db.Model):
    __tablename__ = "similarity_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_a_id: Mapped[int] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), nullable=False, index=True)
    file_b_id: Mapped[int] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), nullable=False, index=True)
    match_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # exact_duplicate | similar
    method: Mapped[str] = mapped_column(String(40), nullable=False)  # sha256 | filename | metadata | tfidf | embedding
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    file_a = relationship("FileRecord", foreign_keys=[file_a_id])
    file_b = relationship("FileRecord", foreign_keys=[file_b_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "file_a_id": self.file_a_id,
            "file_b_id": self.file_b_id,
            "file_a_name": self.file_a.filename if self.file_a else None,
            "file_b_name": self.file_b.filename if self.file_b else None,
            "file_a_path": self.file_a.original_path if self.file_a else None,
            "file_b_path": self.file_b.original_path if self.file_b else None,
            "match_type": self.match_type,
            "method": self.method,
            "similarity_percent": round(self.similarity_score * 100, 1),
        }


class FileMoveRequest(db.Model):
    """Preview and administrator approval log for any file organization action."""
    __tablename__ = "file_move_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), nullable=False)
    source_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    proposed_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="Pending Approval", nullable=False)
    requested_by: Mapped[str] = mapped_column(String(80), nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    file = relationship("FileRecord")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "file_id": self.file_id,
            "source_path": self.source_path,
            "proposed_path": self.proposed_path,
            "status": self.status,
            "requested_by": self.requested_by,
            "approved_by": self.approved_by,
            "executed_at": self.executed_at.isoformat() if self.executed_at else None,
            "notes": self.notes,
        }
