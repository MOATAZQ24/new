# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""Regression & Integration Tests for Unified Department Broadcast, Telegram Claim/Ack,
and Admin Employee Access Profile Management:
- POST /api/v1/tasks/broadcast/preview (department, branch, company, employees)
- POST /api/v1/tasks/broadcast (announcement + Telegram ann:ack + /acknowledgements)
- POST /api/v1/tasks/broadcast (shared department task + Telegram act:claim by collaborator)
- GET/PUT /api/v1/employees/{id}/access (Admin allowed, non-Admin denied with 403)
"""

import os
import sys
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.core.security import get_current_user
from app.main import app
from app.models import (
    Employee,
    Notification,
    Task,
    TaskParticipant,
    TelegramUserLink,
    User,
)
from app.services.telegram_service import execute_bot_action

client = TestClient(app)


def test_broadcast_department_claim_and_employee_access():
    db = SessionLocal()
    admin = db.query(User).filter(User.username == "admin").first()
    moataz_user = db.query(User).filter(User.username == "moataz_qasem").first()
    moataz_emp = db.query(Employee).filter(Employee.id == moataz_user.employee_id).first()
    fahad_user = db.query(User).filter(User.username == "fahad_igt").first()
    fahad_emp = db.query(Employee).filter(Employee.id == fahad_user.employee_id).first()

    created_task_ids = []
    created_ann_ids = []
    created_link_emp_ids = []

    try:
        # 1. Preview company-wide recipients
        app.dependency_overrides[get_current_user] = lambda: admin
        r_prev = client.post(
            "/api/v1/tasks/broadcast/preview",
            json={"target_type": "company", "company_id": str(moataz_emp.company_id)},
        )
        assert r_prev.status_code == 200, r_prev.text
        prev_data = r_prev.json()["data"]
        assert prev_data["count"] >= 2, f"Expected >=2 company recipients, got {prev_data}"

        # 2. Announcement broadcast to specific employees + Telegram ann:ack
        r_ann = client.post(
            "/api/v1/tasks/broadcast",
            json={
                "title": "[PHASE2-TEST] تعميم إداري تجريبي",
                "description": "يرجى الاطلاع والعلم",
                "broadcast_mode": "announcement",
                "target_type": "employees",
                "recipient_ids": [str(moataz_emp.id), str(fahad_emp.id)],
                "company_id": str(moataz_emp.company_id),
                "notify_telegram": False,
            },
        )
        assert r_ann.status_code == 200, r_ann.text
        ann_group_id = r_ann.json()["data"]["broadcast_group_id"]
        created_ann_ids.append(ann_group_id)

        # Ensure moataz has a verified telegram link for bot action testing
        moataz_link = db.query(TelegramUserLink).filter(TelegramUserLink.employee_id == moataz_emp.id).first()
        assert moataz_link and moataz_link.is_verified and moataz_link.telegram_user_id

        ack_res = execute_bot_action(
            db=db,
            telegram_user_id=moataz_link.telegram_user_id,
            telegram_chat_id=moataz_link.telegram_chat_id,
            action_str=f"ann:ack:{ann_group_id}",
        )
        assert ack_res["success"] is True, ack_res

        r_acks = client.get(f"/api/v1/tasks/broadcast/{ann_group_id}/acknowledgements")
        assert r_acks.status_code == 200, r_acks.text
        ack_summary = r_acks.json()["data"]
        assert ack_summary["acknowledged"] >= 1, f"Expected >=1 acknowledged, got {ack_summary}"

        # 3. Shared department task broadcast + collaborator claims via Telegram (act:claim)
        r_shared = client.post(
            "/api/v1/tasks/broadcast",
            json={
                "title": "[PHASE2-TEST] إسناد قِسمي مشترك",
                "description": "مهمة مشتركة لقسم الـ IT",
                "broadcast_mode": "shared",
                "target_type": "employees",
                "recipient_ids": [str(fahad_emp.id), str(moataz_emp.id)],
                "accountable_id": str(fahad_emp.id),
                "priority": "Urgent",
                "company_id": str(moataz_emp.company_id),
                "notify_telegram": False,
            },
        )
        assert r_shared.status_code == 200, r_shared.text
        shared_task_id = r_shared.json()["data"]["id"]
        created_task_ids.append(shared_task_id)

        claim_res = execute_bot_action(
            db=db,
            telegram_user_id=moataz_link.telegram_user_id,
            telegram_chat_id=moataz_link.telegram_chat_id,
            action_str=f"act:claim:{shared_task_id}",
        )
        assert claim_res["success"] is True, claim_res
        db.expire_all()
        claimed_task = db.query(Task).filter(Task.id == uuid.UUID(shared_task_id)).first()
        assert claimed_task.assigned_to_id == moataz_emp.id, "Collaborator claim must assign task to claiming employee"
        assert claimed_task.status == "Accepted", f"Expected Accepted after claim, got {claimed_task.status}"

        # 4. Admin Employee Access endpoint: Admin can read & update; Employee gets 403
        r_acc_get = client.get(f"/api/v1/employees/{fahad_emp.id}/access")
        assert r_acc_get.status_code == 200, r_acc_get.text
        acc_data = r_acc_get.json()["data"]
        assert acc_data["has_user_account"] is True
        assert acc_data["can_edit_access"] is True
        orig_role = acc_data["user"]["role_name"]

        r_acc_put = client.put(
            f"/api/v1/employees/{fahad_emp.id}/access",
            json={"role_name": orig_role, "account_status": "Active"},
        )
        assert r_acc_put.status_code == 200, r_acc_put.text

        # Non-admin Employee must be denied
        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_acc_denied = client.put(
            f"/api/v1/employees/{fahad_emp.id}/access",
            json={"role_name": "Company Admin"},
        )
        assert r_acc_denied.status_code == 403, f"Expected 403 for non-admin, got {r_acc_denied.status_code}"

        # 5. Verify attachment upload -> task creation -> Telegram outbox payload & local file resolution
        app.dependency_overrides[get_current_user] = lambda: admin
        r_up = client.post(
            "/api/v1/tasks/attachment-upload",
            files={"file": ("test_spec.txt", b"IGOS attachment payload", "text/plain")},
            data={"stage": "Assigned"},
        )
        assert r_up.status_code == 200, r_up.text
        att_meta = r_up.json()["data"]
        r_task_att = client.post(
            "/api/v1/tasks",
            json={
                "company_id": str(moataz_emp.company_id),
                "title": "[PHASE2-TEST] Task With Attachment",
                "assigned_to_id": str(moataz_emp.id),
                "priority": "High",
                "attachments": [att_meta],
                "notify_telegram": False,
            },
        )
        assert r_task_att.status_code == 200, r_task_att.text
        att_task_id = r_task_att.json()["data"]["id"]
        created_task_ids.append(att_task_id)

        from app.services.telegram_service import _resolve_local_attachment_path, enqueue_task_notification

        att_task_obj = db.query(Task).filter(Task.id == uuid.UUID(att_task_id)).first()
        assert att_task_obj and len(att_task_obj.attachments or []) == 1
        outbox = enqueue_task_notification(db=db, task=att_task_obj, event_type="task.assigned")
        assert outbox is not None
        assert len((outbox.payload or {}).get("attachments") or []) == 1, outbox.payload
        assert "المرفقات" in (outbox.message_text or ""), outbox.message_text
        local_p, orig_n, _ = _resolve_local_attachment_path(moataz_emp.company_id, outbox.payload["attachments"][0])
        assert local_p and os.path.isfile(local_p), f"Attachment file not resolved on disk: {local_p}"
        assert orig_n == "test_spec.txt"
        db.delete(outbox)
        db.commit()
        if os.path.isfile(local_p):
            os.remove(local_p)

        # 6. Verify per-user module access toggles (Subscriptions ON, Help Desk OFF, then Reset)
        app.dependency_overrides[get_current_user] = lambda: admin
        r_mod_on = client.put(
            f"/api/v1/employees/{fahad_emp.id}/access",
            json={"module_permissions": {"subscriptions": True, "tickets": False}},
        )
        assert r_mod_on.status_code == 200, r_mod_on.text

        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_subs_ok = client.get("/api/v1/subscriptions")
        assert r_subs_ok.status_code == 200, f"Expected 200 when subscriptions enabled: {r_subs_ok.text}"
        r_tkt_deny = client.get("/api/v1/tickets")
        assert r_tkt_deny.status_code == 403, f"Expected 403 when tickets disabled: {r_tkt_deny.status_code}"

        # Reset back to role defaults
        app.dependency_overrides[get_current_user] = lambda: admin
        r_mod_reset = client.put(
            f"/api/v1/employees/{fahad_emp.id}/access",
            json={"reset_module_permissions": True},
        )
        assert r_mod_reset.status_code == 200, r_mod_reset.text

        print("ALL PHASE 2 BROADCAST, TELEGRAM CLAIM/ACK, ATTACHMENTS & EMPLOYEE ACCESS TESTS PASSED!")
    finally:
        app.dependency_overrides.clear()
        for tid in created_task_ids:
            u = uuid.UUID(tid)
            db.query(TaskParticipant).filter(TaskParticipant.task_id == u).delete()
            db.query(Notification).filter(Notification.related_record_id == u).delete()
            db.query(Task).filter(Task.id == u).delete()
        for aid in created_ann_ids:
            db.query(Notification).filter(Notification.related_record_id == uuid.UUID(aid)).delete()
        db.commit()
        db.close()


if __name__ == "__main__":
    test_broadcast_department_claim_and_employee_access()
