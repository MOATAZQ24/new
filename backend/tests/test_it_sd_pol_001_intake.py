# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""Verification Tests for Policy IT-SD-POL-001 (Request Intake & Ticket Registration Policy):
- Section 3: Hard deletion of tickets strictly forbidden (403)
- Section 3 & Stage 5: Automatic requester notification with official Ticket ID upon creation
- Section 5.6: Duplicate detection endpoint (GET /tickets/check-duplicates) + Duplicate disposition linking
- Section 6: Mandatory intake metadata (source_channel, ticket_type, department_id, related_service)
- Section 8.1: Emergency retroactive intake documentation (is_emergency, emergency_justification, pre_ticket_actions)
- Section 8.2: Security Incident auto-restriction (is_security_restricted=True, priority=Critical)
"""

import os
import sys
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient

from app.core.database import SessionLocal, init_db
from app.core.security import get_current_user
from app.main import app
from app.models import Employee, HelpDeskTicket, Notification, User
from app.models.work_management import TicketEvent

client = TestClient(app)


def test_it_sd_pol_001_request_intake_policy():
    init_db()
    db = SessionLocal()
    admin = db.query(User).filter(User.username == "admin").first()
    moataz_user = db.query(User).filter(User.username == "moataz_qasem").first()
    moataz_emp = db.query(Employee).filter(Employee.id == moataz_user.employee_id).first()

    created_ticket_ids = []
    try:
        app.dependency_overrides[get_current_user] = lambda: admin

        # 1. Create standard Phone-channel ticket for Moataz -> verify auto Ticket ID notification & metadata
        r1 = client.post(
            "/api/v1/tickets",
            json={
                "company_id": str(moataz_emp.company_id),
                "requester_id": str(moataz_emp.id),
                "issue_title": "[POL-001] تعذر تشغيل جهاز الموظف في فرع الرياض",
                "issue_description": "توقف الجهاز عن الإقلاع بعد التحديث",
                "ticket_type": "Incident",
                "source_channel": "Phone",
                "related_service": "Workstation OS",
                "priority": "Medium",
            },
        )
        assert r1.status_code == 200, r1.text
        t1_id = r1.json()["data"]["id"]
        t1_num = r1.json()["data"]["ticket_number"]
        created_ticket_ids.append(t1_id)

        t1 = db.query(HelpDeskTicket).filter(HelpDeskTicket.id == uuid.UUID(t1_id)).first()
        assert t1.source_channel == "Phone"
        assert t1.related_service == "Workstation OS"
        assert t1.department_id == moataz_emp.department_id

        # Requester notification with official Ticket ID must exist
        notif = (
            db.query(Notification)
            .filter(
                Notification.recipient_user_id == moataz_user.id,
                Notification.related_record_id == t1.id,
                Notification.event_type == "ticket_registered",
            )
            .first()
        )
        assert notif is not None and t1_num in notif.title, "Requester must be notified with Ticket ID"

        # 2. Section 3: Hard deletion of tickets must be forbidden (403)
        r_del = client.delete(f"/api/v1/tickets/{t1_id}")
        assert r_del.status_code == 403, f"Expected 403 on DELETE ticket, got {r_del.status_code}"

        # 3. Section 5.6: Duplicate check must detect the open ticket
        r_dup = client.get("/api/v1/tickets/check-duplicates?q=تشغيل جهاز الموظف")
        assert r_dup.status_code == 200, r_dup.text
        dup_ids = [d["id"] for d in r_dup.json()["data"]]
        assert t1_id in dup_ids, f"Duplicate check did not return {t1_id}: {dup_ids}"

        # 4. Section 8.2: Security Incident auto-elevates to Critical & sets is_security_restricted=True
        r_sec = client.post(
            "/api/v1/tickets",
            json={
                "company_id": str(moataz_emp.company_id),
                "requester_id": str(moataz_emp.id),
                "issue_title": "[POL-001] اشتباه محاولة اختراق بريد إلكتروني",
                "issue_description": "تم رصد تسجيل دخول غير مصرح به",
                "ticket_type": "SecurityIncident",
                "source_channel": "Email",
                "priority": "Low",  # Policy must auto-elevate to Critical
                "requester_verified": True,
            },
        )
        assert r_sec.status_code == 200, r_sec.text
        t_sec_id = r_sec.json()["data"]["id"]
        created_ticket_ids.append(t_sec_id)
        t_sec = db.query(HelpDeskTicket).filter(HelpDeskTicket.id == uuid.UUID(t_sec_id)).first()
        assert t_sec.is_security_restricted is True
        assert t_sec.priority == "Critical", f"Expected Critical for SecurityIncident, got {t_sec.priority}"
        assert t_sec.requester_verified is True

        # 5. Section 8.1 & 5.6: Emergency ticket + Duplicate disposition (preserves record, no deletion)
        r_emg = client.post(
            "/api/v1/tickets",
            json={
                "company_id": str(moataz_emp.company_id),
                "requester_id": str(moataz_emp.id),
                "issue_title": "[POL-001] انقطاع طارئ في الشبكة",
                "issue_description": "تمت إعادة تشغيل الموزع الرئيسي فوراً",
                "ticket_type": "InfrastructureRequest",
                "source_channel": "Monitoring",
                "is_emergency": True,
                "emergency_justification": "انقطاع كامل للشبكة تطلب تدخلاً فورياً قبل التسجيل",
                "pre_ticket_actions": "إعادة تشغيل Core Switch والتحقق من الاستقرار",
            },
        )
        assert r_emg.status_code == 200, r_emg.text
        t_emg_id = r_emg.json()["data"]["id"]
        created_ticket_ids.append(t_emg_id)
        t_emg = db.query(HelpDeskTicket).filter(HelpDeskTicket.id == uuid.UUID(t_emg_id)).first()
        assert t_emg.is_emergency is True
        assert t_emg.priority in ("Urgent", "Critical")

        r_disp = client.post(
            f"/api/v1/tickets/{t_emg_id}/disposition",
            json={"disposition": "Duplicate", "reason": "مرتبط بنفس العطل في التذكرة الأصلية", "original_ticket_id": t1_id},
        )
        assert r_disp.status_code == 200, r_disp.text
        db.expire_all()
        t_emg_after = db.query(HelpDeskTicket).filter(HelpDeskTicket.id == uuid.UUID(t_emg_id)).first()
        assert t_emg_after.intake_disposition == "Duplicate"
        assert str(t_emg_after.previous_ticket_id) == t1_id
        assert t_emg_after.status == "Cancelled"

        # 6. Section 5.4: Sensitive AccessRequest cannot move to In Progress until requester_verified=True
        r_acc = client.post(
            "/api/v1/tickets",
            json={
                "company_id": str(moataz_emp.company_id),
                "requester_id": str(moataz_emp.id),
                "issue_title": "[POL-001] طلب صلاحية مدير على نظام ERP",
                "issue_description": "طلب منح صلاحية وصول حساسة",
                "ticket_type": "AccessRequest",
                "source_channel": "Email",
                "requester_verified": False,
            },
        )
        assert r_acc.status_code == 200, r_acc.text
        t_acc_id = r_acc.json()["data"]["id"]
        created_ticket_ids.append(t_acc_id)

        r_blocked = client.post(
            f"/api/v1/tickets/{t_acc_id}/transition",
            json={"to_status": "In Progress"},
        )
        assert r_blocked.status_code == 400, f"Expected 400 before identity verification, got {r_blocked.status_code}: {r_blocked.text}"

        r_ver = client.post(f"/api/v1/tickets/{t_acc_id}/verify-requester?method=PhoneCallback")
        assert r_ver.status_code == 200, r_ver.text

        r_get_acc = client.get(f"/api/v1/tickets/{t_acc_id}")
        assert r_get_acc.status_code == 200, r_get_acc.text
        assert r_get_acc.json()["data"]["intake_exit_criteria"]["ready_for_classification"] is True

        r_ok_tr = client.post(
            f"/api/v1/tickets/{t_acc_id}/transition",
            json={"to_status": "In Progress"},
        )
        assert r_ok_tr.status_code == 200, f"Expected 200 after identity verification, got {r_ok_tr.text}"

        # 7. Section 8.2: SecurityIncident restricted from non-manager/non-requester Employee
        fahad_user = db.query(User).filter(User.username == "fahad_igt").first()
        app.dependency_overrides[get_current_user] = lambda: fahad_user
        r_sec_deny = client.get(f"/api/v1/tickets/{t_sec_id}")
        assert r_sec_deny.status_code == 403, f"Expected 403 for unauthorized viewer on SecurityIncident, got {r_sec_deny.status_code}"

        print("ALL POLICY IT-SD-POL-001 INTAKE & REGISTRATION TESTS PASSED!")
    finally:
        app.dependency_overrides.clear()
        for tid in created_ticket_ids:
            u = uuid.UUID(tid)
            db.query(Notification).filter(Notification.related_record_id == u).delete()
            db.query(TicketEvent).filter(TicketEvent.ticket_id == u).delete()
            db.query(HelpDeskTicket).filter(HelpDeskTicket.id == u).delete()
        db.commit()
        db.close()


if __name__ == "__main__":
    test_it_sd_pol_001_request_intake_policy()
