# Investor Gate OS (IGOS) — Full-System Audit & Phase B Access Model Design

> **Original Developer:** Moataz Qasem (2026) — *IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)*  
> **Scope:** Phase A (Read-Only Multi-Actor Audit: Admin `admin`, Tenant 1 Employee `fahad_igt`, Tenant 2 Employee `fahad_ait` across `390×844`, `768×1024`, `1440×900`) & Phase B (Data-Derived Access Model `scope(user) -> {self, team, tenant}` & Permission Matrix).

---

## 1. Real Benchmarks: API Latency, SQL Query Counts & Mobile Viewport Telemetry

### 1.1 Backend API Benchmarks (Measured via SQLAlchemy Engine Cursor Hook, Warm Cache)

| Endpoint | HTTP | p50 (ms) | p95 (ms) | SQL Queries / Req | Payload (KB) | Root Cause of Bottleneck |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `GET /api/v1/dashboard` | 200 | 414.1 | **432.3** | **389** | 5.75 | Calls `ensure_canonical_five_branches()` write/migration loop on every `GET` + 22 serial count queries |
| `GET /api/v1/employees` | 200 | 396.6 | **439.0** | **351** | 31.14 | Calls `ensure_canonical_five_branches()` on every `GET` + N+1 lazy loads across 306 employees |
| `GET /api/v1/assets` | 200 | 326.4 | **416.8** | **363** | 42.24 | Calls `ensure_canonical_five_branches()` + N+1 on `assigned_employee`, `branch`, `department` (`assets.py:139-143`) |
| `GET /api/v1/custody` | 200 | 66.1 | **76.9** | **41** | 15.95 | N+1 lazy loads per row on `r.asset`, `r.employee`, `r.assigner` (`custody.py:62-69`) |
| `GET /api/v1/tasks` | 200 | 56.4 | **65.1** | 14 | 31.61 | Uses `joinedload`/`selectinload`, but lacks default scope filter when `filter_mode` is omitted |
| `GET /api/v1/tickets` | 200 | 46.5 | **64.5** | 17 | 21.24 | Ad-hoc role check (`tickets.py:421`); misses manager `team` scope |
| `GET /api/v1/employees/{id}/profile360` | 200 | 37.9 | **38.6** | 17 | 3.82 | Fast query execution, but lacks intra-tenant scope guard (any `Employee` gets HTTP 200 for any peer) |
| `GET /api/v1/tasks/summary` | 200 | 30.5 | **31.2** | 12 | 0.22 | 6 separate `.count()` queries instead of a single conditional `CASE WHEN` aggregation |
| `GET /api/v1/subscriptions` | 200 | 21.8 | **25.8** | 5 | 15.40 | Uses `joinedload`, but leaks `price`, `currency`, and all company contracts to regular employees |
| `GET /api/v1/subscriptions/summary` | 200 | 19.5 | **20.0** | 4 | 0.42 | Leaks `total_monthly_cost` (`9,147.5 SAR`) and `total_annual_cost` to regular employees |
| `GET /api/v1/audit` | 200 | 20.9 | **22.9** | 6 | 6.95 | Clean pagination |
| `GET /api/v1/notifications` | 200 | 17.5 | **19.6** | 4 | 9.20 | Clean pagination |

### 1.2 Mobile-First (`390×844`), Tablet (`768×1024`) & Desktop (`1440×900`) Telemetry

| Screen | Viewport | DOM Nodes | Settle / TTI (ms) | `<44px` Targets | Layout / Overflow / Truncation Evidence |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `/` (Dashboard) | `390×844` | 720 | 2,502 | 3 / 21 | `عرض الكل` (`68×16px`), `عرض لوحة المؤشرات` (`220×33px`); renders 0-value blocks for employees |
| `/my-work` | `390×844` | 1,030 | 2,488 | **79 / 91** | Filter chips (`44–70×28px`), ticket action buttons (`56×29px`); renders 6 zero-counter cards (`الكل 0`..`الموافقات 0`) |
| `/tasks` | `390×844` | **4,246** | 1,367 | **68 / 131** | **Dual-DOM bug**: renders BOTH desktop `<table>` and mobile cards (`bodyH: 7150px`), checkboxes (`13×13px`) |
| `/tickets` | `390×844` | 408 | 2,136 | 21 / 28 | Horizontal tab overflow: `لوحة كانبان` clipped at `x=-39px`; chips `28–29px` tall |
| `/assets` | `390×844` | 569 | 2,330 | 5 / 23 | Category pill `أخرى(18)` clipped at `x=-19px`; KPI mismatch (`الكل 69` vs sum `138`) |
| `/custody` | `390×844` | 729 | 1,403 | 7 / 14 | Raw desktop `<table>` overflows horizontally on mobile; hardcoded dark styling in light mode |
| `/subscriptions` | `390×844` | 2,001 | 1,422 | 11 / 38 | Filter chips (`28px` height), `9,147.5 ر.س` wraps across 2 lines on `390px` |
| `/employees` & `/[id]` | `390×844` | 553 / 415 | 1,491 / 6,160 | 12 / 22 | `ملف 360°` link (`70×16px`); English tab labels (`Overview`, `Assets & Custody`); requires deep scrolling |
| All Core Screens | `768×1024` | 307–607 | 2,947–5,400 | 7–21 | Tablet stuck in `390px` mobile shell; hides sidebar, `/employees` KPIs, branch filters, and Excel import/export |

---

## 2. Multi-Role Review — Top 15 Findings (Ranked by Impact / Effort)

| ID | Sev | Lens | Effort | Evidence (Path / Endpoint / Screenshot) | Proposed Fix |
| :--- | :---: | :---: | :---: | :--- | :--- |
| **AUD-01** | **P0** | Security / Architect | **M** | `backend/app/core/rbac.py:161-182`, `assets.py:77`, `custody.py:27`, `employees.py:55,404,421`, `tasks.py:410` (`step_53_shot_1.png`) | **Intra-Tenant Over-Exposure & IDOR:** Regular `Employee` (`fahad_igt`) gets `HTTP 200` on company-wide `/employees` (all 306 staff), peer `/employees/{id}/profile360`, peer `/assets/{id}`, `/custody` (other staff handovers), and `/tasks`. Fix: Implement central `scope(user) -> {self, team, tenant}` filter + ID lookup guard across all list/detail endpoints. |
| **AUD-02** | **P0** | Security / Product | **S** | `backend/app/api/v1/endpoints/subscriptions.py:27,148` (`step_55_shot_1.png`) | **Financial & Cost Leakage:** Regular `Employee` gets `HTTP 200` on `/subscriptions` and `/subscriptions/summary`, exposing company monthly spend (`9,147.5 SAR`), contract prices, and account emails. Fix: Enforce explicit `view_costs` permission separate from scope; strip financial fields for non-privileged viewers and scope employee view to assigned/shared licenses. |
| **AUD-03** | **P0** | Perf / Architect | **S** | `backend/app/services/enterprise_service.py:169-327`, `dashboard.py:49`, `assets.py:98`, `employees.py:73` | **350–389 SQL Queries on Read Endpoints:** `ensure_canonical_five_branches()` runs a multi-table write/migration + `db.commit()` on every `GET /dashboard`, `GET /assets`, and `GET /employees` (`p95 = 416–439ms`). Fix: Gate reconciliation behind an in-memory/Redis per-company TTL check or startup hook, and add `joinedload` on `list_assets` & `list_custody` (cuts queries from `~363` to `<10`). |
| **AUD-04** | **P1** | Security / Product | **M** | `backend/app/api/v1/endpoints/assets.py:195` (`qr_text = f"ASSET:{code}|CID:{cid}"`) | **Predictable Raw-Data QR Codes:** Asset QR codes currently encode plaintext `ASSET:<code>|CID:<company_id>` with no public/viewer-aware resolver, revocation, or scan audit log. Fix: Add `qr_tokens` opaque revocable token resolver at `/q/<token>` (`GET /api/v1/q/{token}`) with 4 viewer tiers (Anonymous, Owner Employee, Admin/Permitted, Subscription QR) + rate limiting + print stylesheet. |
| **AUD-05** | **P1** | UX / Mobile | **M** | `frontend/src/app/my-work/page.tsx`, `frontend/src/app/page.tsx` (`step_8_shot_1.png`, `step_49_shot_1.png`) | **Non-Adaptive Employee Home & Zero-Counter Clutter:** `/my-work` renders 6 zero-counter cards (`الكل 0`..`الموافقات 0`) and lacks a direct "Request Help" button; employee sidebar shows 15 admin modules. Fix: Build adaptive "My Space" where cards render ONLY when populated, keeping "Request help" and "My tasks" always visible as primary actions, and cap mobile bottom nav at 4 items. |
| **AUD-06** | **P1** | UX / Perf | **S** | `frontend/src/app/tasks/page.tsx` (`step_10_shot_1.png`, `4,246` DOM nodes, `7,150px` height) | **Dual-DOM Table + Cards Rendering on Mobile `/tasks`:** Mobile viewport renders both the clipped desktop `<table>` and stacked cards simultaneously, plus pagination `1..5` when total is `0`. Fix: Render mobile cards or desktop table conditionally by breakpoint and hide pagination when `total == 0`. |
| **AUD-07** | **P1** | Product / UX | **M** | `backend/app/models/user.py:54` (`Employee.manager_id`), `frontend/src/components/layout/` | **Missing Data-Derived "My Team" Workspace:** `Employee.manager_id` exists in DB, but managers have no dedicated team view and cannot filter or assign tasks strictly to their direct reports. Fix: Derive `team` scope automatically when `direct_reports_count > 0`, surface "My Team" (members, 1-line status, custody summary without costs, 1-tap assign task), and hide completely for non-managers. |
| **AUD-08** | **P1** | UX / Mobile | **M** | `frontend/src/components/tasks/`, `frontend/src/components/tickets/` (`step_16_shot_1.png`) | **Slow Task Assignment & Multi-Step Ticket Friction:** Mobile `+` FAB on `/tasks` hides Smart Upload/Templates and opens a modal whose submit footer sits below `844px` behind the bottom nav; ticket creation from `/my-work` takes 4+ taps and shows copy-pasted task voice text. Fix: Streamline `<10s` task assignment (Title/Voice/Photo -> Team Assignee -> Due-date chips `Today/Tomorrow/This week/Custom` -> Done) and `<=3` tap ticket creation with preselected user assets. |
| **AUD-09** | **P1** | Security / Telegram | **M** | `backend/app/api/v1/endpoints/telegram.py`, `backend/app/services/telegram_service.py` | **Telegram Webhook Secret, Rate Limiting & Unified Scope:** Telegram bot has rich outbox/linking foundations, but needs strict `X-Telegram-Bot-Api-Secret-Token` webhook verification, rate-limiting on unknown chats, unified `scope(user)` enforcement (zero cost/peer data leakage), multi-photo ticket request flow, and `source=telegram` audit logging on every action. |
| **AUD-10** | **P1** | UX / Mobile | **S** | Across `/my-work` (`79/91`), `/tasks` (`68/131`), `/tickets` (`21/28`), `/employees` (`12/22`) | **Sub-44px Tap Targets on Mobile:** Filter chips (`28px`), pagination arrows (`22×22px`), row checkboxes (`13×13px`), and `ملف 360°` links (`70×16px`) violate the `>=44px` mobile touch target budget. Fix: Apply `min-h-[44px] min-w-[44px]` touch hit-areas to mobile interactive controls. |
| **AUD-11** | **P2** | UX / Admin | **S** | `frontend/src/app/employees/[id]/page.tsx` (`step_28_shot_1.png`, `6,160ms` load) | **Employee 360 Not Scannable in 5 Seconds:** Admin must scroll and switch across 5 English-labeled tabs (`Overview`, `Tasks`, `Assets & Custody`, `Tickets`, `History`) to understand an employee's footprint. Fix: Add a top summary strip (assets, licenses, open tasks, responsibilities), a "Responsible For" block (managed assets/areas/direct reports), current items first, and collapsed history in Arabic. |
| **AUD-12** | **P2** | UX / Mobile | **M** | `frontend/src/components/tasks/SmartUploadActionModal.tsx`, `tickets.py` | **Fragmented Attachment Uploaders:** Task attachments, voice notes, and ticket files use separate upload UIs without camera capture (`capture="environment"`), client-side image downscaling, per-file progress bars, or retry-on-failure. Fix: Extract one shared `AttachmentUploader` component backed by the existing attachment endpoints. |
| **AUD-13** | **P2** | UX / Mobile | **S** | `frontend/src/app/custody/page.tsx`, `frontend/src/app/tickets/page.tsx`, `frontend/src/app/assets/page.tsx` | **Mobile Horizontal Overflow & Clipped Tabs:** `/custody` renders a wide desktop `<table>` clipping `حالة العهدة` offscreen and hardcodes dark classes; `/tickets` clips `لوحة كانبان` (`x=-39px`); `/assets` clips `أخرى(18)` (`x=-19px`). Fix: Responsive mobile card layout for `/custody` using theme tokens + proper RTL horizontal scroll containers for filter strips. |
| **AUD-14** | **P2** | UX / Responsive | **S** | `frontend/src/app/settings/page.tsx`, `frontend/src/app/employees/page.tsx` (`768×1024`) | **Hidden Admin Controls on Mobile (`390px`) & Tablet (`768px`):** `/settings` hides all 9 Admin Settings cards (including Telegram integration) on mobile; `768px` tablet hides sidebar and `/employees` filters/export. Fix: Expose Admin Settings hub cards on mobile for admins and enable tablet collapsible sidebar at `md:` (`768px`). |
| **AUD-15** | **P2** | QA / UX | **S** | `frontend/src/app/assets/page.tsx` (`الكل 69` vs `138`), `frontend/src/app/employees/[id]/page.tsx` | **Asset Category Count Mismatch, Unlocalized Chips & 403 Infinite Spinner:** `/assets` `الكل` count (`69`) disagrees with category sum (`138`); cross-tenant `403` on `/employees/[id]` leaves an infinite spinner; English status/role chips leak into Arabic views. Fix: Compute category counts from the same scoped query, render explicit 403/404 error state, and localize all role/status badges. |

---

## 3. Recommended High-Value Features for KSA Enterprises

1. **Digital Custody Handover & Clearance Sign-Off (`إخلاء طرف واستلام عهدة رقمي`):** One-tap employee acknowledgment (with timestamp, IP, and optional photo of device condition) when receiving or returning an asset—mandatory for Saudi Labor Law (Qiwa/Mudad) onboarding and final exit clearance.
2. **Proactive Warranty & Commercial License Expiry Digest (`تنبيهات انتهاء الضمانات والتراخيص`):** Automated 30/14/7-day Telegram + in-app digest to IT/Procurement owners before vendor renewals or hardware warranties lapse, preventing unplanned service outages.
3. **1-Tap Process Templates with Subtask Auto-Expansion (`قوالب العمليات التلقائية`):** Pre-built KSA enterprise templates (*تعيين موظف جديد*, *إخلاء طرف موظف*, *تسليم جهاز محمول*) that automatically spawn subtasks across IT/HR while showing the requester a single unified progress bar.

---

## Appendix — Phase B: Data-Derived Access Model & Permission Matrix Design

### B.1 Central Data-Derived Scope Function (`backend/app/core/scope.py`)

No manual `"Manager"` role is added. Every authenticated request resolves an immutable `ScopeContext` derived strictly from database relationships:

```python
@dataclass(frozen=True)
class ScopeContext:
    user_id: uuid.UUID
    employee_id: Optional[uuid.UUID]
    company_id: uuid.UUID
    level: Literal["self", "team", "tenant"]   # Primary data visibility tier
    team_employee_ids: FrozenSet[uuid.UUID]    # Direct reports (or recursive if tenant setting ON)
    can_view_costs: bool                       # Explicit financial permission, NEVER granted by scope
    effective_roles: FrozenSet[str]
```

1. **Resolution Rules (`resolve_scope_context(db, current_user, company_id)`):**
   - **`tenant` scope:** User has `is_superadmin == True` or active company role in `{"Super Admin", "Company Admin", "IT Manager", "IT Technician", "Auditor"}`.
   - **`team` scope:** User does not have `tenant` scope, has a valid `current_user.employee_id`, and `db.query(Employee.id).filter(Employee.company_id == company_id, Employee.manager_id == current_user.employee_id, Employee.is_deleted == False)` returns $\ge 1$ direct report.
     - *Optional Tenant Setting:* `Company.settings_json["recursive_team_scope"]` (default `False`). When `True`, resolves indirect reports via a bounded recursive CTE (max depth 10, cycle-safe).
   - **`self` scope:** All other authenticated users (restricted strictly to their own `employee_id` / `user_id` records).
2. **Explicit Financial & Cost Guard (`can_view_costs`):**
   - Granted **only** when the user holds explicit permission `GranularPermission.FINANCE_VIEW_COSTS` (mapped to `Super Admin`, `Company Admin`, `IT Manager`, `Auditor`).
   - **Never** granted by `self`, `team`, or `IT Technician` operational scope. When `can_view_costs == False`, serializers strip/mask `price`, `cost`, `total_monthly_cost`, `total_annual_cost`, `purchase_price`, and billing emails.
3. **Single Central Query Filter & IDOR Record Guard:**
   - **`apply_scope_filter(query, model, ctx: ScopeContext)`** is called by **every** list/summary endpoint (`TechnicalAsset`, `AssetCustody`, `ThirdPartySubscription`, `HelpDeskTicket`, `Task`, `Employee`, `AuditLog`):
     - `TechnicalAsset`: `tenant` -> all company assets; `team` -> `assigned_employee_id IN (self ∪ team_employee_ids)`; `self` -> `assigned_employee_id == ctx.employee_id`.
     - `AssetCustody`: `tenant` -> all company custody; `team` -> `employee_id IN (self ∪ team_employee_ids)`; `self` -> `employee_id == ctx.employee_id`.
     - `ThirdPartySubscription`: `tenant` -> all company subscriptions; `team` / `self` -> subscriptions where employee has an active `EmployeeSubscription` seat OR `assigned_owner_id == ctx.employee_id` OR `is_shared_service == True` (always with `price`/`cost` stripped unless `ctx.can_view_costs`).
     - `HelpDeskTicket`: `tenant` -> all company tickets; `team` -> `requester_id IN (self ∪ team_employee_ids)`; `self` -> `requester_id == ctx.employee_id`.
     - `Task`: `tenant` -> all company tasks; `team` -> `assigned_to_id IN (self ∪ team_employee_ids)` or `assigned_by_id == ctx.user_id` or `assignee_id == ctx.user_id`; `self` -> `assigned_to_id == ctx.employee_id` or `assignee_id == ctx.user_id` or `assigned_by_id == ctx.user_id` or active `TaskParticipant`.
     - `Employee`: `tenant` -> all company employees; `team` -> `id IN (self ∪ team_employee_ids)`; `self` -> `id == ctx.employee_id`.
   - **`assert_record_scope(record, ctx: ScopeContext, action="view")`**: Called on **every** single-ID lookup (`GET/PUT/POST/DELETE /{id}`, `/profile360`, `/attachments/{filename}`, `/q/{token}`, Telegram callback actions). Raises `HTTP 403/404` on mismatch to eliminate IDOR.

### B.2 Resource × Actor Permission Matrix

| Resource | Action | Employee (`scope = self`) | Manager (`scope = team`, via `manager_id`) | Admin / IT Staff (`scope = tenant`) | Cost / Financial Permission (`can_view_costs`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Assets** | `view` / `create` / `edit` / `assign` | **View:** Own assigned assets only<br>**Create/Edit/Assign:** No | **View:** Own + direct reports' assigned assets (summary)<br>**Create/Edit/Assign:** No | **View:** All tenant assets<br>**Create/Edit/Assign:** Yes | Purchase cost / value hidden unless `can_view_costs=True` |
| **Custody** | `view` / `create` / `edit` / `assign` | **View:** Own custody & handover history<br>**Acknowledge:** Own active handover | **View:** Own + direct reports' custody summary<br>**Create/Edit/Assign:** No | **View/Create/Edit/Assign:** All tenant custody records | Financial liability values hidden unless `can_view_costs=True` |
| **Subscriptions** | `view` / `create` / `edit` / `assign` | **View:** Own assigned seats + shared services (provider, URL, renewal date; **no prices**) | **View:** Own + team seat allocations (**no prices**)<br>**Create/Edit/Assign:** No | **View/Create/Edit/Assign:** All tenant subscriptions & seats | `price`, `monthly_cost`, `annual_cost` visible **only** with `can_view_costs=True` |
| **Tickets** | `view` / `create` / `edit` / `assign` | **View:** Own submitted tickets<br>**Create:** Yes (`<=3` taps)<br>**Edit:** Comment / reopen own | **View:** Own + direct reports' tickets<br>**Create:** Yes<br>**Approve:** Team ticket approvals | **View/Create/Edit/Assign:** All tenant tickets | SLA financial penalties hidden unless `can_view_costs=True` |
| **Tasks** | `view` / `create` / `edit` / `assign` | **View:** Own assigned/created/participating tasks<br>**Create:** Personal task<br>**Edit:** Status/comment on own | **View:** Own + direct reports' tasks<br>**Create & Assign:** To direct reports (`team_employee_ids`) only<br>**Approve:** Review team tasks | **View/Create/Edit/Assign:** All tenant tasks & templates | Project budget fields hidden unless `can_view_costs=True` |
| **Employees & 360°** | `view` / `create` / `edit` / `assign` | **View:** Own profile only (`403` on peer IDs) | **View:** Own profile + direct reports in "My Team" summary (`403` on non-team peers) | **View/Create/Edit/Assign:** Full directory & Employee 360° | Salary / HR compensation never exposed without HR/Finance grant |
| **Attachments & Smart QR** | `view` / `create` | **View:** Attachments on own tasks/tickets; own asset QR details + "Report problem" | **View:** Attachments on team tasks/tickets; team asset QR custody summary (no cost) | **View/Create/Rotate:** Full QR details, history, token rotation | Cost & remaining contract price on QR visible **only** with `can_view_costs=True` |
| **Activity / Audit** | `view` | **View:** Activity timeline on own tasks/tickets only | **View:** Activity timeline on team tasks/tickets | **View:** Full tenant audit log (`source=web\|telegram\|qr`) | Financial audit diffs masked unless `can_view_costs=True` |

### B.3 Mandatory Negative IDOR & Isolation Test Suite (`backend/tests/test_phase_b_scope_idor.py`)
1. **Cross-Tenant IDOR:** Tenant 2 employee (`fahad_ait`) requests Tenant 1 asset, custody, subscription, task, ticket, employee 360, attachment, or QR token -> `403 Forbidden` / `404 Not Found`.
2. **Intra-Tenant Peer IDOR (`self` vs `peer`):** Employee A (`fahad_igt`) requests Employee B's (`saud_igt`) asset by ID, custody list, task by ID, ticket by ID, attachment file, or `/employees/{peer_id}/profile360` -> `403 Forbidden` / `404 Not Found`.
3. **Manager Boundary Enforcement (`team` vs `non-team`):** Manager M can view and assign tasks to Direct Report D (`200 OK`), but requesting or assigning a task to Non-Team Employee X returns `403 Forbidden`.
4. **Financial Stripping Enforcement:** Employee A and Manager M querying `/api/v1/subscriptions`, `/api/v1/assets`, or `/api/v1/q/{token}` receive `null` / omitted cost fields (`price`, `total_monthly_cost`, `total_annual_cost`).
5. **QR Library Reuse Note (for Phase C.5 Approval):** `qrcode` is already imported in `backend/app/api/v1/endpoints/assets.py:64` (and listed in backend dependencies); zero new packages are required.
