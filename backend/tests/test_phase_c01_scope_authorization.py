# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""Phase C.0.1 Automated Verification Suite:
Centralized Data-Derived Scope (`self`, `team`, `tenant`), Financial Confidentiality (`can_view_costs`),
Intra-Tenant & Cross-Tenant IDOR Prevention, and Full 6-Role + Manager Matrix Verification.
"""

import os
import sys
import tempfile
import unittest
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import get_db
from app.main import app
from app.models.asset import AssetCustody, TechnicalAsset
from app.models.base import Base
from app.models.company import Branch, Company
from app.models.enterprise import EmployeeBranchAssignment
from app.models.integration import IntegrationConfig
from app.models.subscription import EmployeeSubscription, ThirdPartySubscription
from app.models.task import Task
from app.models.ticket import HelpDeskTicket
from app.models.user import CompanyMembership, Employee, Role, User, UserRole, UserSession


class PhaseC01ScopeAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.engine = create_engine(
            f"sqlite:///{self.tmp.name.replace(os.sep, '/')}",
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(bind=self.engine)
        self.SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)

        def _override_db():
            db = self.SessionFactory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _override_db
        self.client = TestClient(app)
        self.db = self.SessionFactory()
        self._seed_fixture()

    def tearDown(self):
        app.dependency_overrides.clear()
        self.client.close()
        self.db.close()
        self.engine.dispose()
        if os.path.exists(self.tmp.name):
            try:
                os.remove(self.tmp.name)
            except OSError:
                pass

    def _mk_actor(self, uname: str, role_name: str, co: Company, br: Branch, manager_id=None, is_super=False):
        emp = Employee(
            company_id=co.id,
            branch_id=br.id,
            manager_id=manager_id,
            employee_number=f"EMP-{uname.upper()}",
            full_name=f"Name {uname}",
            email=f"{uname}@test.sa",
            employment_status="Active",
        )
        self.db.add(emp)
        self.db.flush()
        self.db.add(
            EmployeeBranchAssignment(
                employee_id=emp.id,
                company_id=co.id,
                branch_id=br.id,
                manager_id=manager_id,
                role_name=role_name,
                is_primary=True,
                status="Active",
            )
        )
        u = User(
            username=uname,
            email=f"{uname}@test.sa",
            password_hash="x",
            employee_id=emp.id,
            account_status="Active",
            is_superadmin=is_super,
        )
        self.db.add(u)
        self.db.flush()
        role = self.roles[role_name]
        self.db.add(UserRole(user_id=u.id, role_id=role.id))
        self.db.add(
            CompanyMembership(
                user_id=u.id,
                company_id=co.id,
                branch_id=br.id,
                role_id=role.id,
                status="Active",
                is_default=True,
            )
        )
        tok = f"tok_{uname}_{uuid.uuid4().hex}"
        self.db.add(
            UserSession(
                user_id=u.id,
                session_token=tok,
                expires_at=datetime.utcnow() + timedelta(hours=4),
                is_active=True,
            )
        )
        self.db.flush()
        headers = {"Authorization": f"Bearer {tok}", "X-Company-ID": str(co.id)}
        return u, emp, headers

    def _seed_fixture(self):
        self.roles = {}
        for rname in ("Super Admin", "Company Admin", "IT Manager", "IT Technician", "Employee", "Auditor"):
            r = Role(name=rname, name_ar=rname, is_system_role=True)
            self.db.add(r)
            self.db.flush()
            self.roles[rname] = r

        self.co1 = Company(company_name_ar="شركة أ", company_name_en="Company A", company_code="COA")
        self.co2 = Company(company_name_ar="شركة ب", company_name_en="Company B", company_code="COB")
        self.db.add_all([self.co1, self.co2])
        self.db.flush()

        self.br1 = Branch(company_id=self.co1.id, branch_name="الرياض – العليا", status="Active")
        self.br2 = Branch(company_id=self.co2.id, branch_name="الرياض – العليا", status="Active")
        self.db.add_all([self.br1, self.br2])
        self.db.flush()

        # Tenant 1 Actors across all 6 system roles + Data-Derived Manager hierarchy:
        # mgr_emp (Employee role, has direct report rep_emp, who in turn has indirect report sub_rep_emp)
        # peer_emp (Employee role, unrelated to mgr_emp)
        self.u_super, self.e_super, self.h_super = self._mk_actor("super", "Super Admin", self.co1, self.br1, is_super=True)
        self.u_admin, self.e_admin, self.h_admin = self._mk_actor("cadmin", "Company Admin", self.co1, self.br1)
        self.u_itmgr, self.e_itmgr, self.h_itmgr = self._mk_actor("itmgr", "IT Manager", self.co1, self.br1)
        self.u_tech, self.e_tech, self.h_tech = self._mk_actor("tech", "IT Technician", self.co1, self.br1)
        self.u_audit, self.e_audit, self.h_audit = self._mk_actor("auditor", "Auditor", self.co1, self.br1)

        self.u_mgr, self.e_mgr, self.h_mgr = self._mk_actor("mgr_emp", "Employee", self.co1, self.br1)
        self.u_rep, self.e_rep, self.h_rep = self._mk_actor("rep_emp", "Employee", self.co1, self.br1, manager_id=self.e_mgr.id)
        self.u_subrep, self.e_subrep, self.h_subrep = self._mk_actor("subrep_emp", "Employee", self.co1, self.br1, manager_id=self.e_rep.id)
        self.u_peer, self.e_peer, self.h_peer = self._mk_actor("peer_emp", "Employee", self.co1, self.br1)

        # Tenant 2 Actor
        self.u_t2, self.e_t2, self.h_t2 = self._mk_actor("t2_emp", "Employee", self.co2, self.br2)

        # Seed Assets & Custody for rep_emp and peer_emp
        self.ast_rep = TechnicalAsset(
            company_id=self.co1.id,
            branch_id=self.br1.id,
            assigned_employee_id=self.e_rep.id,
            asset_code="AST-REP-1",
            asset_name="Rep Laptop",
            asset_type="Laptop",
            status="Assigned",
        )
        self.ast_peer = TechnicalAsset(
            company_id=self.co1.id,
            branch_id=self.br1.id,
            assigned_employee_id=self.e_peer.id,
            asset_code="AST-PEER-1",
            asset_name="Peer Laptop",
            asset_type="Laptop",
            status="Assigned",
        )
        self.db.add_all([self.ast_rep, self.ast_peer])
        self.db.flush()

        self.cust_rep = AssetCustody(
            asset_id=self.ast_rep.id,
            company_id=self.co1.id,
            employee_id=self.e_rep.id,
            assigned_by=self.u_admin.id,
            status="Active",
            condition_on_assignment="Good",
        )
        self.cust_peer = AssetCustody(
            asset_id=self.ast_peer.id,
            company_id=self.co1.id,
            employee_id=self.e_peer.id,
            assigned_by=self.u_admin.id,
            status="Active",
            condition_on_assignment="Good",
        )
        self.db.add_all([self.cust_rep, self.cust_peer])

        # Seed Subscriptions: sub_rep allocated to rep_emp, sub_peer allocated to peer_emp
        self.sub_rep = ThirdPartySubscription(
            company_id=self.co1.id,
            branch_id=self.br1.id,
            service_name="M365 E5 Rep",
            provider="Microsoft",
            subscription_type="SaaS",
            billing_cycle="Monthly",
            price=450.0,
            currency="SAR",
            account_email="billing-rep@coa.sa",
            payment_responsible_id=self.e_admin.id,
            status="Active",
            renewal_date=date.today() + timedelta(days=20),
        )
        self.sub_peer = ThirdPartySubscription(
            company_id=self.co1.id,
            branch_id=self.br1.id,
            service_name="Adobe CC Peer",
            provider="Adobe",
            subscription_type="SaaS",
            billing_cycle="Annual",
            price=3600.0,
            currency="SAR",
            account_email="billing-peer@coa.sa",
            payment_responsible_id=self.e_admin.id,
            status="Active",
            renewal_date=date.today() + timedelta(days=60),
        )
        self.db.add_all([self.sub_rep, self.sub_peer])
        self.db.flush()

        self.db.add(
            EmployeeSubscription(
                company_id=self.co1.id,
                subscription_id=self.sub_rep.id,
                employee_id=self.e_rep.id,
                allocated_by=self.u_admin.id,
                status="Active",
            )
        )
        self.db.add(
            EmployeeSubscription(
                company_id=self.co1.id,
                subscription_id=self.sub_peer.id,
                employee_id=self.e_peer.id,
                allocated_by=self.u_admin.id,
                status="Active",
            )
        )

        # Seed Tasks & Tickets for rep_emp, subrep_emp, and peer_emp
        self.task_rep = Task(
            company_id=self.co1.id,
            branch_id=self.br1.id,
            title="Rep Task",
            assigned_to_id=self.e_rep.id,
            assignee_id=self.u_rep.id,
            assigned_by_id=self.u_admin.id,
            priority="High",
            status="Assigned",
        )
        self.task_subrep = Task(
            company_id=self.co1.id,
            branch_id=self.br1.id,
            title="Indirect Report Task",
            assigned_to_id=self.e_subrep.id,
            assignee_id=self.u_subrep.id,
            assigned_by_id=self.u_admin.id,
            priority="Medium",
            status="Assigned",
        )
        self.task_peer = Task(
            company_id=self.co1.id,
            branch_id=self.br1.id,
            title="Peer Secret Task",
            assigned_to_id=self.e_peer.id,
            assignee_id=self.u_peer.id,
            assigned_by_id=self.u_admin.id,
            priority="Low",
            status="Assigned",
        )
        self.db.add_all([self.task_rep, self.task_subrep, self.task_peer])

        self.tck_rep = HelpDeskTicket(
            company_id=self.co1.id,
            branch_id=self.br1.id,
            ticket_number="TCK-REP-001",
            issue_title="Rep VPN Issue",
            issue_description="Rep cannot connect",
            requester_id=self.e_rep.id,
            priority="High",
            status="Open",
            category="Network",
        )
        self.tck_peer = HelpDeskTicket(
            company_id=self.co1.id,
            branch_id=self.br1.id,
            ticket_number="TCK-PEER-001",
            issue_title="Peer Payroll Issue",
            issue_description="Confidential peer issue",
            requester_id=self.e_peer.id,
            priority="Medium",
            status="Open",
            category="Software",
        )
        self.db.add_all([self.tck_rep, self.tck_peer])
        self.db.commit()

    def test_01_self_scope_employee_isolation_and_idor_prevention(self):
        """Regular Employee (`peer_emp`, scope='self') sees ONLY own records and gets 403 on peer IDs."""
        # Assets list & detail IDOR
        assets_res = self.client.get("/api/v1/assets", headers=self.h_peer)
        self.assertEqual(assets_res.status_code, 200)
        asset_ids = [a["id"] for a in assets_res.json()["data"]]
        self.assertEqual(asset_ids, [str(self.ast_peer.id)])
        self.assertEqual(self.client.get(f"/api/v1/assets/{self.ast_peer.id}", headers=self.h_peer).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/assets/{self.ast_rep.id}", headers=self.h_peer).status_code, 403)

        # Custody list & receipt IDOR
        cust_res = self.client.get("/api/v1/custody", headers=self.h_peer)
        self.assertEqual(cust_res.status_code, 200)
        self.assertEqual([c["id"] for c in cust_res.json()["data"]], [str(self.cust_peer.id)])
        self.assertEqual(self.client.get(f"/api/v1/custody/receipt/{self.cust_peer.id}", headers=self.h_peer).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/custody/receipt/{self.cust_rep.id}", headers=self.h_peer).status_code, 403)

        # Tasks list & detail IDOR
        tasks_res = self.client.get("/api/v1/tasks", headers=self.h_peer)
        self.assertEqual(tasks_res.status_code, 200)
        self.assertEqual([t["id"] for t in tasks_res.json()["data"]], [str(self.task_peer.id)])
        self.assertEqual(self.client.get(f"/api/v1/tasks/{self.task_peer.id}", headers=self.h_peer).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{self.task_rep.id}", headers=self.h_peer).status_code, 403)

        # Tickets list & detail IDOR
        tcks_res = self.client.get("/api/v1/tickets", headers=self.h_peer)
        self.assertEqual(tcks_res.status_code, 200)
        self.assertEqual([t["id"] for t in tcks_res.json()["data"]], [str(self.tck_peer.id)])
        self.assertEqual(self.client.get(f"/api/v1/tickets/{self.tck_peer.id}", headers=self.h_peer).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/tickets/{self.tck_rep.id}", headers=self.h_peer).status_code, 403)

        # Employees list, detail & 360 profile IDOR
        emps_res = self.client.get("/api/v1/employees", headers=self.h_peer)
        self.assertEqual(emps_res.status_code, 200)
        self.assertEqual([e["id"] for e in emps_res.json()["data"]], [str(self.e_peer.id)])
        self.assertEqual(self.client.get(f"/api/v1/employees/{self.e_peer.id}", headers=self.h_peer).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/employees/{self.e_peer.id}/profile360", headers=self.h_peer).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/employees/{self.e_rep.id}", headers=self.h_peer).status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/employees/{self.e_rep.id}/profile360", headers=self.h_peer).status_code, 403)

    def test_02_team_scope_manager_visibility_and_assignment_boundaries(self):
        """Data-derived Manager (`mgr_emp`, scope='team') sees self + direct report `rep_emp`, NOT `peer_emp` or indirect `subrep_emp` (default OFF)."""
        # Manager sees direct report's asset, custody, task, ticket, and employee 360
        self.assertEqual(self.client.get(f"/api/v1/assets/{self.ast_rep.id}", headers=self.h_mgr).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/custody/receipt/{self.cust_rep.id}", headers=self.h_mgr).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{self.task_rep.id}", headers=self.h_mgr).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/tickets/{self.tck_rep.id}", headers=self.h_mgr).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/employees/{self.e_rep.id}/profile360", headers=self.h_mgr).status_code, 200)

        # Manager CANNOT view non-team peer's records
        self.assertEqual(self.client.get(f"/api/v1/assets/{self.ast_peer.id}", headers=self.h_mgr).status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{self.task_peer.id}", headers=self.h_mgr).status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/tickets/{self.tck_peer.id}", headers=self.h_mgr).status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/employees/{self.e_peer.id}/profile360", headers=self.h_mgr).status_code, 403)

        # Indirect report `subrep_emp` is DENIED when recursive_team_scope is OFF (default)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{self.task_subrep.id}", headers=self.h_mgr).status_code, 403)

        # Enable recursive_team_scope tenant setting -> Manager can now view indirect report `subrep_emp`
        self.db.add(
            IntegrationConfig(
                company_id=self.co1.id,
                service_name="access_scope",
                display_name="Access Scope Config",
                is_enabled=True,
                status="Active",
                config_data={"recursive_team_scope": True},
            )
        )
        self.db.commit()
        self.assertEqual(self.client.get(f"/api/v1/tasks/{self.task_subrep.id}", headers=self.h_mgr).status_code, 200)

        # Manager CAN create & assign a task to direct report `rep_emp`
        ok_task = self.client.post(
            "/api/v1/tasks",
            json={"title": "Team Assigned Task", "assigned_to_id": str(self.e_rep.id), "priority": "Medium"},
            headers=self.h_mgr,
        )
        self.assertEqual(ok_task.status_code, 200, ok_task.text)

        # Manager CANNOT assign a task to non-team `peer_emp` -> 403
        bad_task = self.client.post(
            "/api/v1/tasks",
            json={"title": "Illegal Cross-Team Task", "assigned_to_id": str(self.e_peer.id), "priority": "Medium"},
            headers=self.h_mgr,
        )
        self.assertEqual(bad_task.status_code, 403)

    def test_03_financial_cost_permission_separation_across_all_roles(self):
        """Costs are stripped for Employee, Manager, and IT Technician, and visible ONLY to Admin, IT Manager, Auditor, Super Admin."""
        # 1. Employee (`rep_emp`): sees only `sub_rep`, and `price`/`currency`/`account_email` are None
        sub_list_emp = self.client.get("/api/v1/subscriptions", headers=self.h_rep).json()["data"]
        self.assertEqual(len(sub_list_emp), 1)
        self.assertEqual(sub_list_emp[0]["id"], str(self.sub_rep.id))
        self.assertIsNone(sub_list_emp[0]["price"])
        self.assertIsNone(sub_list_emp[0]["currency"])
        self.assertIsNone(sub_list_emp[0]["account_email"])
        self.assertEqual(self.client.get(f"/api/v1/subscriptions/{self.sub_peer.id}", headers=self.h_rep).status_code, 403)

        sum_emp = self.client.get("/api/v1/subscriptions/summary", headers=self.h_rep).json()["data"]
        self.assertIsNone(sum_emp["total_monthly_cost"])
        self.assertIsNone(sum_emp["total_annual_cost"])

        # 2. Data-Derived Manager (`mgr_emp`): sees `sub_rep` (team member's subscription), still NO costs
        sub_list_mgr = self.client.get("/api/v1/subscriptions", headers=self.h_mgr).json()["data"]
        self.assertEqual([s["id"] for s in sub_list_mgr], [str(self.sub_rep.id)])
        self.assertIsNone(sub_list_mgr[0]["price"])
        sum_mgr = self.client.get("/api/v1/subscriptions/summary", headers=self.h_mgr).json()["data"]
        self.assertIsNone(sum_mgr["total_monthly_cost"])

        # 3. IT Technician (`tech`): tenant scope (sees both subscriptions), but NO cost permission!
        sub_list_tech = self.client.get("/api/v1/subscriptions", headers=self.h_tech).json()["data"]
        self.assertEqual(len(sub_list_tech), 2)
        self.assertIsNone(sub_list_tech[0]["price"])
        sum_tech = self.client.get("/api/v1/subscriptions/summary", headers=self.h_tech).json()["data"]
        self.assertIsNone(sum_tech["total_monthly_cost"])

        # 4. Company Admin, IT Manager, Auditor, Super Admin: tenant scope AND `can_view_costs=True`
        for hdr in (self.h_admin, self.h_itmgr, self.h_audit, self.h_super):
            subs = self.client.get("/api/v1/subscriptions", headers=hdr).json()["data"]
            self.assertEqual(len(subs), 2)
            self.assertIsNotNone(subs[0]["price"])
            summary = self.client.get("/api/v1/subscriptions/summary", headers=hdr).json()["data"]
            self.assertEqual(summary["total_monthly_cost"], 750.0)
            self.assertEqual(summary["total_annual_cost"], 9000.0)

    def test_04_attachment_and_voice_file_scope_idor_protection(self):
        """Employee A cannot download an attachment or voice note belonging to Employee B's task."""
        up_res = self.client.post(
            "/api/v1/tasks/attachment-upload",
            files={"file": ("evidence.png", b"\x89PNG\r\n\x1a\nFAKEIMAGE", "image/png")},
            headers=self.h_rep,
        )
        self.assertEqual(up_res.status_code, 200, up_res.text)
        att_meta = up_res.json()["data"]
        fname = att_meta["filename"]

        # Bind attachment to `task_rep`
        self.task_rep.attachments = [att_meta]
        self.db.commit()

        # Owner (`rep_emp`), Direct Manager (`mgr_emp`), and Admin (`cadmin`) CAN download -> 200
        self.assertEqual(self.client.get(f"/api/v1/tasks/attachments/{fname}", headers=self.h_rep).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/tasks/attachments/{fname}", headers=self.h_mgr).status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/tasks/attachments/{fname}", headers=self.h_admin).status_code, 200)

        # Peer Employee (`peer_emp`) in same company -> 403 Forbidden
        self.assertEqual(self.client.get(f"/api/v1/tasks/attachments/{fname}", headers=self.h_peer).status_code, 403)
        # Tenant 2 Employee (`t2_emp`) -> 404 Not Found
        self.assertEqual(self.client.get(f"/api/v1/tasks/attachments/{fname}", headers=self.h_t2).status_code, 404)


if __name__ == "__main__":
    unittest.main()
