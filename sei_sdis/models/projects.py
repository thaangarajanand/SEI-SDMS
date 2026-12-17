"""Project management and NPD intelligence models."""
from __future__ import annotations

from datetime import date, datetime
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sei_sdis.extensions import db
from sei_sdis.models.core import utcnow

PROJECT_STATUSES = [
    "Not Started",
    "Planning",
    "In Progress",
    "Under Review",
    "On Hold",
    "Delayed",
    "Completed",
    "Cancelled",
]


class Project(db.Model):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), nullable=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    owner_name: Mapped[str | None] = mapped_column(String(140), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(80), default="Engineering", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Planning", nullable=False, index=True)
    progress_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    customer = relationship("Customer", back_populates="projects")
    department = relationship("Department", back_populates="projects")
    milestones = relationship("ProjectMilestone", back_populates="project", cascade="all, delete-orphan")
    status_history = relationship("ProjectStatusHistory", back_populates="project", cascade="all, delete-orphan")
    document_links = relationship("ProjectDocumentLink", back_populates="project", cascade="all, delete-orphan")

    def recalculate_progress(self) -> float:
        """Compute progress solely from verified milestones."""
        if not self.milestones:
            return self.progress_percent
        verified_done = sum(1 for m in self.milestones if m.is_completed and m.is_verified)
        self.progress_percent = round((verified_done / len(self.milestones)) * 100.0, 1)
        return self.progress_percent

    def is_overdue(self, ref_date: date | None = None) -> bool:
        check_date = ref_date or date.today()
        if self.status in {"Completed", "Cancelled"}:
            return False
        if self.expected_completion_date and self.expected_completion_date < check_date:
            return True
        return self.status == "Delayed"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_code": self.project_code,
            "name": self.name,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "owner_name": self.owner_name,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "expected_completion_date": (
                self.expected_completion_date.isoformat() if self.expected_completion_date else None
            ),
            "actual_completion_date": (
                self.actual_completion_date.isoformat() if self.actual_completion_date else None
            ),
            "description": self.description,
            "category": self.category,
            "status": self.status,
            "progress_percent": self.progress_percent,
            "is_verified": self.is_verified,
            "is_overdue": self.is_overdue(),
            "document_count": len(self.document_links),
            "milestone_count": len(self.milestones),
        }


class ProjectMilestone(db.Model):
    __tablename__ = "project_milestones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    project = relationship("Project", back_populates="milestones")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "title": self.title,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "completed_date": self.completed_date.isoformat() if self.completed_date else None,
            "is_completed": self.is_completed,
            "is_verified": self.is_verified,
            "notes": self.notes,
        }


class ProjectStatusHistory(db.Model):
    __tablename__ = "project_status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    old_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    changed_by: Mapped[str] = mapped_column(String(80), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("Project", back_populates="status_history")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "old_status": self.old_status,
            "new_status": self.new_status,
            "changed_by": self.changed_by,
            "reason": self.reason,
            "changed_at": self.changed_at.isoformat() if self.changed_at else None,
        }


class ProjectDocumentLink(db.Model):
    __tablename__ = "project_document_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), nullable=False)
    link_type: Mapped[str] = mapped_column(String(40), default="related", nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    linked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("Project", back_populates="document_links")
    file = relationship("FileRecord")


class NPDProduct(db.Model):
    __tablename__ = "npd_products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    product_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), nullable=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"), nullable=True)
    development_stage: Mapped[str] = mapped_column(String(60), default="Concept", nullable=False)
    specifications: Mapped[str | None] = mapped_column(Text, nullable=True)
    revision: Mapped[str] = mapped_column(String(32), default="Rev 0", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer = relationship("Customer")
    project = relationship("Project")
    document_links = relationship("NPDDocumentLink", back_populates="npd_product", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "product_code": self.product_code,
            "product_name": self.product_name,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "project_id": self.project_id,
            "project_name": self.project.name if self.project else None,
            "development_stage": self.development_stage,
            "specifications": self.specifications,
            "revision": self.revision,
            "document_count": len(self.document_links),
        }


class NPDDocumentLink(db.Model):
    __tablename__ = "npd_document_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    npd_product_id: Mapped[int] = mapped_column(ForeignKey("npd_products.id", ondelete="CASCADE"), nullable=False)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), nullable=False)
    artifact_type: Mapped[str] = mapped_column(String(60), default="Specification", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    linked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    npd_product = relationship("NPDProduct", back_populates="document_links")
    file = relationship("FileRecord")
