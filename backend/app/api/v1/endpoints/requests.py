# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""Unified Request Center API endpoints.

Provides one coherent operational inbox for employee and managerial requests:
- My Requests
- Pending My Action
- Awaiting Approval
- Rejected / Returned
- History
with server-side company isolation, Separation-of-Duties enforcement,
automatic task side-effects (e.g., approved deadline extension updates Task.due_date),
in-app notifications, and immutable audit logging.
"""

import uuid
from datetime import datetime, date
from typing import Optional, Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, get_user_company_id, get_user_roles
from app.core.response import success_response
from app.models.operational_request import OperationalRequest, REQUEST_TYPES
from app.models.task import Task, TaskComment
from app.models.user import User, Employee
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification

router = APIRouter(prefix="/requests", tags=["Unified Request Center"])


class OperationalRequestCreate(BaseModel):
    request_type: str = Field(..., description="One of REQUEST_TYPES keys")
    title: str = Field(..., min_length=3, max_length=255)
    reason: str = Field(..., min_length=3, max_length=4000)
    priority: str = Field("Medium", max_length=30)
    recipient_id: Optional[uuid.UUID] = None
    target_task_id: Optional[uuid.UUID] = None
    target_ticket_id: Optional[uuid.UUID] = None
    target_asset_id: Optional[uuid.UUID] = None
    payload: Optional[Dict[str, Any]] = None


class OperationalRequestDecision(BaseModel):
    decision: str = Field(..., description="Approved | Rejected | Returned | Escalated")
    decision_notes: Optional[str] = Field(None, max_length=3000)


class OperationalRequestResubmit(BaseModel):
    reason: str = Field(..., min_length=3, max_length=4000)
    payload: Optional[Dict[str, Any]] = None


def _user_display_name(user: Optional[User]) -> Optional[str]:
    if not user:
        return None
    if user.employee and user.employee.full_name:
        return user.employee.full_name
    return user.username


def _can_approve_requests(user: User, company_id: uuid.UUID, db: Session) -> bool:
    if user.is_superadmin:
        return True
    roles = set(get_user_roles(user, db, company_id))
    return bool(roles & {"Super Admin", "Group Admin", "Company Admin", "IT Manager", "Department Manager", "Manager"})


def _serialize_request(req: OperationalRequest, current_user: User, can_approve: bool) -> dict:
    is_requester = req.requester_id == current_user.id
    is_recipient = req.recipient_id == current_user.id
    can_decide = (
        req.status in ("Pending", "Escalated")
        and (can_approve or is_recipient)
        and (not is_requester or current_user.is_superadmin)
    )
    can_resubmit = is_requester and req.status in ("Returned", "Needs Info")
    return {
        "id": str(req.id),
        "request_number": req.request_number,
        "request_type": req.request_type,
        "request_type_label": REQUEST_TYPES.get(req.request_type, req.request_type),
        "title": req.title,
        "reason": req.reason,
        "priority": req.priority,
        "status": req.status,
        "requester_id": str(req.requester_id),
        "requester_name": _user_display_name(req.requester) or "مستخدم",
        "recipient_id": str(req.recipient_id) if req.recipient_id else None,
        "recipient_name": _user_display_name(req.recipient),
        "decided_by_name": _user_display_name(req.decided_by),
        "target_task_id": str(req.target_task_id) if req.target_task_id else None,
        "target_ticket_id": str(req.target_ticket_id) if req.target_ticket_id else None,
        "target_asset_id": str(req.target_asset_id) if req.target_asset_id else None,
        "payload": req.payload or {},
        "decision_notes": req.decision_notes,
        "decided_at": req.decided_at.isoformat() if req.decided_at else None,
        "escalation_level": req.escalation_level,
        "can_decide": can_decide,
        "can_resubmit": can_resubmit,
        "created_at": req.created_at.isoformat() if req.created_at else None,
        "updated_at": req.updated_at.isoformat() if req.updated_at else None,
    }


def _generate_request_number(db: Session) -> str:
    year = datetime.utcnow().year
    count = db.query(OperationalRequest).count() + 1
    suffix = uuid.uuid4().hex[:4].upper()
    return f"REQ-{year}-{count:04d}-{suffix}"


@router.get("")
def list_requests(
    tab: str = Query("my_requests", description="my_requests | pending_my_action | awaiting_approval | rejected_returned | history | all"),
    request_type: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    active_cid: uuid.UUID = Depends(get_user_company_id),
    db: Session = Depends(get_db),
):
    """List requests in the Unified Request Center with live tab counters."""
    can_approve = _can_approve_requests(current_user, active_cid, db)

    base_q = db.query(OperationalRequest).filter(OperationalRequest.company_id == active_cid)
    if not can_approve:
        base_q = base_q.filter(
            or_(
                OperationalRequest.requester_id == current_user.id,
                OperationalRequest.recipient_id == current_user.id,
            )
        )

    all_visible = base_q.order_by(OperationalRequest.created_at.desc()).all()

    def _matches_tab(r: OperationalRequest, t: str) -> bool:
        if t == "my_requests":
            return r.requester_id == current_user.id
        if t == "pending_my_action":
            return (r.requester_id == current_user.id and r.status in ("Returned", "Needs Info")) or (
                r.recipient_id == current_user.id and r.status in ("Pending", "Escalated")
            )
        if t == "awaiting_approval":
            if r.status not in ("Pending", "Escalated"):
                return False
            if can_approve:
                return r.requester_id != current_user.id or current_user.is_superadmin
            return r.recipient_id == current_user.id
        if t == "rejected_returned":
            return r.status in ("Rejected", "Returned")
        if t == "history":
            return r.status in ("Approved", "Rejected", "Cancelled")
        return True

    counts = {
        "my_requests": sum(1 for r in all_visible if _matches_tab(r, "my_requests")),
        "pending_my_action": sum(1 for r in all_visible if _matches_tab(r, "pending_my_action")),
        "awaiting_approval": sum(1 for r in all_visible if _matches_tab(r, "awaiting_approval")),
        "rejected_returned": sum(1 for r in all_visible if _matches_tab(r, "rejected_returned")),
        "history": sum(1 for r in all_visible if _matches_tab(r, "history")),
        "total": len(all_visible),
    }

    filtered = [r for r in all_visible if _matches_tab(r, tab)]
    if request_type:
        filtered = [r for r in filtered if r.request_type == request_type]
    if search:
        s = search.strip().lower()
        filtered = [
            r for r in filtered
            if s in (r.title or "").lower()
            or s in (r.request_number or "").lower()
            or s in (r.reason or "").lower()
        ]

    return success_response(
        data={
            "can_approve": can_approve,
            "counts": counts,
            "request_types": REQUEST_TYPES,
            "items": [_serialize_request(r, current_user, can_approve) for r in filtered],
        }
    )


@router.post("")
def create_request(
    body: OperationalRequestCreate,
    current_user: User = Depends(get_current_user),
    active_cid: uuid.UUID = Depends(get_user_company_id),
    db: Session = Depends(get_db),
):
    """Submit a new typed operational request."""
    if body.request_type not in REQUEST_TYPES:
        raise HTTPException(status_code=400, detail="نوع الطلب غير صالح")

    recipient_id = body.recipient_id
    # Auto-resolve recipient from linked task assigner or direct manager if not explicitly provided
    if not recipient_id and body.target_task_id:
        task = db.query(Task).filter(Task.id == body.target_task_id, Task.company_id == active_cid).first()
        if not task:
            raise HTTPException(status_code=404, detail="المهمة المرتبطة غير موجودة في الشركة النشطة")
        if task.assigned_by_id and task.assigned_by_id != current_user.id:
            recipient_id = task.assigned_by_id

    if not recipient_id and current_user.employee and current_user.employee.manager_id:
        mgr_emp = db.query(Employee).filter(Employee.id == current_user.employee.manager_id).first()
        if mgr_emp and mgr_emp.user:
            recipient_id = mgr_emp.user.id

    req = OperationalRequest(
        company_id=active_cid,
        request_number=_generate_request_number(db),
        request_type=body.request_type,
        title=body.title.strip(),
        reason=body.reason.strip(),
        priority=body.priority if body.priority in ("Low", "Medium", "High", "Critical") else "Medium",
        status="Pending",
        requester_id=current_user.id,
        recipient_id=recipient_id,
        target_task_id=body.target_task_id,
        target_ticket_id=body.target_ticket_id,
        target_asset_id=body.target_asset_id,
        payload=body.payload or {},
    )
    db.add(req)
    db.commit()
    db.refresh(req)

    if recipient_id and recipient_id != current_user.id:
        create_notification(
            db=db,
            recipient_user_id=recipient_id,
            company_id=active_cid,
            title=f"طلب جديد ({REQUEST_TYPES[req.request_type]}): {req.request_number}",
            message=f"{_user_display_name(current_user)}: {req.title}",
            event_type="Request",
            priority="High" if req.priority in ("High", "Critical") else "Normal",
            related_record_type="OperationalRequest",
            related_record_id=req.id,
        )

    log_audit(
        db=db,
        action="OPERATIONAL_REQUEST_CREATED",
        resource_type="OperationalRequest",
        resource_id=str(req.id),
        user_id=current_user.id,
        company_id=active_cid,
        new_values={"request_number": req.request_number, "request_type": req.request_type, "title": req.title},
    )
    can_approve = _can_approve_requests(current_user, active_cid, db)
    return success_response(
        data=_serialize_request(req, current_user, can_approve),
        message=f"تم إرسال الطلب بنجاح برقم {req.request_number}",
    )


@router.post("/{request_id}/decide")
def decide_request(
    request_id: uuid.UUID,
    body: OperationalRequestDecision,
    current_user: User = Depends(get_current_user),
    active_cid: uuid.UUID = Depends(get_user_company_id),
    db: Session = Depends(get_db),
):
    """Manager or designated recipient decides on a pending request (with Separation of Duties)."""
    req = db.query(OperationalRequest).filter(
        OperationalRequest.id == request_id,
        OperationalRequest.company_id == active_cid,
    ).first()
    if not req:
        raise HTTPException(status_code=404, detail="الطلب غير موجود")

    can_approve = _can_approve_requests(current_user, active_cid, db)
    if not (can_approve or req.recipient_id == current_user.id):
        raise HTTPException(status_code=403, detail="ليس لديك صلاحية البت في هذا الطلب")

    # Separation of Duties: requester cannot approve/decide their own request
    if req.requester_id == current_user.id and not current_user.is_superadmin:
        raise HTTPException(status_code=403, detail="فصل الصلاحيات: لا يمكن لمقدم الطلب اعتماد أو البت في طلبه بنفسه")

    if req.status not in ("Pending", "Escalated"):
        raise HTTPException(status_code=400, detail=f"لا يمكن البت في طلب بحالة '{req.status}'")

    decision = body.decision.strip()
    if decision not in ("Approved", "Rejected", "Returned", "Escalated"):
        raise HTTPException(status_code=400, detail="القرار يجب أن يكون Approved أو Rejected أو Returned أو Escalated")

    notes = (body.decision_notes or "").strip()
    if decision in ("Rejected", "Returned") and not notes:
        raise HTTPException(status_code=400, detail="يجب كتابة السبب عند الرفض أو الإعادة للاستكمال")

    old_status = req.status
    req.status = decision
    req.decision_notes = notes or None
    req.decided_by_id = current_user.id
    req.decided_at = datetime.utcnow()
    if decision == "Escalated":
        req.escalation_level = (req.escalation_level or 0) + 1

    # Automated side-effect: Approved deadline extension updates linked Task.due_date
    if decision == "Approved" and req.target_task_id:
        task = db.query(Task).filter(Task.id == req.target_task_id, Task.company_id == active_cid).first()
        if task:
            proposed_due = (req.payload or {}).get("proposed_due_date")
            if req.request_type == "deadline_extension" and proposed_due:
                try:
                    task.due_date = date.fromisoformat(str(proposed_due)[:10])
                except ValueError:
                    pass
            db.add(
                TaskComment(
                    task_id=task.id,
                    user_id=current_user.id,
                    content=f"✅ [مركز الطلبات {req.request_number}] تم اعتماد {REQUEST_TYPES.get(req.request_type, req.request_type)}: {notes or req.title}",
                )
            )

    db.commit()
    db.refresh(req)

    if req.requester_id != current_user.id:
        status_ar = {
            "Approved": "تم اعتماد",
            "Rejected": "تم رفض",
            "Returned": "تمت إعادة",
            "Escalated": "تم تصعيد",
        }.get(decision, "تم تحديث")
        create_notification(
            db=db,
            recipient_user_id=req.requester_id,
            company_id=active_cid,
            title=f"{status_ar} طلبك {req.request_number}",
            message=notes or req.title,
            event_type="Request",
            priority="High" if decision in ("Rejected", "Escalated") else "Normal",
            related_record_type="OperationalRequest",
            related_record_id=req.id,
        )

    log_audit(
        db=db,
        action=f"OPERATIONAL_REQUEST_{decision.upper()}",
        resource_type="OperationalRequest",
        resource_id=str(req.id),
        user_id=current_user.id,
        company_id=active_cid,
        old_values={"status": old_status},
        new_values={"status": decision, "decision_notes": notes},
    )
    return success_response(
        data=_serialize_request(req, current_user, can_approve),
        message="تم تسجيل القرار على الطلب بنجاح",
    )


@router.post("/{request_id}/resubmit")
def resubmit_request(
    request_id: uuid.UUID,
    body: OperationalRequestResubmit,
    current_user: User = Depends(get_current_user),
    active_cid: uuid.UUID = Depends(get_user_company_id),
    db: Session = Depends(get_db),
):
    """Requester responds to a Returned or Needs Info request and resubmits it."""
    req = db.query(OperationalRequest).filter(
        OperationalRequest.id == request_id,
        OperationalRequest.company_id == active_cid,
    ).first()
    if not req:
        raise HTTPException(status_code=404, detail="الطلب غير موجود")
    if req.requester_id != current_user.id:
        raise HTTPException(status_code=403, detail="فقط مقدم الطلب يمكنه إعادة الإرسال")
    if req.status not in ("Returned", "Needs Info"):
        raise HTTPException(status_code=400, detail="يمكن إعادة إرسال الطلبات المعادة فقط")

    req.reason = body.reason.strip()
    if body.payload is not None:
        merged = dict(req.payload or {})
        merged.update(body.payload)
        req.payload = merged
    req.status = "Pending"
    db.commit()
    db.refresh(req)

    if req.recipient_id and req.recipient_id != current_user.id:
        create_notification(
            db=db,
            recipient_user_id=req.recipient_id,
            company_id=active_cid,
            title=f"إعادة إرسال طلب: {req.request_number}",
            message=f"{_user_display_name(current_user)} قام باستكمال الطلب وإعادة إرساله",
            event_type="Request",
            related_record_type="OperationalRequest",
            related_record_id=req.id,
        )

    log_audit(
        db=db,
        action="OPERATIONAL_REQUEST_RESUBMITTED",
        resource_type="OperationalRequest",
        resource_id=str(req.id),
        user_id=current_user.id,
        company_id=active_cid,
        new_values={"status": "Pending"},
    )
    can_approve = _can_approve_requests(current_user, active_cid, db)
    return success_response(
        data=_serialize_request(req, current_user, can_approve),
        message="تمت إعادة إرسال الطلب بنجاح",
    )
