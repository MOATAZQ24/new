# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""Task Management models."""

import uuid
from datetime import datetime, date
from typing import Optional, List, Any

from sqlalchemy import (
    String,
    Text,
    Date,
    DateTime,
    Boolean,
    Integer,
    ForeignKey,
    Index,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Task(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "tasks"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    branch_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("branches.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    assigned_to_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    priority: Mapped[str] = mapped_column(String(50), default="Medium", nullable=False)  # Low, Medium, High, Urgent
    status: Mapped[str] = mapped_column(String(50), default="Assigned", nullable=False)  # Draft, Assigned, Accepted, In Progress, Blocked, Waiting for Response, Submitted for Review, Rework Required, Completed, Cancelled

    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    submitted_for_review_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Blocker tracking
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    blocker_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    blocked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    unblocked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Review & Rework
    reviewer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    requires_review: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rework_reason_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # incomplete, incorrect_result, non_compliant, missing_evidence
    rework_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pending_change_request: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    on_hold_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    on_hold_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    related_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("technical_assets.id", ondelete="SET NULL"),
        nullable=True,
    )
    related_ticket_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("helpdesk_tickets.id", ondelete="SET NULL"),
        nullable=True,
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
    )

    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    attachments: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)

    # Voice Task Recording
    is_voice_task: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    voice_note_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    voice_note_duration: Mapped[Optional[int]] = mapped_column(Integer, default=0, nullable=True)

    # Deadlines & Escalation
    deadline_type: Mapped[str] = mapped_column(String(50), default="fixed_datetime", nullable=False)  # fixed_datetime, duration
    target_duration_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    deadline_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    escalated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    escalation_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Broadcast & Multi-Assignment
    is_broadcast: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    broadcast_mode: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # individual, shared, announcement
    broadcast_group_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    is_accountable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Rule-Driven Team Assignment, Subtasks & SLA Extensions
    team_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("teams.id", ondelete="SET NULL"),
        nullable=True,
    )
    assignee_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    requester_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    sla_policy_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sla_policies.id", ondelete="SET NULL"),
        nullable=True,
    )
    parent_task_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
    )
    first_response_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    resolution_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sla_state: Mapped[str] = mapped_column(String(20), default="ok", nullable=False)

    # Relationships
    company: Mapped["Company"] = relationship("Company", foreign_keys=[company_id])
    branch: Mapped[Optional["Branch"]] = relationship("Branch", foreign_keys=[branch_id])
    assigned_to: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[assigned_to_id])
    assigned_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[assigned_by_id])
    assignee_user: Mapped[Optional["User"]] = relationship("User", foreign_keys=[assignee_id])
    requester_user: Mapped[Optional["User"]] = relationship("User", foreign_keys=[requester_id])
    reviewer: Mapped[Optional["User"]] = relationship("User", foreign_keys=[reviewer_id])
    team: Mapped[Optional["Team"]] = relationship("Team", foreign_keys=[team_id])
    sla_policy: Mapped[Optional["SlaPolicy"]] = relationship("SlaPolicy", foreign_keys=[sla_policy_id])
    parent_task: Mapped[Optional["Task"]] = relationship(
        "Task", remote_side="[Task.id]", foreign_keys=[parent_task_id], back_populates="subtasks"
    )
    subtasks: Mapped[List["Task"]] = relationship(
        "Task", back_populates="parent_task", foreign_keys="[Task.parent_task_id]"
    )
    related_asset: Mapped[Optional["TechnicalAsset"]] = relationship("TechnicalAsset", foreign_keys=[related_asset_id])
    related_ticket: Mapped[Optional["HelpDeskTicket"]] = relationship("HelpDeskTicket", foreign_keys=[related_ticket_id])
    comments: Mapped[List["TaskComment"]] = relationship(
        "TaskComment", back_populates="task", cascade="all, delete-orphan"
    )
    participants: Mapped[List["TaskParticipant"]] = relationship(
        "TaskParticipant", back_populates="task", cascade="all, delete-orphan"
    )
    checklist_items: Mapped[List["TaskChecklistItem"]] = relationship(
        "TaskChecklistItem", back_populates="task", cascade="all, delete-orphan"
    )
    watchers: Mapped[List["TaskWatcher"]] = relationship(
        "TaskWatcher", back_populates="task", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_tasks_company_id", "company_id"),
        Index("ix_tasks_status", "status"),
        Index("ix_tasks_priority", "priority"),
        Index("ix_tasks_assigned_to", "assigned_to_id"),
        Index("ix_tasks_due_date", "due_date"),
        Index("ix_tasks_deadline_at", "deadline_at"),
        Index("ix_tasks_company_status", "company_id", "status"),
        Index("ix_tasks_company_assignee", "company_id", "assignee_id"),
        Index("ix_tasks_company_team", "company_id", "team_id"),
        Index("ix_tasks_parent_task_id", "parent_task_id"),
        Index("ix_tasks_related_ticket_id", "related_ticket_id"),
    )


class TaskParticipant(UUIDMixin, TimestampMixin, Base):
    """Team members collaborating on a shared task with specific RACI roles."""

    __tablename__ = "task_participants"

    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE"),
        nullable=False,
    )
    role_type: Mapped[str] = mapped_column(
        String(50), default="collaborator", nullable=False
    )  # accountable, collaborator, reviewer, consulted
    status: Mapped[str] = mapped_column(String(50), default="active", nullable=False)

    task: Mapped["Task"] = relationship("Task", back_populates="participants")
    employee: Mapped["Employee"] = relationship("Employee", foreign_keys=[employee_id])

    __table_args__ = (
        UniqueConstraint("task_id", "employee_id", name="uq_task_participant"),
        Index("ix_task_participants_task_id", "task_id"),
        Index("ix_task_participants_employee_id", "employee_id"),
    )


class TaskComment(UUIDMixin, Base):
    __tablename__ = "task_comments"

    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    task: Mapped["Task"] = relationship("Task", back_populates="comments")
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])

    __table_args__ = (
        Index("ix_task_comments_task_id", "task_id"),
    )
