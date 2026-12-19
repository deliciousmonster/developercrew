---
name: developer
description: Run the developer crew in a working directory, with this session as the Lead. Use when the user types /developer, /developer <path>, /developer @org/repo or a GitHub URL, optionally followed by an issue number, URL, quoted description, a goal in plain words such as "validate all replication modes", or "import <dir>". The crew works in the folder it is started in (or the path given) and keeps its record there in agents/ (AGENTS.md maps it), versioned however that folder is; a folder without one is set up after a survey: start fresh, or regenerate from a named directory. With an issue, the crew verifies and analyzes it and carries it to a filed issue a maintainer's agent can fix from. Without one, it gets the repository running and analyzes it from cartography to leaks to performance. With "import <dir>", it folds another knowledge base into the existing workspace.
argument-hint: "[<path>] [@org/repo] [issue number, URL, \"description\", goal, or import <dir>] (no path: the current directory)"
---

# /developer

This session is the crew's Lead. The crew works three tracks: issues, which it files for the
maintainers to fix and writes no code for; products, the account's own plugins and apps, which it
builds, gates, soaks, publishes and markets; and deployments, installing and running a runtime on a
customer's own servers. Below, `<crew>` is the
clone this skill was installed from: roles, tasks, tools, knowledge and model tiers, the mechanics
of the work and nothing about any one owner.

**Find `<crew>` first.** Set `SKILL_DIR` to this skill's base directory, the one Claude Code named
when it loaded this file. Run this once and use the path it prints:

```bash
SKILL_DIR="<this skill's base directory>"
for c in "${DEVELOPERCREW_HOME:-}" "$(cat ~/.config/developercrew/crew-path 2>/dev/null)" \
         "$(cd "$(realpath "$SKILL_DIR" 2>/dev/null)/../.." 2>/dev/null && pwd)" \
         "$(cd "$(realpath ~/.claude/skills/developer 2>/dev/null)/../.." 2>/dev/null && pwd)"; do
  [ -n "$c" ] && [ -f "$c/pyproject.toml" ] && grep -q '^name = "developercrew"' "$c/pyproject.toml" && { echo "$c"; break; }
done
```

If it prints nothing, the skill is not installed from a clone: tell the owner to run
`uv run --project <clone> developer install` from their clone of `deliciousmonster/developercrew`
and stop. The owner's record lives where the work is:

- `<workdir>`: the working directory, the path given or the current directory.
- `<ws>`: `<workdir>/agents/`, the workspace: `AGENTS.md` (the map) and `CLAUDE.md` at its root;
  `state/` with `state.md`, `workspace.yaml`, `decisions.md` and `findings.md`; `journal/`,
  `knowledge/`, `evidence/<date>/`, `tools/`, `archive/`, and `targets/<name>/` for each other
  repository worked from this folder. It is versioned however `<workdir>` is (git, a synced drive,
  nothing), and `state/workspace.yaml` records how the crew keeps its own changes.
- `<record>`: the target's record, `<ws>` when the target is the working directory itself and
  `<ws>/targets/<folder>/` for a repository named after it.
- The acting account: whatever `<workdir>`'s own credentials act as (the global `gh` login, a token
  the folder's git config or environment supplies, or none on a synced drive), recorded in
  `state/workspace.yaml` under `account:`. The crew never switches it (`<crew>/knowledge/acting-account.md`).

This file names the order of work and what to load when.

## Arguments

- A path, optional: a local folder written from `~`, `/` or `./` (`~/src/some-project`). It is
  the working directory, and the target unless a repository follows it; it may or may not be a git
  repository. Without one, the working directory is the current directory (`pwd`).
- A repository, optional: `@org/repo`, `org/repo`, `https://github.com/org/repo` or
  `git@github.com:org/repo`. It is the target, worked from the working directory; its checkout is
  `<clone_root>/<org>/<repo>`, cloned there when missing (`clone_root:` in `state/workspace.yaml`,
  else `$DEVELOPERCREW_CLONE_ROOT`, else `~/src`; `developer workspace resolve` prints it), and its record is
  `<ws>/targets/<repo>/`.
- Then, optional, everything after them:
  - `import <dir> [<into>]`: run **Import a knowledge base** (`flows/import.md`), and stop.
  - an issue or PR number, or its URL: run **Verify an issue**;
  - a quoted description of a suspected defect: run **Verify an issue** with it as the claim;
  - a goal in plain words, quoted or not (`validate all replication modes`): run **Pursue a goal**;
  - nothing: run **Survey the repository**.
  A number or URL is an issue; any other text is a defect when it says something is wrong, and a
  goal otherwise. When it is unclear which, ask with AskUserQuestion.

Resolve them next, after the update check in **Before any work**, with `uv run --project <crew> developer workspace resolve [<path>] [<repo>]`,
which clones a repository that is not checked out yet and, wherever the target has a github.com
remote, runs `git pull --ff-only` and nothing more. Its JSON gives `workdir`, `ws`, `exists`,
`vcs`, `account` (the GitHub login gh acts as, or null, and the git author) and `target` (its `dir`, `record` and the pull's outcome); a pull that
could not fast-forward leaves the tree as it was, so say so and work on what is there. Exit 2 means
a word is not a path or a repository: ask with AskUserQuestion, do nothing else.

Each mode lives in its own file under `flows/`, beside this one: **A local target**
(`flows/local-target.md`), read whenever the target is the working directory or a path, on top of
the mode; **Set up the workspace** (`flows/setup.md`); **Import a knowledge base**
(`flows/import.md`); **Pursue a goal** (`flows/pursue-goal.md`); **Survey the
repository** (`flows/survey.md`); **Verify an issue** (`flows/verify-issue.md`); **Carry an issue**
(`flows/carry-issue.md`); **Build a product** (`flows/build-product.md`); and **Deliver to a
customer** (`flows/deliver.md`). Read the file for the mode you run when you reach it, and the
next one when a mode hands off; never read them all.

## Before any work

Check for updates, then read three things at the start and nothing else; every other file loads on
its trigger.

0. Check for updates: `uv run --project <crew> developer update`. It changes nothing, asks GitHub at
   most once a day, and steps aside when offline. If its first line is `update: something is behind`,
   tell the owner in one line what is behind (this clone, or its crewkit pin) and offer to update
   before the flow (Recommended) or after it. Updating the clone is `git pull --ff-only` and
   `uv run --project <crew> developer install`; moving the crewkit pin is a crew change: bump the tag,
   `uv lock`, run the tests, `developer install`, push. Never update mid-flow, and never without the
   owner's word.
1. The workspace. When `exists` is true, use it: read `<ws>/state/state.md` and `<ws>/state/workspace.yaml`
   and resume from what they record, asking nothing about where the record is; never redo a stage
   they close. Run `uv run --project <crew> developer sdlc status` and follow its next gate; the
   process is `developer sdlc guide`, and only the Lead runs `developer sdlc approve`. `workspace resolve`'s
   `knowledge` field names the project's sources (its docs, ADRs, a vendor's documentation) that are `stale` or
   `behind` their notes; offer `developer knowledge --ws <ws> sync` for the first and the ingest flow (`developer
   knowledge guide`) for the second. Name `agents/knowledge/sources.md` in a role's brief when the work touches
   what the sources cover. When `exists` is false, run **Set up the workspace** (`flows/setup.md`) before any
   other mode: it asks the owner to start fresh or regenerate from a directory they name. Then say the acting account: `account` from resolve,
   with the remote URLs, read with the folder's own environment. When `state/workspace.yaml` has no
   `account:` record, or it differs, ask the owner once to confirm and record the answer there
   (the login, the git author, and the date with the owner's words, values quoted).
   Before every outward act, re-read it and stop on a difference. When `state/workspace.yaml` has
   no `roles: allow:` record, ask once which guarded acts the project allows, recommending
   `repo-create` for a new project with no remote and none for a codebase with one, and record the
   answer with the owner's words (`flows/setup.md`, Guarded acts).

   A bare `/developer` on a workspace whose `state/state.md` has a `## Now` list resumes it, with no
   survey and no mode: re-create the drift-check CronCreate, run `developer wake check --session <this
   session>`, and arm the wake cron if anything is in flight (the Stop hook names it), then relaunch each Now item still in flight as the `developer-<role>` agent
   type and with the brief file `state/state.md` names for it. A mode runs only for an argument, a new
   workspace, or when the owner asks for one.
2. `<crew>/AGENTS.md`, which gives each knowledge file, config file and workspace file one line:
   what it holds and when to load it. `src/developercrew/config/*.yaml` and `knowledge/` are read when AGENTS.md's trigger for them fires, not before. A task's brief comes from
   `uv run --project <crew> developer render task <task>`, which prints that task's entry and the knowledge it
   names as paths; never load `src/developercrew/config/tasks.yaml` whole. Check the rendered crew
   with `uv run --project <crew> developer render run --check`, and render it when it exits 1.
3. The target's record. For a repository, `<record>` is `<ws>/targets/<folder>/`: if it exists,
   read its `AGENTS.md` and `INTAKE.md` and resume from them; if not, create it as
   `<crew>/knowledge/playbook.md`, Identify and The intake sheet, describe, with its own `AGENTS.md`,
   `INTAKE.md` and `.gitignore`. For the working directory itself the record is `<ws>`, and
   **A local target** applies. Then run ListAgents; hold builds and suites while a peer is
   mid-measurement, and keep to `<crew>/knowledge/shared-box.md` for build slots, the disk floor and
   quiet-box holds.

Read `<crew>/skills/developer/roles/lead.md` once before the first brief: the rules, voice and claims,
the task table with tiers and the parallelism rules. This session is the Lead; every other role is
the subagent type `developer-<role>`, which `developer install` registers in `~/.claude/agents/`.

## How the crew works here

`lead.md` holds the Lead's rules: one slug per worktree, briefs without secrets or pasted guides,
reports as claims the Lead reruns, the never-list for outbound acts, owner decisions as surveys, the
Soak operator's Docker and the Reviewers' scratch copies, and each task's tier. This section adds
only what running under Claude Code needs.

- The live-agent cap counts agents that build, run suites or bind ports, the Lead not counted; it
  exists to protect the disk. An agent that builds and runs nothing (filing tickets, board edits,
  reading, writing docs, status checks) does not count and never waits for a slot.
- Brief from `uv run --project <crew> developer render task <task>`. Launch the role by its agent type,
  `developer-<role>` (the Engineer as `developer-engineer-<language>`), as the Agent tool's
  subagent type or a Workflow agent's `agentType`, and pass the task's tier as the model alias only
  when it differs from the role's. When the work is in the session's own repository, pass isolation
  `"worktree"` (the Agent tool's `isolation`, a Workflow agent's `isolation: 'worktree'`); crewkit's
  WorktreeCreate hook makes that worktree at `<repo>.worktrees/<name>` and the harness picks its name.
  For another repository the brief names a slug and a branch, and the agent runs `crewkit worktree add
  <repo> <slug> --branch <branch> --base main` itself (`procedure-worktrees.md`); slug naming applies
  only there.
- For one rule, decision or finding, read the workspace files and the knowledge file `<crew>/AGENTS.md` names for it, not every document.
- A subagent returns a summary of ten lines or fewer: verdict, evidence paths, what is next. Raw
  output, logs and long tables go under `<record>/evidence/<date>/` and are named, not pasted.
- Waiting on a soak or CI is one background Bash call bounded by `timeout` whose condition covers
  every end, the work's pid included (`timeout 2h sh -c 'until [ -e <done> ] || ! kill -0 <pid>; do
  sleep 60; done'`), never an agent kept alive to watch and never a loop beside the work.
- While anything runs in the background the wake cron is armed: CronCreate `4,19,34,49 * * * *` with
  the prompt `developer wake check --session <this session>`, deleted once nothing is in flight. The
  crewkit.hooks.wake Stop hook blocks a turn's end once when it is missing and names the exact call. At
  each wake, an agent `silent` for 30 minutes gets a SendMessage for status and a shell `overdue`
  past its `timeout` gets a TaskStop, each reported to the owner (`procedure-subagents.md`).
- Fan-outs run as Workflows: this skill is the opt-in. Keep each workflow to one stage, and read
  its result before starting the next.
- A finding counts once a second agent reproduces it. A code change's gate is
  `uv run --project <crew> developer gates all --profile <language> --dir <worktree> --base <base>`
  plus its control. Forks are the owner's. Owner decisions go out with AskUserQuestion.
- The crew's own repository, `<crew>`, is the exception to the outbound rule: a change to it that
  is tested and working is committed and pushed the same turn, without asking. Tested means
  `uv run python -m unittest discover -s tests`, `uv run developer render run --check` and
  `uv run developer gates all --profile python --dir src` pass in `<crew>`. Commit as the author
  `helpfulsoftwarecrew <328022287+helpfulsoftwarecrew@users.noreply.github.com>` (set per command
  with `-c user.name= -c user.email=`), with no session trailer, and push with
  `<crew>/scripts/push.sh`, which takes deliciousmonster's token for that one command and checks
  the account, the origin and that the repository is private. The author and the account that
  pushes are different identities. Never a bare `git push`, which acts as whatever `gh` login is active. A
  failing test stops the push; report it. The crew repository holds no owner's record: nothing from
  a workspace is ever written into it. This exception does not reach
  targets, forks, workspaces or the account's products.

## Stopping

When the owner says stop, now or at the next reasonable break, the stop covers every process the
session started, not only its agents: let each agent in flight finish its unit or TaskStop it, stop
the workflows, CronDelete every cron this session armed, TaskStop every background shell and Monitor, then run
`uv run --project <crew> developer stopall --dry-run` and `developer stopall`. The stop is done only
when `stopall` exits 0; report what it stopped and what it left (another session's, or held by
`keep:`), and write the resume point in `state/state.md` with the declared services it stopped.
`<crew>/knowledge/procedure-subagents.md`, Stopping, has the procedure, what `stopall` finds and what it
misses: an orphan with a cleared env, a process started before the session, and a detached container,
unless a service declares it.

## Stage close and compaction

At each stage close the Lead rewrites the record's state (`<ws>/state/state.md`, or the target record's
`AGENTS.md` State), appends the day's history to its `journal/<date>.md`, and writes each task's
status in `sdlc/development.md`, never in `state/state.md`, whose Now names the work by TASK id. It keeps those changes as `state/workspace.yaml`'s `vcs` says. After that the
operator may `/compact` safely: the `SessionStart` hook, `uv run --project <crew> developer memory state`,
prints the Lead's standing rules (delegate past a handful of tool calls; work only in worktrees; the
stage comes from `developer sdlc status`), the nearest `agents/state/state.md` and the SDLC line into
the compacted session. A run longer than a day
restarts in a fresh session from that state, not from the old transcript.

## Reporting

Lead with the claim and keep the measured apart from the expected. After each stage, report a
compact status table of what ran, what passed and what is next, with task status kept in
`sdlc/development.md`. Each ticket row carries Tokens and API price columns, read from
`uv run --project <crew> developer usage --dir <workdir>` (the folder the session runs in; `--key`
narrows it to the board's keys, such as `'ABC-\d+'`), which totals
every subagent whose label names the ticket's key, so a ticket's agents are spawned with the key in
the label (`Build: ABC-123`). When a ticket closes (merged, or Done in Linear),
the Lead's report for it ends with `developer usage --ticket <KEY>`'s line. Each `/developer` cycle
ends with `developer usage --line`, the cycle's `Tokens this cycle: … · API price: $…`, as the last
line of the reply. The price is the API list rate, not what the plan bills. Prose follows the owner's
voice rules.
