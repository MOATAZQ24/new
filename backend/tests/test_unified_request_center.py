# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""End-to-end automated verification for Phase 1:
- Unified Request Center (/api/v1/requests)
- Separation of Duties (requester cannot self-approve)
- Return -> Resubmit -> Approve workflow + automatic Task.due_date update
- Task On Hold / Resume workflow with mandatory reason
"""

import os
import sys
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal, init_db
from app.core.security import get_current_user, get_user_company_id
from app.models.user import User, Employee
from app.models.task import Task, TaskComment
from app.models.operational_request import OperationalRequest
from app.models.notification import Notification


def test_unified_request_center_and_on_hold():
    init_db()
    db = SessionLocal()
    client = TestClient(app)
    created_task_ids = []
    created_req_ids = []
    try:
        admin = db.query(User).filter(User.is_superadmin == True).first()  # noqa: E712
        emp = db.query(Employee).filter(Employee.full_name.ilike("%فهد%")).first()
        assert admin and emp and emp.user, "Seeded admin and employee Fahad required"
        fahad_user = emp.user
        cid = emp.company_id

        app.dependency_overrides[get_user_company_id] = lambda: cid

        # 1. Admin creates a task assigned to Fahad
        app.dependency_overrides[get_current_user] = lambda: admin
        r_task = client.post(
            "/api/v1/tasks",
            json={
                "title": "مهمة اختبار مركز الطلبات والإيقاف المؤقت",
                "assigned_to_id": str(emp.id),
                "priority": "High",
                "due_date": "2026-12-10",
            },
        )
        assert r_task.status_code == 200, r_task.text
        tid = r_task.json()["data"]["id"]
        created_task_ids.append(tid)

        # 2. Admin places task On Hold and then Resumes it
        r_hold = client.post(f"/api/v1/tasks/{tid}/hold", json={"reason": "بانتظار نافذة الصيانة المعتمدة"})
        assert r_hold.status_code == 200, r_hold.text
        assert r_hold.json()["data"]["status"] == "On Hold"

        r_resume = client.post(f"/api/v1/tasks/{tid}/resume")
        assert r_resume.status_code == 200, r_resume.text
        assert r_resume.json()["data"]["status"] == "In Progress"

        # 3. Employee submits a deadline_extension request in Unified Request Center
        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_req = client.post(
            "/api/v1/requests",
            json={
                "request_type": "deadline_extension",
                "title": "طلب تمديد موعد تسليم مهمة الخادم",
                "reason": "تأخر اعتماد النسخة الاحتياطية من المزود",
                "priority": "High",
                "target_task_id": tid,
                "payload": {"proposed_due_date": "2026-12-20"},
            },
        )
        assert r_req.status_code == 200, r_req.text
        req_id = r_req.json()["data"]["id"]
        created_req_ids.append(req_id)

        # 4. Separation of Duties: Employee cannot self-approve their own request
        r_self = client.post(
            f"/api/v1/requests/{req_id}/decide",
            json={"decision": "Approved", "decision_notes": "محاولة اعتماد ذاتي"},
        )
        assert r_self.status_code == 403, f"Expected 403 SoD block, got {r_self.status_code}: {r_self.text}"

        # 5. Manager returns the request for more details (Returned)
        app.dependency_overrides[get_current_user] = lambda: admin
        r_ret = client.post(
            f"/api/v1/requests/{req_id}/decide",
            json={"decision": "Returned", "decision_notes": "يرجى إرفاق رقم تذكرة المزود"},
        )
        assert r_ret.status_code == 200, r_ret.text
        assert r_ret.json()["data"]["status"] == "Returned"

        # 6. Employee sees it in pending_my_action and resubmits
        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_list = client.get("/api/v1/requests?tab=pending_my_action")
        assert r_list.status_code == 200, r_list.text
        assert any(i["id"] == req_id for i in r_list.json()["data"]["items"])

        r_resub = client.post(
            f"/api/v1/requests/{req_id}/resubmit",
            json={"reason": "تم إرفاق رقم تذكرة المزود VENDOR-9912"},
        )
        assert r_resub.status_code == 200, r_resub.text
        assert r_resub.json()["data"]["status"] == "Pending"

        # 7. Manager approves -> linked Task.due_date updates automatically to 2026-12-20
        app.dependency_overrides[get_current_user] = lambda: admin
        r_app = client.post(
            f"/api/v1/requests/{req_id}/decide",
            json={"decision": "Approved", "decision_notes": "معتمد التمديد حتى 2026-12-20"},
        )
        assert r_app.status_code == 200, r_app.text
        assert r_app.json()["data"]["status"] == "Approved"

        db.expire_all()
        updated_task = db.query(Task).filter(Task.id == uuid.UUID(tid)).first()
        assert str(updated_task.due_date) == "2026-12-20", f"Expected due_date 2026-12-20, got {updated_task.due_date}"

        print("ALL UNIFIED REQUEST CENTER & ON-HOLD TESTS PASSED!")
    finally:
        app.dependency_overrides.clear()
        for rid_s in created_req_ids:
            u = uuid.UUID(rid_s)
            db.query(Notification).filter(Notification.related_record_id == u).delete()
            db.query(OperationalRequest).filter(OperationalRequest.id == u).delete()
        for tid_s in created_task_ids:
            u = uuid.UUID(tid_s)
            db.query(TaskComment).filter(TaskComment.task_id == u).delete()
            db.query(Notification).filter(Notification.related_record_id == u).delete()
            db.query(Task).filter(Task.id == u).delete()
        db.commit()
        db.close()


if __name__ == "__main__":
    test_unified_request_center_and_on_hold()
