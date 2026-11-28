# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""End-to-End Task Lifecycle Flowchart Verification Tests:
- Change request (deadline/scope/resources) + Manager decision (approve updates due_date & resets acknowledgement)
- Reasoned rejection / objection -> Manager structured resolution (confirm_assignment, add_support, reassign, cancel)
- Structured Review Rework reason codes (incomplete, incorrect_result, non_compliant, missing_evidence)
- Post-completion Archival (Completed -> Archived with archived_at preserved)
"""

import os
import sys
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient

from app.core.database import SessionLocal, init_db
from app.core.security import get_current_user
from app.main import app
from app.models import Employee, Notification, Task, TaskComment, User

client = TestClient(app)


def test_task_lifecycle_flowchart_complete():
    init_db()
    db = SessionLocal()
    admin = db.query(User).filter(User.username == "admin").first()
    fahad_user = db.query(User).filter(User.username == "fahad_igt").first()
    fahad_emp = db.query(Employee).filter(Employee.id == fahad_user.employee_id).first()

    created_task_ids = []
    try:
        # 1. Admin creates task requiring review (Node A->K)
        app.dependency_overrides[get_current_user] = lambda: admin
        r_create = client.post(
            "/api/v1/tasks",
            json={
                "company_id": str(fahad_emp.company_id),
                "title": "[FLOWCHART-TEST] تنفيذ خطة النسخ الاحتياطي",
                "assigned_to_id": str(fahad_emp.id),
                "priority": "High",
                "status": "Assigned",
                "requires_review": True,
                "notify_telegram": False,
            },
        )
        assert r_create.status_code == 200, r_create.text
        tid = r_create.json()["data"]["id"]
        created_task_ids.append(tid)

        # 2. Employee submits deadline/scope change request (Node L->P)
        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_cr = client.post(
            f"/api/v1/tasks/{tid}/change-request",
            json={
                "request_type": "deadline",
                "reason": "نحتاج يوماً إضافياً لتجربة الاستعادة",
                "proposed_due_date": "2026-12-15",
            },
        )
        assert r_cr.status_code == 200, r_cr.text
        assert r_cr.json()["data"]["pending_change_request"]["status"] == "pending"

        # 3. Manager approves change request (Node Q->R) -> updates due_date & resets acknowledgement
        app.dependency_overrides[get_current_user] = lambda: admin
        r_dec = client.post(
            f"/api/v1/tasks/{tid}/change-request/decide",
            json={"decision": "approve", "decision_notes": "موافق على التمديد", "require_reack": True},
        )
        assert r_dec.status_code == 200, r_dec.text
        assert r_dec.json()["data"]["due_date"] == "2026-12-15"

        # 4. Employee objects/rejects (Node L->S) -> Manager resolves with add_support (Node T->U->M)
        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_rej = client.post(f"/api/v1/tasks/{tid}/reject", json={"reason": "نقص صلاحيات الخادم"})
        assert r_rej.status_code == 200, r_rej.text

        app.dependency_overrides[get_current_user] = lambda: admin
        r_res = client.post(
            f"/api/v1/tasks/{tid}/objection/resolve",
            json={"decision": "add_support", "notes": "تم منح الصلاحيات وتوفير مهندس مساند"},
        )
        assert r_res.status_code == 200, r_res.text
        assert r_res.json()["data"]["status"] == "Accepted"

        # 5. Employee starts execution (Node M->AB->AC) and submits for review (Node AO->AR)
        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_start = client.post(f"/api/v1/tasks/{tid}/start")
        assert r_start.status_code == 200, r_start.text

        r_sub = client.post(f"/api/v1/tasks/{tid}/submit-review", json={"notes": "تم التنفيذ"})
        assert r_sub.status_code == 200, r_sub.text

        app.dependency_overrides[get_current_user] = lambda: admin
        r_rw = client.post(
            f"/api/v1/tasks/{tid}/rework",
            json={"rework_reason_code": "missing_evidence", "review_notes": "يرجى إرفاق لقطة شاشة لتقرير النسخ"},
        )
        assert r_rw.status_code == 200, r_rw.text
        assert r_rw.json()["data"]["rework_reason_code"] == "missing_evidence"

        # 6. Resubmit -> Approve -> Archive (Node BA->BB->BH->BI)
        app.dependency_overrides[get_current_user] = lambda: fahad_user
        assert client.post(f"/api/v1/tasks/{tid}/submit-review", json={"notes": "تم إرفاق الأدلة"}).status_code == 200

        app.dependency_overrides[get_current_user] = lambda: admin
        assert client.post(f"/api/v1/tasks/{tid}/approve", json={"review_notes": "معتمد"}).status_code == 200

        r_arch = client.post(f"/api/v1/tasks/{tid}/archive")
        assert r_arch.status_code == 200, r_arch.text
        assert r_arch.json()["data"]["status"] == "Archived"
        assert r_arch.json()["data"]["archived_at"] is not None

        print("ALL TASK LIFECYCLE FLOWCHART TESTS PASSED!")
    finally:
        app.dependency_overrides.clear()
        for tid_s in created_task_ids:
            u = uuid.UUID(tid_s)
            db.query(TaskComment).filter(TaskComment.task_id == u).delete()
            db.query(Notification).filter(Notification.related_record_id == u).delete()
            db.query(Task).filter(Task.id == u).delete()
        db.commit()
        db.close()


if __name__ == "__main__":
    test_task_lifecycle_flowchart_complete()
