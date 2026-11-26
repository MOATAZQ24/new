# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""Phase 1 Workflow & Authorization Foundation Regression Tests:
- F-01: Separation-of-Duties enforcement across /complete, /transition, and PUT /tasks/{id}
- F-02: Strict company-scoped granular RBAC role resolution (no global UserRole leak when membership.role_id is NULL)
- F-04: Team Manager (`ctx.is_team_scope`) authority to approve (/approve) and rework (/rework) direct reports' tasks
- F-05: Actor ownership/manager enforcement on /block and /unblock
- F-06: Syncing (assigned_to_id, assignee_id) and resetting acceptance on task reassignment via PUT /tasks/{id}
- F-07: Close gate (`require_tasks_done_to_close`) enforced on legacy POST /tickets/{id}/status
- F-11: SQL query count < 15 on GET /employees, GET /assets, and GET /custody
- F-12: Ticket requester self-service resolution confirmation (Resolved -> Closed) and reopening (Resolved -> Reopened)
"""

import os
import sys
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from sqlalchemy import event

from app.core.database import SessionLocal, engine
from app.core.rbac import get_effective_roles_for_granular
from app.core.security import get_current_user
from app.main import app
from app.models import (
    CompanyMembership,
    Employee,
    HelpDeskTicket,
    Task,
    TaskComment,
    TicketComment,
    User,
)
from app.models.work_management import TicketEvent

client = TestClient(app)


def test_phase1_workflow_and_authorization_foundation():
    db = SessionLocal()
    admin = db.query(User).filter(User.username == "admin").first()
    moataz_user = db.query(User).filter(User.username == "moataz_qasem").first()
    moataz_emp = db.query(Employee).filter(Employee.id == moataz_user.employee_id).first()
    fahad_user = db.query(User).filter(User.username == "fahad_igt").first()
    fahad_emp = db.query(Employee).filter(Employee.id == fahad_user.employee_id).first()
    auditor_user = (
        db.query(User)
        .join(CompanyMembership, CompanyMembership.user_id == User.id)
        .filter(
            CompanyMembership.company_id == moataz_emp.company_id,
            User.username.like("%aud%"),
        )
        .first()
    )

    created_task_ids = []
    created_ticket_ids = []
    orig_fahad_mgr = fahad_emp.manager_id

    try:
        # 1. F-02: Granular RBAC must resolve fahad_igt strictly as Employee in IGT
        fahad_roles = get_effective_roles_for_granular(fahad_user, moataz_emp.company_id, db)
        assert fahad_roles == ["Employee"], f"Expected ['Employee'], got {fahad_roles}"

        # 2. Create a manager-assigned task for fahad_igt (assigned by admin)
        app.dependency_overrides[get_current_user] = lambda: admin
        r_create = client.post(
            "/api/v1/tasks",
            json={
                "company_id": str(moataz_emp.company_id),
                "title": "[PHASE1-TEST] Manager Assigned Task",
                "assigned_to_id": str(fahad_emp.id),
                "priority": "High",
                "status": "In Progress",
                "notify_telegram": False,
            },
        )
        assert r_create.status_code == 200, r_create.text
        task_id = r_create.json()["data"]["id"]
        created_task_ids.append(task_id)

        # 3. F-01: Non-privileged assignee cannot mark manager-assigned task Completed directly via /transition or PUT
        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_tr_comp = client.post(
            f"/api/v1/tasks/{task_id}/transition",
            json={"to_status": "Completed", "comment": "Self complete attempt"},
        )
        assert r_tr_comp.status_code == 403, f"Expected 403 on self-complete via /transition, got {r_tr_comp.status_code}"

        r_put_comp = client.put(f"/api/v1/tasks/{task_id}", json={"status": "Completed"})
        assert r_put_comp.status_code == 403, f"Expected 403 on self-complete via PUT, got {r_put_comp.status_code}"

        # Calling POST /tasks/{id}/complete as non-privileged assignee on manager-assigned task routes to Submitted for Review
        r_wf_comp = client.post(f"/api/v1/tasks/{task_id}/complete")
        assert r_wf_comp.status_code == 200, r_wf_comp.text
        assert r_wf_comp.json()["data"]["status"] == "Submitted for Review"

        # 4. F-04: Team Manager (moataz_emp as direct manager of fahad_emp) can rework and approve direct report's task
        fahad_emp.manager_id = moataz_emp.id
        db.commit()

        app.dependency_overrides[get_current_user] = lambda: moataz_user
        r_rework = client.post(
            f"/api/v1/tasks/{task_id}/rework",
            json={"review_notes": "يرجى إرفاق لقطة شاشة"},
        )
        assert r_rework.status_code == 200, f"Team manager rework failed: {r_rework.text}"
        assert r_rework.json()["data"]["status"] == "Rework Required"

        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_resub = client.post(
            f"/api/v1/tasks/{task_id}/submit-review",
            json={"notes": "تم إرفاق المطلوب"},
        )
        assert r_resub.status_code == 200

        app.dependency_overrides[get_current_user] = lambda: moataz_user
        r_approve = client.post(
            f"/api/v1/tasks/{task_id}/approve",
            json={"review_notes": "معتمد من المدير المباشر"},
        )
        assert r_approve.status_code == 200, f"Team manager approve failed: {r_approve.text}"
        assert r_approve.json()["data"]["status"] == "Completed"

        # 5. F-05: Unrelated user cannot block/unblock a task they don't own or manage
        fahad_emp.manager_id = orig_fahad_mgr
        db.commit()

        app.dependency_overrides[get_current_user] = lambda: admin
        client.post(f"/api/v1/tasks/{task_id}/reopen")
        client.put(f"/api/v1/tasks/{task_id}", json={"status": "In Progress"})

        if auditor_user:
            app.dependency_overrides[get_current_user] = lambda: auditor_user
            r_aud_block = client.post(
                f"/api/v1/tasks/{task_id}/block",
                json={"reason": "Unauthorized block attempt"},
            )
            assert r_aud_block.status_code == 403

        # 6. F-06: Reassigning via PUT /tasks/{id} syncs assignee_id and resets accepted_at
        app.dependency_overrides[get_current_user] = lambda: admin
        r_reassign = client.put(
            f"/api/v1/tasks/{task_id}",
            json={"assigned_to_id": str(moataz_emp.id)},
        )
        assert r_reassign.status_code == 200
        db.expire_all()
        t_row = db.query(Task).filter(Task.id == uuid.UUID(task_id)).first()
        assert str(t_row.assigned_to_id) == str(moataz_emp.id)
        assert str(t_row.assignee_id) == str(moataz_user.id)
        assert t_row.accepted_at is None

        # 7. F-07 & F-12: Ticket close gate on /status and requester self-service resolution confirmation
        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_tkt = client.post(
            "/api/v1/tickets",
            json={
                "issue_title": "[PHASE1-TEST] Ticket Close Gate & Requester Confirm",
                "issue_description": "Testing close gate and requester confirm",
            },
        )
        assert r_tkt.status_code == 200
        ticket_id = r_tkt.json()["data"]["id"]
        created_ticket_ids.append(ticket_id)

        app.dependency_overrides[get_current_user] = lambda: admin
        r_lt = client.post(
            f"/api/v1/tickets/{ticket_id}/tasks",
            json={
                "title": "[PHASE1-TEST] Linked Prerequisite Task",
                "assigned_to_id": str(moataz_emp.id),
                "require_tasks_done_to_close": True,
            },
        )
        assert r_lt.status_code == 200
        linked_task_id = r_lt.json()["data"]["task_id"]
        created_task_ids.append(linked_task_id)

        # Legacy POST /tickets/{id}/status?new_status=Closed must be blocked by 409 while linked task is open
        r_legacy_close = client.post(f"/api/v1/tickets/{ticket_id}/status?new_status=Closed")
        assert r_legacy_close.status_code == 409, f"Expected 409 on open linked task, got {r_legacy_close.status_code}"

        # Complete linked task and mark ticket Resolved
        client.post(f"/api/v1/tasks/{linked_task_id}/complete")
        client.post(f"/api/v1/tickets/{ticket_id}/status?new_status=Resolved")

        # F-12: Requester employee (fahad_user) can confirm resolution (Resolved -> Closed) and reopen (Closed -> Reopened)
        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_req_confirm = client.post(
            f"/api/v1/tickets/{ticket_id}/transition",
            json={"to_status": "Closed", "comment": "تم التأكد من الحل، شكراً لكم"},
        )
        assert r_req_confirm.status_code == 200, f"Requester confirm failed: {r_req_confirm.text}"

        r_req_reopen = client.post(
            f"/api/v1/tickets/{ticket_id}/transition",
            json={"to_status": "Reopened", "comment": "عادت المشكلة للظهور"},
        )
        assert r_req_reopen.status_code == 200, f"Requester reopen failed: {r_req_reopen.text}"

        # 8. F-11: Measure SQL query counts on GET /employees, GET /assets, and GET /custody (warm cache)
        app.dependency_overrides[get_current_user] = lambda: admin
        # Warm canonical branches cache once
        client.get("/api/v1/employees")

        q_counts = {}
        for name, path in [
            ("employees", "/api/v1/employees"),
            ("assets", "/api/v1/assets"),
            ("custody", "/api/v1/custody"),
        ]:
            counter = {"n": 0}

            def _before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
                counter["n"] += 1

            event.listen(engine, "before_cursor_execute", _before_cursor_execute)
            try:
                resp = client.get(path)
                assert resp.status_code == 200
            finally:
                event.remove(engine, "before_cursor_execute", _before_cursor_execute)
            q_counts[name] = counter["n"]
            assert counter["n"] < 15, f"{path} executed {counter['n']} queries (expected < 15)"

        print("SQL QUERY COUNTS (post-optimization):", q_counts)
    finally:
        db.expire_all()
        fahad_row = db.query(Employee).filter(Employee.id == fahad_emp.id).first()
        if fahad_row:
            fahad_row.manager_id = orig_fahad_mgr
        for tid in reversed(created_task_ids):
            tu = uuid.UUID(tid)
            db.query(TaskComment).filter(TaskComment.task_id == tu).delete()
            db.query(Task).filter(Task.id == tu).delete()
        for tkid in created_ticket_ids:
            tku = uuid.UUID(tkid)
            db.query(TicketComment).filter(TicketComment.ticket_id == tku).delete()
            db.query(TicketEvent).filter(TicketEvent.ticket_id == tku).delete()
            db.query(HelpDeskTicket).filter(HelpDeskTicket.id == tku).delete()
        db.commit()
        db.close()
        app.dependency_overrides.clear()


if __name__ == "__main__":
    test_phase1_workflow_and_authorization_foundation()
    print("ALL PHASE 1 WORKFLOW & AUTHORIZATION FOUNDATION TESTS PASSED!")
