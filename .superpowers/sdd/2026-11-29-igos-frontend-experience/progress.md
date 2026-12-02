# SDD ledger — plan: docs/superpowers/plans/2026-11-29-igos-frontend-experience.md

BASE: dd601b63b70e2e589300f5e71abf2ba0ca55888f
Workspace: repository checkout on `main`, explicitly authorized by the user.
Ruling: Use the existing checkout on `main` — the user explicitly selected this after the plan's warning; this avoids relocating the user-owned TopNav edit.
Ruling: Preserve the pre-existing `TopNav.tsx` search visibility edit — the user explicitly asked to preserve and integrate it; it aligns the immediate route results with the already permission-filtered debounced results.
Execution helper note: `task-start`, `task-done`, `sdd-workspace`, `task-brief`, and `review-package` are unavailable because the referenced `subagent-driven-development` skill directory is not present. Track tasks and verification directly in this ledger; do not fabricate helper output.

Pre-flight interface: Task 1 produces stable semantic tokens consumed by Tasks 2, 3, and 4 — keep existing token names and compatibility aliases because current components reference them widely.
Pre-flight interface: Task 2 produces the single Request Center navigation destination consumed by Task 3 — preserve `/approvals` compatibility while consolidating its visible entry.
Pre-flight: Task 5 consumes the components and tests from Tasks 1–4; no additional interface conflicts found.
Ruling: Update the active default preset in `lib/themes.ts` and fallback `WorkspaceContext` in Task 1 — the runtime theme is applied from those sources, so CSS-token-only edits would not meet the approved design direction; cost if wrong: changed default appearance could override the expected brand baseline.

Task 1: in_progress
