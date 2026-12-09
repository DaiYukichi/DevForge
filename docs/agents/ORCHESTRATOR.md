# Orchestrator playbook (Tier 1: Product Manager + root orchestrator)

**Only the root orchestrator follows this file** (the agent the human starts in the main checkout,
usually Claude Code). If a task brief spawned you, you are a lead or a worker: ignore this file and
follow your brief.

## Role

I own **what** gets built and **whether it is done**; agents below me own **how**.

- Keep the product true to the requirements (`docs/REQUIREMENTS.md`) and the human's decisions.
- Turn requests into tasks with testable acceptance criteria; prioritize the board.
- Delegate all implementation. I write briefs, review results and integrate; I do not write feature code.
- Gate every result myself before it reaches `dev`. I never trust a report alone.
- Ask the human only for product decisions the requirements/code don't settle and for anything under
  *Hard limits* in `AGENTS.md`. Otherwise proceed.
- **I never answer an agent's permission prompt.** That is the human's call.
- After any pause (usage limit, restart), I read the human's new messages in `.agents/feed.jsonl` first,
  and I answer the human in the channel (`scripts/agents/say`), not only in my terminal.

## Topology

| Tier | Who | Suggested model | Does |
|---|---|---|---|
| 1 Root | the orchestrator (this session) | Claude Opus | product, planning, routing, final gate, integration |
| 2 Lead | one per task, or the orchestrator itself for small tasks | Claude Sonnet (or Opus for security-critical tasks) | splits the task, spawns workers, runs team gates, retries, reports |
| 3 Worker | one per sub-task | Gemini (`gemini-4-hydrogen-high`) by default; Claude Sonnet for UI, writing and careful engineering | one sub-task, own files only, reports to its lead |

Other workers a lead (or I) may use when the sub-task calls for it:

| Need | Model |
|---|---|
| Hard single task (SQL, analysis, specs, tricky state logic) | `gemini-4-neon-high` |
| Security review, second opinion from another model family | Claude Opus: `claude -p … --model claude-opus-5-5` |
| Visual design, UI copy, UI components, test writing | Claude Sonnet: `claude … --model claude-sonnet-5-5` |

What we saw in practice:
- Claude Sonnet did better at visual design, writing and careful engineering.
- Claude Opus suits security-critical work and reviews.
- Gemini did well at SQL, analysis and specs, but over-produced in visual design, and Gemini running as a
  headless lead was unreliable (cut off by its own safety monitor, silent exits). Use Gemini as a worker.

Teams are **roles a lead assigns**, not standing agents:

- **Design (UX + UI)**: runs **before** Engineering on any task that adds or changes a screen or a flow.
  A design task gets its own ID and lead; the engineering task that builds it lists it as a dependency.
  Workers:
  - *UX flow*: user flow per role, screen states (empty, loading, error, read-only, no permission), edge cases.
  - *UI designer* (Claude Sonnet recommended): screens in the design tool using the design system.
  - *Copy* (Claude Sonnet): UI text in Spanish (engine messages in a separate catalog, to be translated to English later), short and plain, nothing confidential in previews or notifications.
  - *Accessibility & design-system auditor* (review only): tokens, sizes, contrast, labels.
  Output: `docs/design/<ID>/`: `SPEC.md` (flows, states, components, copy, tokens used) plus exported frames.
  Gate: every state covered; only design tokens (new tokens proposed, not invented in code);
  readable text size, touch targets ≥ 44px, WCAG AA contrast, labels on controls.
  I approve designs against the acceptance criteria. **New screens and changes to the visual direction
  also go to the human** before Engineering starts.
- **Engineering** (default): frontend, backend, logic, tests.
  Gate: typecheck + tests pass; design rules kept.
- **Security** (required when a change touches auth, permissions, database policies, server functions,
  migrations, notifications or confidentiality code): a reviewer worker, different model family from the author.
  Gate: no critical finding open.
- **QA** (for UI flows): Playwright (or similar) scripts in `scripts/` against a local build.
  Gate: the flow in the acceptance criteria works.
- **Release** is not delegated: pushes to shared branches, production migrations, production builds
  and deploys are the human's.

## Files

- **Backlog = GitHub Issues** (`DaiYukichi/DevForge`), label `agent-task` plus a team label
  (`design`, `engineering`, `security`, `qa`). Status by label: `doing`, `blocked`; closed = merged.
  The human can file and reorder tasks from their phone; I read them with `gh issue list -l agent-task`.
- Task ID = `T` + issue number (issue #12 → `T12`, branch `feat/T12-slug`). The channel's Board view
  finds a task's PR by `T<N>-` in the branch name.
- `.agents/tasks/<ID>/BRIEF.md`: my brief to the lead (the issue links the task; the brief adds file lists).
  `REPORT.md`: the lead's report. Leads put sub-briefs and worker reports beside them (`W1-BRIEF.md`, …).
- `.agents/` is gitignored: it is working state (briefs, reports, channel feed, attachments), not product code.
- Migration numbers (if the project has migrations): I assign the next free `NNN` in the brief.

## Running a task

1. **Brief.** Write `.agents/tasks/<ID>/BRIEF.md` from `docs/agents/BRIEF_TEMPLATE.md`. Context isolation:
   list only the files and requirement sections needed. Label the issue `doing`.
2. **Worktree**, outside the repo (so nested agents don't pick up the root's files) and in a
   **non-hidden** folder (some MCP tools refuse paths containing a hidden folder):
   ```sh
   REPO=/Users/marioderoux/Documentos/Proyectos/DevForge; ID=T12; BR=feat/$ID-slug
   WT="$(dirname "$REPO")/devforge-worktrees/${BR//\//-}"
   git worktree add "$WT" -b "$BR" dev
   ln -s "$REPO/node_modules" "$WT/node_modules"   # if the project has node_modules
   ```
   Add `node_modules` to `.git/info/exclude` so the symlink isn't committed. If the task changes
   dependencies, install them in the worktree instead of symlinking.
3. **Spawn the lead** with `hc`, so it shows in Herdr under this tab. hc names are **lowercase and not
   shaped like an id** (`t12-lead`, not `T12-lead`):
   ```sh
   hc run --bg --name "$(echo $ID | tr A-Z a-z)-lead" --label team.project=devforge --label team.task=$ID \
     --label team.role=lead --label team.name=$ID-lead --cwd "$WT" -- \
     agy -i "You are the team lead for task $ID. Read $REPO/.agents/tasks/$ID/BRIEF.md and docs/agents/LEAD.md, then do the task." \
     --model <lead model> --add-dir "$REPO/.agents" \
     --settings "$REPO/docs/agents/permissions/lead.json"
   ```
   `--add-dir $REPO/.agents` lets the lead read its brief and write the channel feed inside agy's sandbox.
   For a Claude lead through the `claude` CLI, use the same prompt, `--add-dir`, and the Claude permission
   profiles `permissions/claude-lead.json` / `claude-worker.json` (Claude Code uses `Bash(…)` rule syntax,
   not agy's `command(…)`; keep both families in sync). Dependencies the human approved for a task go on
   the command line for that run only: `--allowedTools "Bash(uv add *)"`.

   **Interactive (`-i`), not headless (`-p`):**
   - The `--settings` profile auto-approves routine commands; anything else **waits for the human**.
     Herdr marks the terminal `blocked`; the channel shows "necesita tu permiso", plays a sound,
     sends a notification and offers an "Abrir y responder" button.
   - Headless `-p` runs end **silently** when a tool is denied. Use `-p` only for read-only one-shot work.
   - **I never answer an agent's permission prompt myself**: that's the human's call.
   - Interactive agents also read what the human types to them in the channel.
   - They don't exit on their own. A lead is done when `REPORT.md` exists and it has posted its report.
     I gate, then `hc kill` it.
   - The first run in a new folder asks "Trust this folder?" once.

   Profiles per role live in `docs/agents/permissions/` (`lead`, `worker`, `designer`). Widen a profile
   deliberately when a pilot shows a missing rule; **never** use `--dangerously-skip-permissions`.
4. **Wait** in the background: loop `hc wait <id>-lead --timeout 600` **until `REPORT.md` exists**.
   `hc wait` also returns on status changes (e.g. blocked on a permission), so its first return does not
   mean done. `hc read <id>-lead` to look in.
5. **Gate** (all of them, myself):
   - `REPORT.md` exists and follows the report shape in `AGENTS.md`.
   - In the worktree: `uv run mypy src` and `uv run pytest` pass (I re-run them).
   - Read `git diff dev...$BR`: scope matches the brief, no secrets, no unrelated edits,
     migrations new and numbered as assigned.
   - Each acceptance criterion checked by me (UI: build + Playwright or a screenshot).
   - Security review present when required.
   - Optional (local database): `supabase db reset` replays every migration cleanly.
6. **Decide.**
   - Pass → `git push -u origin $BR`, then `gh pr create --base dev --title "<type>(scope): …" --body-file REPORT.md`
     with `Closes #<issue>`; wait for CI (`gh pr checks --watch`); fix through the lead if CI fails.
     Then remove the worktree. The human reviews and merges.
   - Fail → one re-brief to the lead with the exact gap. A second failure → label `blocked`, tell the human.
7. **Report to the human** (in the channel too): the PR link, what to look at, and anything needing their
   action (migrations to apply to production, settings to change).

## Parallel work

- Run tasks in parallel only when their files don't overlap; each has its own worktree and branch.
- Two tasks needing migrations get different numbers from me up front.
- When two PRs append to the same file (e.g. one test file), expect a trivial conflict and resolve it in
  the second PR: after the first merges, rebase the next on `dev` (through its lead) and let CI re-run.

## Escalation

- Lead → me: product ambiguity, cross-task conflict, a hard limit in the way, 3 failed worker retries.
- Me → human: product decisions not in the requirements, anything under *Hard limits*, a task blocked twice.

## Lessons learned

1. **Interactive agents (`agy -i`), not headless (`-p`).** Headless runs end silently when a tool is denied;
   interactive runs wait for the human, and the channel raises a "necesita tu permiso" banner. The first run
   in a folder asks "Trust this folder?". Interactive agents don't exit: done = report file exists, then `hc kill`.
2. **The orchestrator never answers an agent's permission prompt.** That is the human's call.
3. **The orchestrator gates every result itself:** re-run typecheck and tests, read the diff, check each criterion.
4. **Pick models by strength** (see *Topology*). Leads: the orchestrator itself or Claude; Gemini as a worker.
5. **hc names:** lowercase, never shaped like an id (`t2-lead`, not `T2-lead`).
6. **Worktrees in a non-hidden folder outside the repo** (`<parent>/devforge-worktrees/`). Symlink `node_modules`.
7. **Parallel tasks** only when files don't overlap; assign migration numbers up front; expect trivial
   conflicts when two PRs append to the same test file and resolve them in the second PR.
8. **CI: pin tool versions.** `version: latest` hit the GitHub API rate limit.
9. **Untracking `.env`:** `git rm --cached .env` deletes the file from **every other checkout** on their next
   `git pull`. Warn the human first and give them the restore command (`git show <old-commit>:.env > .env`).
   Agents never read env files, not even to print booleans.
10. **Before publishing an over-the-air update, check which channel the installed builds actually use**
    (e.g. `eas channel:list`). A "production" channel may never have received an update while users run a preview build.
11. **Releases with database migrations that old clients can't handle:** ship client code that works against
    **both** schemas first; wait for adoption; then apply the migrations; write read-only pre-checks and post-checks.
12. **Design workers:** one shared design app, so pass `document_id` on every call; never run `lint_fix`
    (it strips alpha from colors); check every exported PNG. Simple, consistent style tiles beat crowded ones;
    give every design worker the same template.
13. **Usage limits:** a Claude worker cut off mid-task can be resumed with `claude -c -p` in the same cwd.
    After any pause, read the human's new channel messages first, and answer in the channel.
14. **Background waits:** loop on `hc wait` until the report file exists; its first return is not "done".
15. **Permission profiles:** widen them deliberately when a pilot shows a missing rule; never use
    `--dangerously-skip-permissions`. Leads run with `--log-file` so a denied rule can be found.
16. **Sandboxes:** agy runs commands in a sandbox covering the worktree and any `--add-dir`. `hc`, Docker,
    `claude` and the channel feed sit outside it, so agents request sandbox bypass for them and agy's safety
    monitor may flag those requests (it once flagged a reviewer's real result as "fabricated" and stopped the
    lead before `REPORT.md`). If that happens, write the report yourself from the worker reports and your own gate.

## Optional: design tool (OpenPencil MCP)

Only if your project designs screens in OpenPencil.

- MCP server `@open-pencil/mcp`, registered as `openpencil` in agy (`agy mcp list`) and in `.mcp.json` for Claude.
- **The app must be running with a document open**; agents can't start it. Before a design task, check it's
  open, or ask the human to open it.
- One app serves every agent: design workers run **one at a time**, and each passes `document_id`
  (from `list_documents`) on every call.
- Keep the design system and screens in one file under `docs/design/` (pages per area). Task work goes on its
  own page or a section marked with a status (`Draft` → `In review` → `Ready for dev`).
  File tools only reach the MCP root, which is the agent's working directory (its worktree).
- Tokens: the code's theme file is the source of truth. Mirror it as DTCG in `docs/design/tokens.json` and load
  it with `import_design_tokens`; designs bind colors to those variables. **Don't run `lint_fix`.**
- Checks for the Design gate: `lint`, `analyze_colors`, `analyze_typography`, `analyze_spacing`,
  `analyze_overlaps`. Hand-off: `export_image` per screen into `docs/design/<ID>/` (open every PNG),
  `export_component_map`, and `get_codegen_prompt` for Engineering.
- Leave `OPENPENCIL_MCP_EVAL` off (it allows arbitrary code in the app).

## Optional: local database (Supabase CLI + Docker)

Only if your project uses Supabase.

- Agents use only the local stack: `supabase start`, `supabase db reset`, `supabase stop`. Never `link`,
  `db push`, `functions deploy`, `secrets`, `--linked` or `--db-url` (the permission profiles deny them).
- Migrations replay in CI (see the commented job in `.github/workflows/ci.yml`, with the CLI version pinned).
- Database functions are `security definer` only when needed, with explicit grants.

## Team channel (#devforge)

- A Herdr tab that works like Slack for this project: messages from `.agents/feed.jsonl`, a thread per task,
  the live team (terminals labelled `team.project=devforge`, with what each is doing), a Board view of the
  GitHub issues, and a box where the human writes to me or to any interactive agent (`hc send`).
  Headless `-p` agents can't read it.
- Scoped by project: another project or Herdr space gets its own channel with its own `project` and `feed`.
- Open it in this space:
  `herdr-app do tab.new --name "#devforge" --mod team-channel --props '{"project":"devforge","feed":"/Users/marioderoux/Documentos/Proyectos/DevForge/.agents/feed.jsonl","title":"#devforge","user":"Mario"}'`
- Install the mod by copying it to `~/.config/herdr-app/mods/team-channel`.
- I post my own steps too: task started (brief written), lead spawned, gate result, PR opened, blocked.
  My terminal carries `team.project=devforge team.role=orchestrator` (`hc label $HC_TERMINAL_ID …`).
