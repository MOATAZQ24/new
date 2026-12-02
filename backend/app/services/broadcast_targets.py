# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""Server-side resolution of broadcast / department-wide assignment targets.

A single source of truth for "who receives this assignment": individual employees,
an entire department, an entire branch, or the whole company. Recipients are always
restricted to ACTIVE, non-deleted employees of the target company, so a client can
never inject employees from another tenant.
"""

import uuid
from typing import Iterable, List, Optional

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.company import Branch, Department
from app.models.user import Employee

TARGET_TYPES = ("employees", "department", "branch", "company")
MAX_RECIPIENTS = 500


def _active_employees(db: Session, company_id: uuid.UUID):
    return db.query(Employee).filter(
        Employee.company_id == company_id,
        Employee.is_deleted == False,  # noqa: E712
        Employee.employment_status == "Active",
    )


def resolve_broadcast_recipients(
    db: Session,
    company_id: uuid.UUID,
    target_type: str,
    recipient_ids: Optional[Iterable[uuid.UUID]] = None,
    department_id: Optional[uuid.UUID] = None,
    branch_id: Optional[uuid.UUID] = None,
) -> List[Employee]:
    """Return the ordered, de-duplicated list of active employees targeted by a broadcast."""
    target = (target_type or "employees").strip().lower()
    if target not in TARGET_TYPES:
        raise HTTPException(status_code=400, detail="نوع الوجهة غير صالح")

    query = _active_employees(db, company_id)
    if target == "employees":
        ids = list(dict.fromkeys(recipient_ids or []))
        if not ids:
            return []
        rows = query.filter(Employee.id.in_(ids)).all()
        by_id = {e.id: e for e in rows}
        recipients = [by_id[i] for i in ids if i in by_id]
    elif target == "department":
        if not department_id:
            raise HTTPException(status_code=400, detail="يرجى اختيار الإدارة / القسم")
        dept = db.query(Department).filter(Department.id == department_id, Department.company_id == company_id).first()
        if not dept:
            raise HTTPException(status_code=400, detail="القسم المحدد لا يتبع للشركة الحالية")
        recipients = query.filter(Employee.department_id == department_id).order_by(Employee.full_name.asc()).all()
    elif target == "branch":
        if not branch_id:
            raise HTTPException(status_code=400, detail="يرجى اختيار الفرع")
        branch = db.query(Branch).filter(Branch.id == branch_id, Branch.company_id == company_id).first()
        if not branch:
            raise HTTPException(status_code=400, detail="الفرع المحدد لا يتبع للشركة الحالية")
        from app.models.enterprise import EmployeeBranchAssignment

        assigned_ids = db.query(EmployeeBranchAssignment.employee_id).filter(
            EmployeeBranchAssignment.company_id == company_id,
            EmployeeBranchAssignment.branch_id == branch_id,
            EmployeeBranchAssignment.status == "Active",
        )
        recipients = (
            query.filter(or_(Employee.branch_id == branch_id, Employee.id.in_(assigned_ids)))
            .order_by(Employee.full_name.asc())
            .all()
        )
    else:  # company
        recipients = query.order_by(Employee.full_name.asc()).all()

    if len(recipients) > MAX_RECIPIENTS:
        raise HTTPException(
            status_code=400,
            detail=f"عدد المستلمين ({len(recipients)}) يتجاوز الحد الأقصى المسموح ({MAX_RECIPIENTS}) في عملية واحدة",
        )
    return recipients
