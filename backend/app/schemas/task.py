# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

import uuid
from datetime import datetime, date
from typing import Optional, List, Any
from pydantic import BaseModel, field_validator, model_validator


def _coerce_date_or_datetime_str(val: Any) -> Optional[date]:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        if "T" in s:
            s = s.split("T", 1)[0]
        elif " " in s:
            s = s.split(" ", 1)[0]
        try:
            return date.fromisoformat(s[:10])
        except ValueError:
            pass
    return val


def _promote_due_datetime_to_deadline(data: Any) -> Any:
    if isinstance(data, dict):
        raw_due = data.get("due_date")
        if isinstance(raw_due, str) and ("T" in raw_due or ":" in raw_due):
            if not data.get("deadline_at"):
                try:
                    data["deadline_at"] = datetime.fromisoformat(raw_due.replace("Z", "+00:00"))
                    if not data.get("deadline_type") or data.get("deadline_type") == "duration":
                        data["deadline_type"] = "fixed_datetime"
                except ValueError:
                    pass
    return data


class TaskCommentBase(BaseModel):
    content: str


class TaskCommentCreate(TaskCommentBase):
    pass


class TaskCommentResponse(TaskCommentBase):
    id: uuid.UUID
    task_id: uuid.UUID
    user_id: uuid.UUID
    user_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class TaskBase(BaseModel):
    title: Optional[str] = "مهمة جديدة"
    description: Optional[str] = None
    priority: str = "Medium"  # Low, Medium, High, Urgent, Critical
    status: str = "To Do"  # To Do, In Progress, On Hold, Completed, Cancelled
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    notes: Optional[str] = None
    is_voice_task: bool = False
    voice_note_url: Optional[str] = None
    voice_note_duration: Optional[int] = 0
    # Flexible Deadlines & Escalation
    deadline_type: Optional[str] = "duration"  # duration, fixed_datetime
    target_duration_minutes: Optional[int] = None
    deadline_at: Optional[datetime] = None

    @model_validator(mode="before")
    @classmethod
    def _extract_deadline_from_due_date(cls, data: Any) -> Any:
        return _promote_due_datetime_to_deadline(data)

    @field_validator("start_date", "due_date", mode="before")
    @classmethod
    def _normalize_dates(cls, v: Any) -> Optional[date]:
        return _coerce_date_or_datetime_str(v)


class TaskCreate(TaskBase):
    company_id: Optional[uuid.UUID] = None
    branch_id: Optional[uuid.UUID] = None
    assigned_to_id: Optional[uuid.UUID] = None
    assignee_id: Optional[uuid.UUID] = None
    team_id: Optional[uuid.UUID] = None
    parent_task_id: Optional[uuid.UUID] = None
    sla_policy_id: Optional[uuid.UUID] = None
    auto_assign: Optional[bool] = False
    related_asset_id: Optional[uuid.UUID] = None
    related_ticket_id: Optional[uuid.UUID] = None
    project_id: Optional[uuid.UUID] = None
    attachments: Optional[Any] = None
    notify_telegram: Optional[bool] = True
    requires_review: Optional[bool] = True
    is_broadcast: Optional[bool] = False
    broadcast_mode: Optional[str] = None
    is_accountable: Optional[bool] = True


class TaskBroadcastCreate(BaseModel):
    title: str
    description: Optional[str] = None
    priority: str = "Medium"
    broadcast_mode: str = "individual"  # individual, shared, announcement
    # Target audience: employees (explicit list), department, branch, or company (all active employees)
    target_type: str = "employees"
    recipient_ids: List[uuid.UUID] = []
    department_id: Optional[uuid.UUID] = None
    accountable_id: Optional[uuid.UUID] = None  # for shared mode
    deadline_type: str = "duration"
    target_duration_minutes: Optional[int] = None
    due_date: Optional[date] = None
    deadline_at: Optional[datetime] = None
    company_id: Optional[uuid.UUID] = None
    branch_id: Optional[uuid.UUID] = None
    attachments: Optional[Any] = None
    notify_telegram: bool = True

    @model_validator(mode="before")
    @classmethod
    def _extract_deadline_from_due_date(cls, data: Any) -> Any:
        return _promote_due_datetime_to_deadline(data)

    @field_validator("due_date", mode="before")
    @classmethod
    def _normalize_due_date(cls, v: Any) -> Optional[date]:
        return _coerce_date_or_datetime_str(v)


class TaskParticipantResponse(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID
    employee_id: uuid.UUID
    employee_name: Optional[str] = None
    role_type: str  # accountable, collaborator, reviewer, consulted
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    branch_id: Optional[uuid.UUID] = None
    assigned_to_id: Optional[uuid.UUID] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    deadline_type: Optional[str] = None
    target_duration_minutes: Optional[int] = None
    deadline_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    related_asset_id: Optional[uuid.UUID] = None
    related_ticket_id: Optional[uuid.UUID] = None
    project_id: Optional[uuid.UUID] = None
    notes: Optional[str] = None
    attachments: Optional[Any] = None
    is_voice_task: Optional[bool] = None
    voice_note_url: Optional[str] = None
    voice_note_duration: Optional[int] = None

    @model_validator(mode="before")
    @classmethod
    def _extract_deadline_from_due_date(cls, data: Any) -> Any:
        return _promote_due_datetime_to_deadline(data)

    @field_validator("start_date", "due_date", mode="before")
    @classmethod
    def _normalize_dates(cls, v: Any) -> Optional[date]:
        return _coerce_date_or_datetime_str(v)


class TaskBlockRequest(BaseModel):
    reason: str
    attachments: Optional[Any] = None


class TaskSubmitReviewRequest(BaseModel):
    notes: Optional[str] = None
    attachments: Optional[Any] = None


class TaskReviewRequest(BaseModel):
    review_notes: Optional[str] = None
    rework_reason_code: Optional[str] = None  # incomplete | incorrect_result | non_compliant | missing_evidence
    attachments: Optional[Any] = None


class TaskChangeRequestCreate(BaseModel):
    request_type: str = "deadline"  # deadline | scope | resources
    reason: str
    proposed_due_date: Optional[date] = None
    proposed_notes: Optional[str] = None

    @field_validator("proposed_due_date", mode="before")
    @classmethod
    def _norm_proposed_due(cls, v: Any) -> Optional[date]:
        return _coerce_date_or_datetime_str(v)


class TaskChangeRequestDecision(BaseModel):
    decision: str  # approve | reject
    decision_notes: Optional[str] = None
    require_reack: bool = True


class TaskObjectionDecision(BaseModel):
    decision: str  # confirm_assignment | modify | add_support | reassign | cancel
    notes: Optional[str] = None
    new_assigned_to_id: Optional[uuid.UUID] = None
    new_due_date: Optional[date] = None

    @field_validator("new_due_date", mode="before")
    @classmethod
    def _norm_new_due(cls, v: Any) -> Optional[date]:
        return _coerce_date_or_datetime_str(v)


class TaskRouteAttachmentsRequest(BaseModel):
    attachments: List[Any]
    stage_note: Optional[str] = None
    advance_to_status: Optional[str] = None


class TaskResponse(TaskBase):
    id: uuid.UUID
    company_id: uuid.UUID
    branch_id: Optional[uuid.UUID] = None
    assigned_to_id: Optional[uuid.UUID] = None
    assigned_by_id: Optional[uuid.UUID] = None
    completed_at: Optional[datetime] = None
    related_asset_id: Optional[uuid.UUID] = None
    related_ticket_id: Optional[uuid.UUID] = None
    project_id: Optional[uuid.UUID] = None
    attachments: Optional[Any] = None
    assigned_to_name: Optional[str] = None
    assigned_by_name: Optional[str] = None
    related_asset_name: Optional[str] = None
    is_overdue: Optional[bool] = False
    comments_count: Optional[int] = 0

    # Collaboration & Lifecycle
    is_blocked: bool = False
    blocker_reason: Optional[str] = None
    blocked_at: Optional[datetime] = None
    unblocked_at: Optional[datetime] = None
    acknowledged_at: Optional[datetime] = None
    is_acknowledged: Optional[bool] = False
    accepted_at: Optional[datetime] = None
    submitted_for_review_at: Optional[datetime] = None
    reviewer_id: Optional[uuid.UUID] = None
    reviewer_name: Optional[str] = None
    review_notes: Optional[str] = None
    rework_count: int = 0

    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
