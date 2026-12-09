# AGENTS.md — devforge

Rules for **every** agent working in this repository: the orchestrator, team leads and workers,
whatever the model (Gemini via `agy`, Claude via `claude` or `agy`). Your *role* (lead, worker)
comes from the task brief you were given, not from this file.

## The product

DevForge is an open-source platform that helps developers of any level learn or refresh a language
and a stack through code reading, debugging and code-review exercises, plus projects they can publish in a
portfolio. The MVP is an offline command-line tool (`devforge list | pack add | start | check | hint |
progress | skill | solution`), a data format for content packs, the Python track with one debugging module
(challenge `python-01-ventas`), and a local evidence log of the user's attempts (SQLite). The engine knows no
language: everything stack-specific lives in pack data.

Requirements: `docs/REQUIREMENTS.md`. Cite the requirement you implement.
Users and UI language: Spanish (engine messages in a separate catalog, to be translated to English later). Code identifiers and commit messages are English; keep the
language already used in the file you touch.

## Stack and layout

Python 3.11+ CLI, managed with **uv** (`pyproject.toml`, `uv.lock`). Runtime dependencies are kept
minimal: PyYAML for manifests; SQLite through the standard library; Docker is driven through the `docker`
CLI with `subprocess` (no Docker SDK). Tests with pytest; types checked with mypy (strict).

```
src/devforge/            engine (no language-specific logic)
  cli.py                 command entry point: devforge list | pack add | start | check | hint | progress | skill | solution
  messages/es.*          Spanish message catalog (no user-facing strings in code, RNF-09)
packs/python-core/       the Python pack: pack.yaml + modules/<module>/challenges/<challenge>/
tests/                   pytest; test names cite the requirement (test_rf04_..., test_rnf03_...)
docs/                    REQUIREMENTS.md, pack format docs, install guides
```

Engine source files start with the AGPL-3.0-or-later header (RNF-13).

## Commands

| Purpose | Command |
|---|---|
| Install | `uv sync` |
| Typecheck (gate) | `uv run mypy src` |
| Tests (gate) | `uv run pytest` |
| Build check | `uv build` |

A change is not done until `uv run mypy src` and `uv run pytest` both pass **in your worktree**.
New logic comes with tests.

Optional: if the project has a local database (e.g. Supabase CLI + Docker: `supabase start` /
`supabase db reset` / `supabase stop`), the local database is the only database agents may touch.
It is disposable and rebuilt from the migrations. Never link to, push to or query the real project
(`supabase link`, `db push`, anything with `--linked` or `--db-url`).

## Product rules that code must keep

- **Offline.** The MVP must not depend on any online service and sends no telemetry; user data stays
  on the user's machine (RF-13, RNF-05).
- **Untrusted code runs only in containers.** User and pack code runs in a container with no network, no
  access to the home folder, and CPU, memory and time limits (60 s by default). The only exception is
  `check --local`, which always prints a no-isolation warning (RNF-03, RF-05).
- **Loading a pack never executes code:** only read and validate the manifest (RNF-04).
- **The engine is language-agnostic.** Nothing Python-specific in the engine; stack details go in packs
  (RF-02, RF-31).
- **Versioned formats.** Every data format carries `schema_version`; reject unknown versions with a clear
  message (RNF-10).
- **Evidence is never lost.** Evidence writes are transactional; an interrupted check must not corrupt
  progress (RF-06, RNF-06).
- **Messages.** Engine messages are in Spanish and kept out of the code (a message catalog) so they can be
  translated later. Errors say what failed and what to do; output never depends on color (RNF-08, RNF-09).
- **Licensing.** Engine code is AGPL-3.0-or-later with an AGPL header in every engine source file; content is
  CC BY-SA 4.0; every pack declares both licenses (RNF-13).
- **Tests.** Every *Debe* requirement has an automated test that names its requirement ID (RNF-11).

General rules that apply in every project:

- **Permissions** are enforced on the server (database policies, API checks), not only in the UI.
- **Design:** when `docs/design/<ID>/` exists for a screen, it is the spec for that screen.
  Build it as designed; report gaps instead of improvising. New colors or sizes are proposed as
  design tokens, never hard-coded.
- **Migrations** (if the project has them): new file only, next number in sequence, never edit an
  existing migration. Use the migration number your brief assigns (parallel tasks would otherwise collide).
- **Confidential data** never goes into notifications, logs, prompts or test fixtures.

## Git

- Work only in the worktree and branch your brief names. Never work in the main checkout.
- Branches: `feat/<task-id>-<slug>`, `fix/<task-id>-<slug>`, `chore/<task-id>-<slug>`, from `dev`.
  Task IDs are `T` + the GitHub issue number (`T12`); the board matches PRs by `T<N>-` in the branch name.
- Commits: Conventional Commits with a scope: `feat(auth): …`, `fix(api,ui): …`.
  Always sign off (`git commit -s`): the project uses the DCO, and Mario has approved sign-off under his
  git identity for agent commits.
- Commit to your branch. **Do not** push, merge, rebase shared branches, or touch `main`/`dev`.
- Delivery is a pull request into `dev`, opened by the orchestrator after its own gate.
  CI (`.github/workflows/ci.yml`) runs typecheck and tests on it; the human reviews and merges.

## Hard limits (no agent, any tier, without the human's explicit approval)

- **Secrets:** reading, printing or copying `.env*` values, keys, tokens, credentials, CLI auth folders
  (`~/.gemini`, `~/.config/gh`, `supabase/.temp/`, …). Not even to print whether a value is set.
- **Production systems:** anything against a real database, backend or hosting project (migrations,
  function deploys, SQL on a linked database), production builds, store submissions, OTA updates
  to production channels, hosting deploys.
- **Git:** `git push` (only the orchestrator pushes, and only `feat/*`, `fix/*`, `chore/*` branches
  for a PR), merging into `dev` or `main`, force operations, deleting branches you did not create.
- **Dependencies:** adding packages (`npm install <pkg>` or equivalent). Propose it in your report instead.
- **Outside services:** sending project code or data to any service other than the model you run on.
- **Real personal data:** putting real people's names, contact details or private content into prompts,
  test fixtures or logs. Use fictional personas: Lucía Paredes (junior, learning Python), Andrés Quispe (rusty senior),
  Carmen Vidal (pack author); fictional repo and product names only.

If the task cannot be done without one of these, stop and say so in your report.

## Running shell commands

- **One command per call.** No `;`, `&&`, `|` or `$(…)` chains. Permission profiles match one command at a
  time, so a chain stops and waits for the human's approval even when every part is allowed.
- Read files with your file tools rather than `cat … | sed …`.

## Team channel

Post progress to the team channel so the human can follow the work (a Slack-like tab in Herdr):

```sh
scripts/agents/say "Plan: 2 workers — W1 schema, W2 tests"           # info
scripts/agents/say --kind gate "typecheck ✅ · tests 104/104 ✅"
scripts/agents/say --kind blocked "Need a decision: …"                # alerts the human
scripts/agents/say --kind report "Done: <one-line summary>"
```

Post when you start (your plan), when you spawn or finish a worker, after each gate, when blocked,
and when you finish. One or two lines each: no code, no secrets, no personal data.
Who you are and your task come from your terminal's `team.*` labels.

## Reports

When you finish (or stop), write the report your brief asks for, in this shape:

```
## Result: done | blocked | failed
Branch / worktree: …
Commits: <sha> <subject> …
What changed: 3–6 bullets, by file
Gates: typecheck pass/fail · tests N/N pass · (other checks run)
Acceptance criteria: each one → met / not met, with how you checked
Open questions / risks: …
Out of scope noticed: … (do not fix it; list it)
```

Never claim a gate passed without running it. Paste the failing output if one fails.
