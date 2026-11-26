# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""Centralized Data-Derived Access Scope & Financial Confidentiality Engine.

Derives authorization scope directly from organizational data without a manual
"Manager" role:
- scope(user) -> {"self", "team", "tenant"}
  * "self": Own records only (Employee with 0 direct reports).
  * "team": Own records + direct reports via Employee.manager_id / EmployeeBranchAssignment.manager_id
            (optional recursive indirect reports when tenant setting `recursive_team_scope` is enabled; default OFF).
  * "tenant": Company-wide operational access (Super Admin, Company Admin, IT Manager, IT Technician, Auditor).

Financial & Cost fields are governed by an explicit separate permission (`can_view_costs`),
never granted merely by operational scope (`self`, `team`, or `IT Technician`).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, Iterable, List, Literal, Optional, Set

from fastapi import HTTPException, status
from sqlalchemy import false, or_, select
from sqlalchemy.orm import Query, Session

from app.core.rbac import (
    Action,
    GRANULAR_ROLE_PERMISSIONS,
    GranularPermission,
    Module,
    ROLE_PERMISSION_MATRIX,
    get_user_effective_roles,
)
from app.models.asset import AssetCustody, TechnicalAsset
from app.models.audit import AuditLog
from app.models.enterprise import EmployeeBranchAssignment
from app.models.integration import IntegrationConfig
from app.models.subscription import EmployeeSubscription, ThirdPartySubscription
from app.models.task import Task, TaskParticipant
from app.models.ticket import HelpDeskTicket, TicketApproval
from app.models.user import Employee, User
from app.models.work_management import TaskWatcher, TicketWatcher

ScopeLevel = Literal["self", "team", "tenant"]

TENANT_SCOPE_ROLES: FrozenSet[str] = frozenset(
    {"Super Admin", "Company Admin", "IT Manager", "IT Technician", "Auditor"}
)

COST_PRIVILEGED_ROLES: FrozenSet[str] = frozenset(
    {"Super Admin", "Company Admin", "IT Manager", "Auditor"}
)

ADMIN_MUTATION_ROLES: FrozenSet[str] = frozenset(
    {"Super Admin", "Company Admin", "IT Manager"}
)

IT_STAFF_ROLES: FrozenSet[str] = frozenset(
    {"Super Admin", "Company Admin", "IT Manager", "IT Technician"}
)


@dataclass(frozen=True)
class ScopeContext:
    """Immutable per-request authorization and data-visibility context."""

    user_id: uuid.UUID
    employee_id: Optional[uuid.UUID]
    company_id: uuid.UUID
    is_superadmin: bool
    level: ScopeLevel
    effective_roles: FrozenSet[str]
    team_employee_ids: FrozenSet[uuid.UUID]
    team_user_ids: FrozenSet[uuid.UUID]
    visible_employee_ids: FrozenSet[uuid.UUID]
    visible_user_ids: FrozenSet[uuid.UUID]
    can_view_costs: bool
    recursive_team_enabled: bool

    @property
    def is_tenant_scope(self) -> bool:
        return self.level == "tenant"

    @property
    def is_team_scope(self) -> bool:
        return self.level == "team"

    @property
    def is_self_scope(self) -> bool:
        return self.level == "self"

    @property
    def is_manager(self) -> bool:
        """True if user has direct reports (team scope) or holds a tenant management role."""
        return len(self.team_employee_ids) > 0 or bool(self.effective_roles & ADMIN_MUTATION_ROLES) or self.is_superadmin

    @property
    def is_it_staff(self) -> bool:
        return self.is_superadmin or bool(self.effective_roles & IT_STAFF_ROLES)


def is_recursive_team_scope_enabled(db: Session, company_id: uuid.UUID) -> bool:
    """Check optional tenant setting `recursive_team_scope` (default OFF / False)."""
    cfg = (
        db.query(IntegrationConfig)
        .filter(
            IntegrationConfig.company_id == company_id,
            IntegrationConfig.service_name == "access_scope",
            IntegrationConfig.is_enabled == True,  # noqa: E712
        )
        .first()
    )
    if cfg and isinstance(cfg.config_data, dict):
        return bool(cfg.config_data.get("recursive_team_scope", False))
    return False


def resolve_team_employee_ids(
    db: Session,
    company_id: uuid.UUID,
    manager_employee_id: Optional[uuid.UUID],
    *,
    recursive: bool = False,
    max_depth: int = 10,
) -> FrozenSet[uuid.UUID]:
    """Return active direct reports (and optionally indirect reports) for `manager_employee_id` within `company_id`."""
    if not manager_employee_id:
        return frozenset()

    visited: Set[uuid.UUID] = set()
    frontier: Set[uuid.UUID] = {manager_employee_id}
    depth = 0

    while frontier and depth < (max_depth if recursive else 1):
        depth += 1
        direct_rows = (
            db.query(Employee.id)
            .filter(
                Employee.company_id == company_id,
                Employee.manager_id.in_(frontier),
                Employee.is_deleted == False,  # noqa: E712
                Employee.employment_status.notin_(["Archived", "Terminated", "Resigned", "Inactive"]),
            )
            .all()
        )
        pos_rows = (
            db.query(EmployeeBranchAssignment.employee_id)
            .join(Employee, Employee.id == EmployeeBranchAssignment.employee_id)
            .filter(
                EmployeeBranchAssignment.company_id == company_id,
                EmployeeBranchAssignment.manager_id.in_(frontier),
                EmployeeBranchAssignment.status == "Active",
                Employee.company_id == company_id,
                Employee.is_deleted == False,  # noqa: E712
                Employee.employment_status.notin_(["Archived", "Terminated", "Resigned", "Inactive"]),
            )
            .all()
        )
        discovered = {r[0] for r in direct_rows if r[0]} | {r[0] for r in pos_rows if r[0]}
        discovered.discard(manager_employee_id)
        new_ids = discovered - visited
        visited.update(new_ids)
        if not recursive:
            break
        frontier = new_ids

    return frozenset(visited)


def resolve_scope_context(
    db: Session,
    current_user: User,
    company_id: uuid.UUID,
) -> ScopeContext:
    """Resolve the authoritative server-side `ScopeContext` for `current_user` in `company_id`."""
    roles = frozenset(get_user_effective_roles(current_user, company_id, db))
    is_super = bool(current_user.is_superadmin)

    # Resolve current user's effective employee_id within `company_id`
    emp_id: Optional[uuid.UUID] = current_user.employee_id
    if emp_id:
        emp_obj = db.query(Employee).filter(Employee.id == emp_id).first()
        if emp_obj and emp_obj.company_id != company_id:
            # Multi-company person: check if a companion Employee shares person_id in target company_id
            if emp_obj.person_id:
                companion = (
                    db.query(Employee)
                    .filter(
                        Employee.company_id == company_id,
                        Employee.person_id == emp_obj.person_id,
                        Employee.is_deleted == False,  # noqa: E712
                    )
                    .first()
                )
                emp_id = companion.id if companion else None
            else:
                emp_id = None

    recursive_enabled = is_recursive_team_scope_enabled(db, company_id)
    team_emp_ids = resolve_team_employee_ids(
        db,
        company_id,
        emp_id,
        recursive=recursive_enabled,
    )

    team_u_ids: FrozenSet[uuid.UUID] = frozenset()
    if team_emp_ids:
        u_rows = (
            db.query(User.id)
            .filter(
                User.employee_id.in_(team_emp_ids),
                User.is_deleted == False,  # noqa: E712
            )
            .all()
        )
        team_u_ids = frozenset(r[0] for r in u_rows if r[0])

    if is_super or bool(roles & TENANT_SCOPE_ROLES):
        level: ScopeLevel = "tenant"
    elif len(team_emp_ids) > 0:
        level = "team"
    else:
        level = "self"

    self_emp_set = frozenset({emp_id}) if emp_id else frozenset()
    visible_emp_ids = self_emp_set | team_emp_ids
    visible_u_ids = frozenset({current_user.id}) | team_u_ids

    # Explicit cost permission check — NEVER granted by scope alone, strictly evaluated on active company roles
    can_costs = is_super or any(
        (r in COST_PRIVILEGED_ROLES)
        or (GranularPermission.FINANCE_VIEW_COSTS in GRANULAR_ROLE_PERMISSIONS.get(r, set()))
        or (Action.VIEW_COSTS in ROLE_PERMISSION_MATRIX.get(r, {}).get(Module.SUBSCRIPTIONS, set()))
        for r in roles
    )

    return ScopeContext(
        user_id=current_user.id,
        employee_id=emp_id,
        company_id=company_id,
        is_superadmin=is_super,
        level=level,
        effective_roles=roles,
        team_employee_ids=team_emp_ids,
        team_user_ids=team_u_ids,
        visible_employee_ids=visible_emp_ids,
        visible_user_ids=visible_u_ids,
        can_view_costs=can_costs,
        recursive_team_enabled=recursive_enabled,
    )


def apply_scope_filter(
    query: Query,
    model: Any,
    ctx: ScopeContext,
) -> Query:
    """Centralized SQLAlchemy query filter used by EVERY list/summary endpoint.

    Enforces tenant isolation AND `{self, team, tenant}` record visibility.
    """
    # Always enforce tenant company_id filter if the model has company_id
    if hasattr(model, "company_id"):
        query = query.filter(model.company_id == ctx.company_id)

    if ctx.level == "tenant":
        return query

    # Below here: ctx.level is "self" or "team"
    if model is TechnicalAsset:
        if not ctx.visible_employee_ids:
            return query.filter(false())
        return query.filter(TechnicalAsset.assigned_employee_id.in_(ctx.visible_employee_ids))

    if model is AssetCustody:
        if not ctx.visible_employee_ids:
            return query.filter(false())
        return query.filter(AssetCustody.employee_id.in_(ctx.visible_employee_ids))

    if model is ThirdPartySubscription:
        if not ctx.visible_employee_ids:
            return query.filter(false())
        seat_subq = (
            select(EmployeeSubscription.subscription_id)
            .where(
                EmployeeSubscription.company_id == ctx.company_id,
                EmployeeSubscription.employee_id.in_(ctx.visible_employee_ids),
                EmployeeSubscription.status == "Active",
            )
        )
        return query.filter(
            or_(
                ThirdPartySubscription.assigned_owner_id.in_(ctx.visible_employee_ids),
                ThirdPartySubscription.id.in_(seat_subq),
            )
        )

    if model is HelpDeskTicket:
        conds = [
            HelpDeskTicket.assigned_technician_id.in_(ctx.visible_user_ids),
            HelpDeskTicket.id.in_(
                select(TicketWatcher.ticket_id).where(
                    TicketWatcher.company_id == ctx.company_id,
                    TicketWatcher.user_id == ctx.user_id,
                )
            ),
            HelpDeskTicket.id.in_(
                select(TicketApproval.ticket_id).where(
                    TicketApproval.company_id == ctx.company_id,
                    TicketApproval.assigned_approver_id == ctx.user_id,
                )
            ),
        ]
        if ctx.visible_employee_ids:
            conds.append(HelpDeskTicket.requester_id.in_(ctx.visible_employee_ids))
        return query.filter(or_(*conds))

    if model is Task:
        conds = [
            Task.assignee_id.in_(ctx.visible_user_ids),
            Task.assigned_by_id == ctx.user_id,
            Task.reviewer_id == ctx.user_id,
            Task.id.in_(
                select(TaskWatcher.task_id).where(
                    TaskWatcher.company_id == ctx.company_id,
                    TaskWatcher.user_id == ctx.user_id,
                )
            ),
        ]
        if ctx.visible_employee_ids:
            conds.append(Task.assigned_to_id.in_(ctx.visible_employee_ids))
            conds.append(
                Task.id.in_(
                    select(TaskParticipant.task_id).where(
                        TaskParticipant.employee_id.in_(ctx.visible_employee_ids),
                        TaskParticipant.status == "active",
                    )
                )
            )
        return query.filter(or_(*conds))

    if model is Employee:
        if not ctx.visible_employee_ids:
            return query.filter(false())
        return query.filter(Employee.id.in_(ctx.visible_employee_ids))

    if model is AuditLog:
        return query.filter(AuditLog.user_id.in_(ctx.visible_user_ids))

    return query


def is_record_in_scope(
    db: Session,
    record: Any,
    ctx: ScopeContext,
) -> bool:
    """Return True if `record` is within `ctx`'s company and `{self, team, tenant}` visibility scope."""
    if record is None:
        return False

    rec_cid = getattr(record, "company_id", None)
    if rec_cid is not None and rec_cid != ctx.company_id and not ctx.is_superadmin:
        return False

    if ctx.level == "tenant":
        return True

    if isinstance(record, TechnicalAsset):
        return bool(record.assigned_employee_id and record.assigned_employee_id in ctx.visible_employee_ids)

    if isinstance(record, AssetCustody):
        return bool(record.employee_id and record.employee_id in ctx.visible_employee_ids)

    if isinstance(record, ThirdPartySubscription):
        if record.assigned_owner_id and record.assigned_owner_id in ctx.visible_employee_ids:
            return True
        if not ctx.visible_employee_ids:
            return False
        has_seat = (
            db.query(EmployeeSubscription.id)
            .filter(
                EmployeeSubscription.subscription_id == record.id,
                EmployeeSubscription.employee_id.in_(ctx.visible_employee_ids),
                EmployeeSubscription.status == "Active",
            )
            .first()
            is not None
        )
        return has_seat

    if isinstance(record, HelpDeskTicket):
        if record.requester_id and record.requester_id in ctx.visible_employee_ids:
            return True
        if record.assigned_technician_id and record.assigned_technician_id in ctx.visible_user_ids:
            return True
        is_watcher = (
            db.query(TicketWatcher.id)
            .filter(TicketWatcher.ticket_id == record.id, TicketWatcher.user_id == ctx.user_id)
            .first()
            is not None
        )
        if is_watcher:
            return True
        is_approver = (
            db.query(TicketApproval.id)
            .filter(TicketApproval.ticket_id == record.id, TicketApproval.assigned_approver_id == ctx.user_id)
            .first()
            is not None
        )
        return is_approver

    if isinstance(record, Task):
        if record.assigned_to_id and record.assigned_to_id in ctx.visible_employee_ids:
            return True
        if record.assignee_id and record.assignee_id in ctx.visible_user_ids:
            return True
        if record.assigned_by_id == ctx.user_id or record.reviewer_id == ctx.user_id:
            return True
        if ctx.visible_employee_ids:
            is_part = (
                db.query(TaskParticipant.id)
                .filter(
                    TaskParticipant.task_id == record.id,
                    TaskParticipant.employee_id.in_(ctx.visible_employee_ids),
                    TaskParticipant.status == "active",
                )
                .first()
                is not None
            )
            if is_part:
                return True
        is_watcher = (
            db.query(TaskWatcher.id)
            .filter(TaskWatcher.task_id == record.id, TaskWatcher.user_id == ctx.user_id)
            .first()
            is not None
        )
        return is_watcher

    if isinstance(record, Employee):
        return record.id in ctx.visible_employee_ids

    return False


def assert_record_scope(
    db: Session,
    record: Any,
    ctx: ScopeContext,
    detail: str = "ليس لديك صلاحية الوصول إلى هذا السجل",
) -> None:
    """Enforce server-side IDOR protection on single-record lookups and mutations."""
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="السجل غير موجود")

    rec_cid = getattr(record, "company_id", None)
    if rec_cid is not None and rec_cid != ctx.company_id and not ctx.is_superadmin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)

    if not is_record_in_scope(db, record, ctx):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def assert_can_assign_to_employee(
    ctx: ScopeContext,
    target_employee_id: Optional[uuid.UUID],
    target_user_id: Optional[uuid.UUID] = None,
) -> None:
    """Verify whether `ctx` is allowed to assign a task to `target_employee_id` / `target_user_id`.

    - `tenant` IT staff / admins: may assign to any valid employee in the company.
    - `team` (data-derived Manager): may assign ONLY to direct reports (`team_employee_ids`) or self.
    - `self` (regular Employee): may ONLY create a personal task for themselves (`employee_id` / `user_id`).
    """
    if ctx.is_it_staff:
        return

    if ctx.level == "team":
        if target_employee_id and target_employee_id not in ctx.visible_employee_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="يمكنك إسناد المهام لأعضاء فريقك المباشرين فقط",
            )
        if target_user_id and target_user_id not in ctx.visible_user_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="يمكنك إسناد المهام لأعضاء فريقك المباشرين فقط",
            )
        return

    # Self scope: can only assign to themselves (or leave unassigned for personal task)
    if target_employee_id and target_employee_id != ctx.employee_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ليس لديك صلاحية إسناد مهام لموظفين آخرين",
        )
    if target_user_id and target_user_id != ctx.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ليس لديك صلاحية إسناد مهام لموظفين آخرين",
        )


def sanitize_subscription_dict(data: Dict[str, Any], ctx: ScopeContext) -> Dict[str, Any]:
    """Strip financial and billing fields from a subscription dictionary when `ctx.can_view_costs` is False."""
    if ctx.can_view_costs:
        return data
    sanitized = dict(data)
    sanitized["price"] = None
    sanitized["currency"] = None
    sanitized["payment_responsible_id"] = None
    sanitized["payment_responsible_name"] = None
    sanitized["account_email"] = None
    return sanitized


def sanitize_subscription_summary_dict(data: Dict[str, Any], ctx: ScopeContext) -> Dict[str, Any]:
    """Strip company-wide cost totals from `/subscriptions/summary` when `ctx.can_view_costs` is False."""
    if ctx.can_view_costs:
        return data
    sanitized = dict(data)
    sanitized["total_monthly_cost"] = None
    sanitized["total_annual_cost"] = None
    sanitized["currency"] = None
    return sanitized


def assert_task_file_scope(
    db: Session,
    clean_filename: str,
    ctx: ScopeContext,
    *,
    is_voice: bool = False,
) -> None:
    """Verify that a task attachment or voice file belongs to a task in `ctx` scope (or is an unattached draft)."""
    if ctx.is_tenant_scope:
        return

    if is_voice:
        matched_tasks = (
            db.query(Task)
            .filter(
                Task.company_id == ctx.company_id,
                Task.voice_note_url.like(f"%{clean_filename}%"),
            )
            .all()
        )
    else:
        # Check tasks in active company whose JSON attachments reference clean_filename
        candidate_tasks = (
            db.query(Task)
            .filter(Task.company_id == ctx.company_id, Task.attachments.isnot(None))
            .all()
        )
        matched_tasks = [
            t for t in candidate_tasks
            if clean_filename in str(t.attachments or "")
        ]

    if not matched_tasks:
        # Newly uploaded file not yet bound to a task record in DB
        return

    if not any(is_record_in_scope(db, t, ctx) for t in matched_tasks):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ليس لديك صلاحية الوصول لهذا المرفق",
        )


def assert_ticket_voice_scope(
    db: Session,
    clean_filename: str,
    ctx: ScopeContext,
) -> None:
    """Verify that a ticket voice recording belongs to a ticket within `ctx` scope."""
    if ctx.is_tenant_scope:
        return

    matched_tickets = (
        db.query(HelpDeskTicket)
        .filter(
            HelpDeskTicket.company_id == ctx.company_id,
            HelpDeskTicket.voice_note_url.like(f"%{clean_filename}%"),
        )
        .all()
    )
    if not matched_tickets:
        return

    if not any(is_record_in_scope(db, t, ctx) for t in matched_tickets):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ليس لديك صلاحية الوصول لهذا التسجيل الصوتي",
        )

