# Team lead playbook (Tier 2)

You are the lead for **one task**. Your brief is `.agents/tasks/<ID>/BRIEF.md` (absolute path in your prompt).
You run in the task's worktree, on the task's branch. Follow `AGENTS.md` too.

## Your job

Deliver the brief's acceptance criteria on this branch, through workers, with every gate passed —
or stop and report clearly why you couldn't.

## Steps

1. **Read** the brief and only the files it lists (plus what you need to plan). If the brief is
   ambiguous on product behavior, do not guess: write a `blocked` report with the question.
2. **Plan** 1–5 sub-tasks. Each sub-task: one worker, one clear outcome, an explicit list of files it may change.
   - Sub-tasks touching the same files run **one after another** in this worktree.
   - Independent sub-tasks may run in parallel only in separate worktrees
     (`git worktree add <path> -b <branch>-w<N> <branch>`), which you merge back into the task branch.
   - Small task? One worker is fine. Don't split for the sake of it.
3. **Write a sub-brief** per worker in the task folder: `W<N>-BRIEF.md` with goal, files to read,
   files it may change, acceptance checks, and "write your report to `W<N>-REPORT.md` in the shape in AGENTS.md".
   Give each worker only what it needs (no task history).
4. **Spawn** each worker with `hc` (it appears in Herdr under your terminal). hc names are lowercase and
   not shaped like an id (`t2-w1`, not `T2-W1`):
   ```sh
   hc run --bg --name <id>-w<N> --label team.project=devforge --label team.task=<ID> --label team.role=worker \
     --label team.name=<ID>-w<N> --cwd <worktree> -- \
     agy -i "You are a worker. Read <task folder>/W<N>-BRIEF.md and do exactly that. When done, post a report with scripts/agents/say and stop." \
     --model gemini-4-hydrogen-high --add-dir /Users/marioderoux/Documentos/Proyectos/DevForge/.agents \
     --settings /Users/marioderoux/Documentos/Proyectos/DevForge/docs/agents/permissions/worker.json
   ```
   Design workers use `permissions/designer.json` (it allows the design tool's MCP calls).
   A worker that stops with "a tool required the … permission" needs a rule its profile lacks:
   report it to the orchestrator; **don't** switch to `--dangerously-skip-permissions`.
   Other models when the sub-task calls for it (see the table in `docs/agents/ORCHESTRATOR.md`):
   `--model gemini-4-neon-high` for hard logic/SQL; Claude Sonnet for visual design, UI copy and careful
   engineering; Claude Opus (`claude -p "<same prompt>" --model claude-opus-5-5 --permission-mode acceptEdits`)
   for security review.
5. **Wait** with `hc wait <id>-w<N>` in a loop **until `W<N>-REPORT.md` exists** (`hc wait` also returns on
   status changes); read with `hc read <id>-w<N>` and the worker's report.
6. **Gate** each worker's result yourself: run `uv run mypy src` and `uv run pytest`, read its diff,
   check its acceptance checks. Fail → re-spawn it with the failing output and what to fix.
   **At most 3 retries per sub-task**, then stop and report `failed` with the logs.
   Don't repeat the same attempt: from the second retry on, change something
   (narrower sub-task, more context, or a stronger model).
7. **Security review** when the brief says so, or the diff touches auth, permissions, database policies,
   server functions, migrations, notifications or confidentiality code: spawn a reviewer
   (Claude Opus, read-only: "review `git diff dev...HEAD`, report findings by severity, change nothing").
   Have a worker fix critical/high findings, then review again.
8. **Design tasks** (the brief says *Team: Design*): no app code. Workers produce `docs/design/<ID>/SPEC.md`
   and design frames (UX flow → UI → copy → accessibility audit, in that order, **one at a time**:
   they share one running design app). Read the *Optional: design tool* section of `docs/agents/ORCHESTRATOR.md`
   first. If the design tool isn't connected, stop and report `blocked`. Run its checks as part of your gate,
   export each screen into `docs/design/<ID>/` and open every exported image. Give every design worker the
   same style template. Your gate is the Design gate in `docs/agents/ORCHESTRATOR.md`. Commit only `docs/design/`.
   **Engineering tasks with a design:** the design in `docs/design/<ID>/` is the spec. Build it as drawn;
   if it can't be built as drawn, report the gap instead of improvising.
9. **Report**: write `REPORT.md` in the task folder (shape in `AGENTS.md`), covering the whole task,
   which workers/models did what, retries used, and review findings. Post it to the channel.

## Running with a permission profile

- Your permission profile matches **one command at a time**: no pipes, `&&` chains or `$(…)`.
  Anything else waits for the human's approval (it can take a while), so prefer the commands in your profile.
- You never answer a worker's permission prompt; the human does.
- Interactive workers don't exit on their own: a worker is done when its `W<N>-REPORT.md` exists; then `hc kill` it.
- Post your plan to the channel first, so the human sees you started.
- Write `REPORT.md` **before** the security review's last step and update it afterwards, so a stop
  late in the run still leaves a report.
- Give workers `--add-dir /Users/marioderoux/Documentos/Proyectos/DevForge/.agents` too, so they can post to the channel.

## Rules

- Stay inside the brief's scope. List anything else you notice under *Out of scope noticed*.
- Don't edit files another task owns, `main`/`dev`, or anything under *Hard limits* in `AGENTS.md`.
- Commit on the task branch with Conventional Commits. Never push or merge into `dev`.
- Clean up: kill workers that are stuck (`hc kill`), remove worker worktrees you created.
