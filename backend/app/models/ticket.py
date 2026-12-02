# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""IT Help Desk Ticket models."""

import uuid
from datetime import datetime
from typing import Optional, List, Any

from sqlalchemy import (
    String,
    Boolean,
    Text,
    DateTime,
    Integer,
    ForeignKey,
    UniqueConstraint,
    Index,
    JSON,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class HelpDeskTicket(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "helpdesk_tickets"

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
    ticket_number: Mapped[str] = mapped_column(String(50), nullable=False)
    issue_title: Mapped[str] = mapped_column(String(255), nullable=False)
    issue_description: Mapped[str] = mapped_column(Text, nullable=False)

    requester_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_technician_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    priority: Mapped[str] = mapped_column(String(50), default="Medium", nullable=False)  # Low, Medium, High, Urgent / Critical
    status: Mapped[str] = mapped_column(String(50), default="Open", nullable=False)  # Open, Assigned, In Progress, Waiting for User, Resolved, Closed, Cancelled
    category: Mapped[str] = mapped_column(String(100), default="Hardware", nullable=False)  # Hardware, Software, Network, Internet, Email, Access / Account, Server, Other

    # ITIL 4 / ISO 20000 Enhancements
    ticket_type: Mapped[str] = mapped_column(
        String(50), default="Incident", nullable=False
    )  # Incident, ServiceRequest, AssetRequest
    tier: Mapped[str] = mapped_column(String(20), default="L1", nullable=False)  # L1, L2, L3
    sla_target_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sla_paused_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sla_paused_total_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sla_status: Mapped[str] = mapped_column(
        String(50), default="Within_SLA", nullable=False
    )  # Within_SLA, At_Risk, Breached
    voice_note_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    reopened_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    problem_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("problem_records.id", ondelete="SET NULL"),
        nullable=True,
    )

    related_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("technical_assets.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Enterprise Service Desk Extensions
    catalog_item_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("service_catalog_items.id", ondelete="SET NULL"),
        nullable=True,
    )
    custom_fields_data: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    current_approval_stage: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    approval_status: Mapped[str] = mapped_column(String(50), default="None", nullable=False)  # None, Pending, Approved, Rejected
    first_response_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    escalated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Rule-Driven Assignment, SLA Policy & Merge Extensions
    team_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("teams.id", ondelete="SET NULL"),
        nullable=True,
    )
    category_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ticket_categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    sla_policy_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sla_policies.id", ondelete="SET NULL"),
        nullable=True,
    )
    first_response_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    resolution_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sla_state: Mapped[str] = mapped_column(
        String(20), default="ok", nullable=False
    )  # ok, at_risk, breached, paused
    merged_into_ticket_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("helpdesk_tickets.id", ondelete="SET NULL"),
        nullable=True,
    )
    require_tasks_done_to_close: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Policy IT-SD-POL-001 (Request Intake & Ticket Registration)
    source_channel: Mapped[str] = mapped_column(String(50), default="Portal", nullable=False)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
    )
    related_service: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    previous_ticket_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("helpdesk_tickets.id", ondelete="SET NULL"),
        nullable=True,
    )
    requester_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_emergency: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    emergency_justification: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pre_ticket_actions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_security_restricted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    intake_disposition: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # Normal, Duplicate, NonIT, Incomplete
    disposition_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    attachments: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)

    # Relationships
    company: Mapped["Company"] = relationship("Company", foreign_keys=[company_id])
    branch: Mapped[Optional["Branch"]] = relationship("Branch", foreign_keys=[branch_id])
    requester: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[requester_id])
    assigned_technician: Mapped[Optional["User"]] = relationship("User", foreign_keys=[assigned_technician_id])
    related_asset: Mapped[Optional["TechnicalAsset"]] = relationship("TechnicalAsset", foreign_keys=[related_asset_id])
    problem_record: Mapped[Optional["ProblemRecord"]] = relationship("ProblemRecord", foreign_keys=[problem_id])
    catalog_item: Mapped[Optional["ServiceCatalogItem"]] = relationship("ServiceCatalogItem", foreign_keys=[catalog_item_id])
    team: Mapped[Optional["Team"]] = relationship("Team", foreign_keys=[team_id])
    category_record: Mapped[Optional["TicketCategory"]] = relationship("TicketCategory", foreign_keys=[category_id])
    sla_policy: Mapped[Optional["SlaPolicy"]] = relationship("SlaPolicy", foreign_keys=[sla_policy_id])
    merged_into_ticket: Mapped[Optional["HelpDeskTicket"]] = relationship(
        "HelpDeskTicket", remote_side="[HelpDeskTicket.id]", foreign_keys=[merged_into_ticket_id]
    )
    comments: Mapped[List["TicketComment"]] = relationship(
        "TicketComment", back_populates="ticket", cascade="all, delete-orphan"
    )
    events: Mapped[List["TicketEvent"]] = relationship(
        "TicketEvent", back_populates="ticket", cascade="all, delete-orphan"
    )
    watchers: Mapped[List["TicketWatcher"]] = relationship(
        "TicketWatcher", back_populates="ticket", cascade="all, delete-orphan"
    )
    approvals: Mapped[List["TicketApproval"]] = relationship(
        "TicketApproval", back_populates="ticket", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("company_id", "ticket_number", name="uq_company_ticket_number"),
        Index("ix_helpdesk_tickets_company_id", "company_id"),
        Index("ix_helpdesk_tickets_status", "status"),
        Index("ix_helpdesk_tickets_priority", "priority"),
        Index("ix_helpdesk_tickets_category", "category"),
        Index("ix_helpdesk_tickets_ticket_type", "ticket_type"),
        Index("ix_helpdesk_tickets_tier", "tier"),
        Index("ix_helpdesk_tickets_assigned_tech", "assigned_technician_id"),
        Index("ix_helpdesk_tickets_company_status", "company_id", "status"),
        Index("ix_helpdesk_tickets_company_assignee", "company_id", "assigned_technician_id"),
        Index("ix_helpdesk_tickets_company_team", "company_id", "team_id"),
        Index("ix_helpdesk_tickets_company_sla_state", "company_id", "sla_state"),
        Index("ix_helpdesk_tickets_sla_policy_id", "sla_policy_id"),
        Index("ix_helpdesk_tickets_category_id", "category_id"),
    )


class TicketComment(UUIDMixin, Base):
    __tablename__ = "ticket_comments"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("helpdesk_tickets.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Important: Separate internal technician notes from requester-visible comments
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    ticket: Mapped["HelpDeskTicket"] = relationship("HelpDeskTicket", back_populates="comments")
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])

    __table_args__ = (
        Index("ix_ticket_comments_ticket_id", "ticket_id"),
    )


class ProblemRecord(UUIDMixin, TimestampMixin, Base):
    """ITIL Problem Management record for investigating root causes of recurring incidents."""

    __tablename__ = "problem_records"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    root_cause: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    workaround: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(50), default="Open", nullable=False
    )  # Open, Under_Investigation, Workaround_Found, Resolved, Closed
    assigned_to_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    company: Mapped["Company"] = relationship("Company", foreign_keys=[company_id])
    assigned_to: Mapped[Optional["User"]] = relationship("User", foreign_keys=[assigned_to_id])
    tickets: Mapped[List["HelpDeskTicket"]] = relationship("HelpDeskTicket", back_populates="problem_record")

    __table_args__ = (
        Index("ix_problem_records_company_id", "company_id"),
        Index("ix_problem_records_status", "status"),
    )


class KnowledgeArticle(UUIDMixin, TimestampMixin, Base):
    """Verified operational knowledge base article for fast deterministic problem resolution."""

    __tablename__ = "knowledge_articles"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), default="General", nullable=False)
    symptom: Mapped[str] = mapped_column(Text, nullable=False)
    diagnostic_steps: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolution: Mapped[str] = mapped_column(Text, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    author_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    company: Mapped["Company"] = relationship("Company", foreign_keys=[company_id])
    author: Mapped[Optional["User"]] = relationship("User", foreign_keys=[author_id])
    approved_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[approved_by_id])

    __table_args__ = (
        Index("ix_knowledge_articles_company_id", "company_id"),
        Index("ix_knowledge_articles_category", "category"),
        Index("ix_knowledge_articles_published", "is_published"),
    )


class ServiceCatalogItem(UUIDMixin, TimestampMixin, Base):
    """Configurable Service Catalog offering with schema-driven adaptive form definition."""

    __tablename__ = "service_catalog_items"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(255), nullable=False)
    name_en: Mapped[str] = mapped_column(String(255), nullable=False)
    description_ar: Mapped[str] = mapped_column(Text, nullable=False)
    description_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    icon: Mapped[str] = mapped_column(String(100), default="Laptop", nullable=False)
    default_priority: Mapped[str] = mapped_column(String(50), default="Medium", nullable=False)
    estimated_duration_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approval_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    dynamic_form_schema: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    workflow_template: Mapped[Optional[str]] = mapped_column(String(100), default="Standard_Incident", nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    company: Mapped["Company"] = relationship("Company", foreign_keys=[company_id])
    tickets: Mapped[List["HelpDeskTicket"]] = relationship("HelpDeskTicket", back_populates="catalog_item")

    __table_args__ = (
        Index("ix_service_catalog_items_company_id", "company_id"),
        Index("ix_service_catalog_items_category", "category"),
        Index("ix_service_catalog_items_active", "is_active"),
    )


class TicketApproval(UUIDMixin, TimestampMixin, Base):
    """Multi-stage management approval stage for enterprise service requests."""

    __tablename__ = "ticket_approvals"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("helpdesk_tickets.id", ondelete="CASCADE"),
        nullable=False,
    )
    approval_stage: Mapped[str] = mapped_column(String(100), nullable=False)  # Manager, IT_Security, Finance
    stage_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    assigned_approver_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(50), default="Pending", nullable=False
    )  # Pending, Approved, Rejected, Escalated, Skipped
    decision_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    decided_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    company: Mapped["Company"] = relationship("Company", foreign_keys=[company_id])
    ticket: Mapped["HelpDeskTicket"] = relationship("HelpDeskTicket", back_populates="approvals")
    assigned_approver: Mapped[Optional["User"]] = relationship("User", foreign_keys=[assigned_approver_id])
    decided_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[decided_by_id])

    __table_args__ = (
        Index("ix_ticket_approvals_ticket_id", "ticket_id"),
        Index("ix_ticket_approvals_status", "status"),
        Index("ix_ticket_approvals_approver", "assigned_approver_id"),
    )


class ServiceWorkflow(UUIDMixin, TimestampMixin, Base):
    """Declarative workflow definition for IT Service Desk state machines & BPMN routing."""

    __tablename__ = "service_workflows"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    workflow_key: Mapped[str] = mapped_column(String(100), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(255), nullable=False)
    name_en: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Published", nullable=False)  # Draft, Published, Archived
    nodes_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    transitions_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    company: Mapped["Company"] = relationship("Company", foreign_keys=[company_id])
    created_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by_id])

    __table_args__ = (
        UniqueConstraint("company_id", "workflow_key", "version", name="uq_company_workflow_version"),
        Index("ix_service_workflows_company_id", "company_id"),
        Index("ix_service_workflows_key", "workflow_key"),
    )


class SlaPolicy(UUIDMixin, TimestampMixin, Base):
    """Configurable Service Level Agreement (SLA) policy with business hours & thresholds."""

    __tablename__ = "sla_policies"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    priority: Mapped[str] = mapped_column(String(50), nullable=False)  # Critical, Urgent, High, Medium, Low
    first_response_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    resolution_minutes: Mapped[int] = mapped_column(Integer, default=1440, nullable=False)
    escalation_notify_minutes: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    business_hours_only: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    business_hours: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    escalate_on_breach: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    bump_priority_on_breach: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    company: Mapped["Company"] = relationship("Company", foreign_keys=[company_id])

    __table_args__ = (
        Index("ix_sla_policies_company_id", "company_id"),
        Index("ix_sla_policies_priority", "priority"),
    )
