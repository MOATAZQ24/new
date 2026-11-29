# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""Unified Operational Request Center model.

Tracks typed employee and managerial requests (deadline extensions, reassignments,
collaborator/assistance requests, priority conflicts, scope changes, asset/access
requests, administrative appeals, and policy exceptions) with full routing,
Separation-of-Duties decision tracking, and auditability.
"""

import uuid
from datetime import datetime
from typing import Optional, Any

from sqlalchemy import String, Text, DateTime, Integer, ForeignKey, Index, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


REQUEST_TYPES = {
    "deadline_extension": "طلب تمديد موعد",
    "reassignment": "طلب إعادة إسناد",
    "assistance": "طلب مساندة / متعاون",
    "priority_conflict": "بلاغ تعارض أولويات",
    "scope_change": "طلب تغيير نطاق",
    "asset_request": "طلب أصل / استبدال / صيانة",
    "access_request": "طلب صلاحية / وصول",
    "appeal": "طلب مراجعة إدارية / تظلم",
    "policy_exception": "طلب استثناء من سياسة",
}

REQUEST_STATUSES = {
    "Pending",
    "Needs Info",
    "Approved",
    "Rejected",
    "Returned",
    "Escalated",
    "Cancelled",
}


class OperationalRequest(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "operational_requests"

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
    request_number: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    request_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(30), default="Medium", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Pending", nullable=False)

    requester_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    recipient_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    decided_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    target_task_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
    )
    target_ticket_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("helpdesk_tickets.id", ondelete="SET NULL"),
        nullable=True,
    )
    target_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("technical_assets.id", ondelete="SET NULL"),
        nullable=True,
    )

    payload: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    decision_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    escalation_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    requester = relationship("User", foreign_keys=[requester_id])
    recipient = relationship("User", foreign_keys=[recipient_id])
    decided_by = relationship("User", foreign_keys=[decided_by_id])

    __table_args__ = (
        Index("ix_opreq_company_status", "company_id", "status"),
        Index("ix_opreq_requester", "requester_id", "status"),
        Index("ix_opreq_recipient", "recipient_id", "status"),
        Index("ix_opreq_type", "company_id", "request_type"),
    )
