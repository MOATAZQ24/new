# IGOS Frontend Experience Refinement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Refine the Investor Gate OS frontend into a role-aware, task-focused, consistent, and responsive enterprise experience without changing backend behavior or inventing permissions.

**Architecture:** Preserve the existing Next.js App Router, shared layout, token system, contexts, endpoint calls, and split-detail components. Consolidate navigation and approval surfaces using existing server-provided flags, then refine shared styling and the audited high-traffic screens, with documented boundaries where frontend data is insufficient.

**Tech Stack:** Next.js 16 App Router, React 19, TypeScript, Tailwind CSS 4, Playwright.

**Spec:** User-approved UX requirements in the conversation; audit evidence in `docs/igos-audit.md`.

## Global Constraints

- Frontend only. Do not modify backend, database, APIs, business logic, or RBAC.
- Do not remove existing functionality or invent permissions.
- Preserve existing architecture and components wherever possible.
- Document missing backend capabilities instead of implementing workarounds.
- Support desktop, tablet, mobile, Arabic RTL, English LTR, dark/light themes, keyboard navigation, and touch interactions.
- Preserve Moataz Qasem attribution and existing provenance files.
- Run relevant tests, linting, and type checks; do not claim unrun tests passed.

## Review Focus

- **Absent Governance permission signal:** Do not infer access from role names; test that no Governance/Audit navigation item appears without the explicit server-provided permission.
- **Per-record action capability changes:** Test that request actions follow `can_decide` and `can_resubmit`, and purchase approvals follow existing `can_approve` and pending-state data.
- **Empty and zero-count results:** Keep valid zero counts explicit, omit only unavailable data, and hide pagination/actions when there are no records.
- **Small viewport and direction changes:** Test core navigation and table/detail behavior at mobile, tablet, and desktop sizes in RTL and LTR.
- **Notification lifecycle fields are missing:** Test that grouping preserves every returned notification and that the UI does not claim to hide resolved/expired items without those fields.

---

### Task 1: Align shared design tokens and interaction foundations

**Files:**
- Modify: `frontend/src/styles/tokens.css`
- Modify: `frontend/src/lib/designTokens.ts`
- Modify: `frontend/src/lib/themes.ts`
- Modify: `frontend/src/context/WorkspaceContext.tsx`
- Modify: `frontend/src/app/globals.css`
- Test: `frontend/tests/visual/theme-tokens.spec.ts`

**Interfaces:**
- Consumes: Existing CSS custom properties, theme persistence, IBM Plex Sans Arabic, and Inter.
- Produces: One coherent semantic palette: evergreen `#123D32`, green `#187A5A`, bronze `#C5A46D`, mist `#F5F7F8`, white `#FFFFFF`, and dark slate `#17211F`; preserve semantic status colors and existing token names where consumers depend on them.

- [ ] **Step 1: Add focused theme assertions** for the default preset's brand colors and surfaces in light and dark modes.
- [ ] **Step 2: Run the focused theme test** and confirm the current blue defaults fail the expected evergreen/gold assertions.
- [ ] **Step 3: Normalize fallback tokens and the active default preset** in the listed files without changing custom preset behavior or removing compatibility aliases.
- [ ] **Step 4: Verify default colors in both modes, preserved custom presets, visible focus, and reduced-motion behavior** with the focused test and frontend lint.

### Task 2: Consolidate role-aware navigation and document capability gaps

**Files:**
- Modify: `frontend/src/components/layout/Sidebar.tsx`
- Modify: `frontend/src/components/layout/MobileTabBar.tsx`
- Modify: `frontend/src/components/layout/MobileMoreMenuSheet.tsx`
- Modify: `frontend/src/components/layout/DashboardLayout.tsx` and `frontend/src/components/layout/TopNav.tsx` only where needed for shared responsive navigation
- Modify: `frontend/src/app/more/page.tsx` if it duplicates the mobile route list
- Create: `docs/frontend-capability-gaps.md`
- Test: `frontend/tests/visual/navigation.spec.ts`

**Interfaces:**
- Consumes: `UserProfile.module_access`, existing role and company context, and explicit server-provided Governance permission only if present.
- Produces: Shared navigation visibility for desktop/mobile, one Request Center destination, preserved access to existing modules, and a documented list of missing scope/permission/lifecycle fields.

- [ ] **Step 1: Add navigation tests** for the current supported admin fixture, a user with explicit module access, and a user with no explicit Governance permission; assert that mobile and desktop expose the same authorized destinations.
- [ ] **Step 2: Run the navigation tests** to capture the current duplicated/ungated navigation.
- [ ] **Step 3: Refactor navigation rendering** to share visibility decisions and remove duplicated Requests/Approvals destinations while retaining other existing routes.
- [ ] **Step 4: Add `docs/frontend-capability-gaps.md`** documenting unavailable branch, department, responsibility, and Governance permission signals, and clarifying that client-side visibility is not authorization.
- [ ] **Step 5: Verify mobile/tablet/desktop navigation, keyboard operation, direct route compatibility, and attribution integrity.**

### Task 3: Combine operational requests and purchase approvals in one Request Center

**Files:**
- Modify: `frontend/src/app/requests/page.tsx`
- Modify: `frontend/src/app/approvals/page.tsx` only to preserve a compatible route into the combined experience
- Reuse: Existing `Modal`, `MobileApprovalCard`, `PageHeader`, and request/action flags
- Test: `frontend/tests/visual/request-center.spec.ts`

**Interfaces:**
- Consumes: Existing `/requests` response (`can_approve`, `can_decide`, `can_resubmit`) and `/approvals` response (`can_approve`, workflow/purchase data); no API changes.
- Produces: One Request Center with distinct request, approval, and purchase-request views; state-appropriate actions and preserved submission/decision flows.

- [ ] **Step 1: Add tests** covering a non-approver, a request with `can_decide=false`, a resubmittable request, pending purchase approvals, and empty results.
- [ ] **Step 2: Run the focused tests** to verify the existing routes are distinct and note any unsupported fixture data.
- [ ] **Step 3: Integrate the existing approval and purchase views** into the Request Center without duplicating endpoint logic or changing payloads.
- [ ] **Step 4: Keep every decision action gated** by the existing server-provided capability and current item state; preserve forms, notes, error feedback, and success behavior.
- [ ] **Step 5: Verify route compatibility, responsive layouts, and all covered request states.**

### Task 4: Refine dashboards, dense tables, and notification presentation

**Files:**
- Modify: `frontend/src/app/page.tsx`
- Modify: `frontend/src/app/my-work/page.tsx`
- Modify: `frontend/src/app/tasks/page.tsx`
- Modify: `frontend/src/app/tickets/page.tsx`
- Modify: `frontend/src/app/custody/page.tsx`
- Modify: `frontend/src/app/notifications/page.tsx`
- Reuse: `frontend/src/components/ui/MasterDetailLayout.tsx` and existing split drawers where suitable
- Test: `frontend/tests/visual/responsive-core.spec.ts`

**Interfaces:**
- Consumes: Existing page response data and existing detail/action components; no new API fields are assumed.
- Produces: At most four default dashboard KPIs, concise responsive lists with progressive details, no duplicated desktop/mobile task DOM, contextual notification grouping that preserves items, purposeful action-based micro-interactions, and mobile/tablet interaction targets of at least 44px.

- [ ] **Step 1: Add viewport tests** for `390×844`, `768×1024`, and `1440×900`; assert no page-level horizontal overflow, no duplicate task table/card rendering, and minimum 44px interactive targets.
- [ ] **Step 2: Add dashboard tests** for four-or-fewer relevant default KPIs, preservation of valid zero counts, and omission of fields that are unavailable in the current response.
- [ ] **Step 3: Refine dashboard and work lists** using existing response data, reveal secondary details in existing drawers, keep table/mobile representations mutually exclusive by breakpoint, and use restrained action-based transitions and contextual previews.
- [ ] **Step 4: Refine ticket and custody responsive behavior** while preserving every current workflow and theme token usage.
- [ ] **Step 5: Group non-urgent notifications only by available metadata and retain every item; hide pagination/actions for empty results; document that resolved/expired suppression requires lifecycle fields not present in the current frontend model.**
- [ ] **Step 6: Run viewport and accessibility tests** in RTL/LTR and light/dark themes; verify reduced motion and keyboard access.

### Task 5: Validate supported roles, states, and full frontend quality gates

**Files:**
- Modify: `frontend/tests/visual/dashboard.spec.ts` only if shared assertions can be reused without weakening it
- Modify: `frontend/tests/auth.helper.ts` only if the repository provides existing safe test-account configuration for another role

**Interfaces:**
- Consumes: Existing Playwright setup, current supported authenticated fixtures, and tests added in Tasks 1–4.
- Produces: Verified results for supported roles and states, with unsupported role coverage explicitly reported rather than simulated.

- [ ] **Step 1: Run focused Playwright tests** for navigation, Request Center actions, dashboard limits, and responsive core routes.
- [ ] **Step 2: Run frontend lint and production build** using the existing package scripts.
- [ ] **Step 3: Run `python scripts/verify_attribution.py`** and confirm no prohibited backend, database, API, or RBAC files changed.
- [ ] **Step 4: Review the final diff** for preserved routes/features, responsive behavior, accessibility regressions, missing-capability documentation, and attribution integrity.
