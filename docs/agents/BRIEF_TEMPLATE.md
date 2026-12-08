# <ID> — <title>

**Role:** team lead (follow `docs/agents/LEAD.md`)
**Team:** Design | Engineering (+ Security / QA when required)
**Design:** `docs/design/<design-ID>/` (Engineering tasks that build a designed screen) or "none"
**Issue:** #<N> (`DaiYukichi/DevForge`)
**Branch / worktree:** `feat/<ID>-<slug>` at `<absolute worktree path>`
**Task folder:** `/Users/marioderoux/Documentos/Proyectos/DevForge/.agents/tasks/<ID>/` — write `REPORT.md` here

## Why
One or two sentences: the user, the problem, the requirement it implements (from `docs/REQUIREMENTS.md`).

## What
The change in product terms. Screens, roles and states it affects.

## Read first (and only)
- `path/to/file` — why it matters
- Requirements § — the rule it implements

## Scope
- In: …
- Out: … (don't touch)

## Acceptance criteria
1. Observable, testable statement (role X does Y → sees Z).
2. …
3. `uv run mypy src` and `uv run pytest` pass; new logic has tests.

## Constraints
- Migration number: `NNN` (or "no migrations")
- No new dependencies / allowed: …
- Security review: required / not required
- Worker budget: up to N workers, 3 retries each
- Models: lead … · workers … (default: see `docs/agents/ORCHESTRATOR.md`)
