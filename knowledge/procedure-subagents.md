---
summary: "How the Lead briefs the crew, reads each report as a claim, keeps a wake armed while work runs, and keeps integration and outbound acts."
load_when: "briefing a subagent, reading a report before integrating it, or arming or answering a wake"
---
# The Lead and the crew

The owner set this after a session in which the main thread ran the gates itself and could not be
reached. The Lead is the main session. Every unit of work goes to a crew member, and the Lead stays
available, verifies what comes back, evaluates the branch before integrating, keeps integration and
every outbound act, and runs no long command in its foreground. On 2026-11-18 a Lead ran a live
diagnosis itself and merged in the main checkout, so the two standing rules in `crew.yaml`
(`roles.lead.standing_rules`) open `lead.md` and `developer memory state` prints them at every
session start and after every `/compact`.

- One unit of work is one slug in one worktree. The brief carries the paths, the slug, the language
  and what not to touch, never a secret and never pasted guide text. The crew member changes code in
  a worktree at `<repo>.worktrees/<name>` (`procedure-worktrees.md`) and the folder in the
  workspace, which the Lead merges after its checks; it writes nothing into the main checkout. A
  worktree the crew member makes itself sits at `<repo>.worktrees/<slug>` on a branch named for the
  slug. One the harness makes for isolation has its own folder and branch names, and the Lead records
  that path and branch as the lane's. The
  Lead's own reruns run in that worktree too, and the main checkout takes only its fast-forward merge.
- The report is a claim. The Lead reruns the gate, runs the control, reruns the quality gates and
  reads the diff before integrating, and a report says what was executed and what was read.
- A must-fix from the Reviewer binds only once a separate skeptic, a fresh Reviewer who did not write
  it, has reproduced it from the command it gives. One that does not reproduce is recorded as not
  reproduced, not argued. Review after code runs in rounds until one reproduces nothing, and the
  fifth round without a clean one goes to the owner (`maintainer-parity.md`).
- The maintainer proxy is a fresh instance for each review, and wrote neither the plan nor the
  branch it reviews.
- A decision that is the owner's goes to them as a survey, as soon as it blocks. Stopping another
  lane's run is left to a person, and long runs stay off the ports other workloads bind by default.
- A guide loaded into a session can be older than the file on disk: one was changed under a running
  session, and a crew member was handed the text from before the change. The Lead re-reads a guide
  before a brief, and a brief for a commit bound for a public repository has the crew member read the
  guide from disk.

## Waits and wake-ups

A Lead once ended its turn while a soak agent's work ran on, and nothing woke it for hours.
crewkit's rules for the Lead (`crewkit.crew.agents.LEAD_WAKE`) say what counts as in flight and how the wake is
armed; `lead.md` and `developer memory state` carry them, so they aren't repeated here.

Triage for each row `developer wake check --session <id>` flags:

- `silent`: SendMessage the agent asking for its status in ten lines, then report its answer, or its
  silence, to the owner.
- `overdue`: TaskStop the shell, read the output file its launch named, and report what it held.

`wake check` exits 0 with nothing flagged. A Monitor is neither in flight nor a wake, so the Stop hook
asks for the cron even while a Monitor runs.

## Running side by side

- One slug, one worktree, one Engineer at a time in it.
- Before an Engineer writes a new helper, the catalog answers whether it exists here, in another
  lane or upstream (`catalog.md`), and the report names the answer.
- A polyglot slug gets one Engineer per language, working in turn in the slug's one worktree, under
  one Reviewer who reviews the change whole.
- Reviewers work on scratch copies: a detached worktree at the branch tip in the Reviewer's own lane,
  removed afterwards. A Reviewer never edits the Engineer's worktree.
- The Soak operator owns Docker and runs it serially. No other role starts a container; a
  reproduction that needs one goes to the Soak operator through the Lead.
- Every lane has its own scratch directory, named for the lane. Two lanes once wrote the same bare
  filename in a shared location, and one overwrote the other.
- Before a round of builds or suites, check for a peer mid-measurement and hold while one is.

## Stopping

On 2026-12-19 a Lead told to stop ended its subagents, crons and background shells and left demo
nodes, `spin up` cells, `docker run` clients with their containers, and a `vite preview` twelve days
old running, because nothing in the procedure named long-running processes. When the owner says
stop, now or at the next reasonable break, the Lead:

1. Lets each agent in flight finish its unit, or TaskStops it, and stops every workflow.
2. CronDeletes every cron this session armed: the wake, the status table and any other.
3. TaskStops every background shell and every Monitor.
4. Runs `developer stopall --dry-run`, reads the list, then runs `developer stopall`.
5. Calls the stop done only when `stopall` exits 0, and reports what it stopped and what it left:
   another session's processes, and anything a `keep:` rule holds.
6. Writes the resume point in `state/state.md`, naming each declared service it stopped, so a resume
   restarts them.

`developer stopall` finds two kinds of process and signals only exact pids, never by name:

- The session's own. Claude Code sets `CLAUDE_CODE_SESSION_ID` in every shell its Bash tool starts,
  subagents' and workflows' included, and a process keeps it after its parent dies. Under the
  session's Claude Code process (`$CLAUDE_PID`) the tree decides: a child that is a Bash-tool shell
  (a shell run with `-c` over `.claude/shell-snapshots/snapshot-...` or the tool's `claude-<id>-cwd`
  file) is the session's with everything under it, and any other child (an MCP server, an LSP) is
  kept with everything under it. An orphan is the session's only when its environment, read from the
  kernel, carries the id. macOS hides the environment of its own platform binaries (`/bin/zsh`,
  `/bin/sleep`), and a wrapper that rewrites its title (`npm exec`) hides its own, so such an orphan
  is unknown and left alone.
- The workspace's declared services: `services:` in `state/workspace.yaml`, each a `name`, a `match`
  regex over the command line, an optional `stop` argv run first, and optional `cidfiles` (a glob of
  docker cidfiles) and `containers` (`docker ps` filters). A match with no id or this session's is
  stopped, one in the owner's own terminal included, so a `match` names the workspace's path or
  port rather than a bare tool name. One carrying another session's id is reported and left unless
  `--all-sessions`, and so is a declared container whose live `docker run` client carries another
  session's id; a declared container whose client has exited is stopped. A `keep:` regex wins over
  everything and holds the kept process's descendants with it (a database's workers), and a shared
  `sccache` server is always kept, since stopping it fails a peer's compile.

It never signals another user's process, pid 1, the Claude Code process, its own ancestors, its
own children, its own process group, or anything else under the Bash-tool shell running it
(the `tail` or `cat` reading its report, even past a `timeout` that starts its own group). For a `docker run`
client it runs `docker stop` on the container its `--cidfile` or `--name` names, since killing the
client leaves the container running. It runs the services' `stop`
commands, stops containers with `docker stop -t <grace>`, sends SIGTERM deepest first, waits
`--grace` seconds (20 by default) and sends SIGKILL to what is left; then it rescans and exits 1 if
anything of the session or a declared service remains, a declared one whose environment it cannot
read included. Before each signal it checks that the pid still has the command, owner, id and start
time it recorded. Only the Lead runs it: the guard denies it inside a subagent, a seatbelt rather
than a boundary, since a subagent can still send a signal by other means.

It misses, by design, what it cannot attribute; declare each as a service, or stop it by hand:

- An orphan whose environment was cleared (`env -i`, a daemon that scrubs it) or is hidden, as above.
  Under a live Bash-tool shell the tree still finds it.
- A process started before the session, or from the owner's terminal, that no service declares.
- A container whose `docker run` client has exited (`docker run -d`, `compose up -d`) and that no
  service's `cidfiles` or `containers` names.
- A direct child of the Claude Code process that is not a Bash-tool shell, such as a Monitor's or a
  hook's: it counts as infrastructure, which is why step 3 TaskStops every Monitor first.

## Verify, debate and judge

A design, or a change past its first round, is verified by refuters, not by one reviewer. The Lead
runs several Reviewers at once on it (`verify_design`), each with one lens its brief names, such as
correctness under failure, security, operator experience, simplicity or parity with the reference,
and none sees another's verdict. Each returns this schema:

    verdict: pass | fail
    must_fix:   # binds once a fresh Reviewer reproduces it
      - claim, file:line at <commit>, the command or test that shows it
    should_fix:
      - claim, file:line
    simplify:   # what the design can delete, merge or not add
      - what, file:line

Where two verdicts disagree, two Reviewers argue it (`debate`): each states the case it was
assigned from source, then rebuts the other's point by point and concedes what the source does not
support. A Maintainer who wrote neither case rules (`judge`): it checks every claim in source and
runs every command before weighing, strikes a claim that does not check out, and says what evidence
would reverse the ruling. The ruling goes to the owner when it decides one of their questions.

## Language profiles

Intake selects a language profile from the target's manifests, and the target's guide records it.
The Engineer works as that language's Engineer, from the profile's commands and limits, and the
Scout uses the same profile for the baseline. A profile is `knowledge/languages/<language>.md` in the
crew repository.

## Model tiers

Each role has a tier, deep, standard or fast, and a task may override it; the crew repository's
`src/developercrew/config/models.yaml` maps a tier to a model for each runtime. The Cartographer is standard for
indexing and tagging and deep for consolidation proposals. The Engineer is deep for protocol,
concurrency and design work on a product. The maintainer proxy is
deep throughout; a review it runs on the author's model family says so in the folder. Under Claude Code or
CrewAI the Correspondent polls on the fast tier and drafts on the deep one; its claude.ai routine
takes one model for the whole run and uses the deep tier. Under Claude Code the Lead passes the
task's tier as the Agent tool's model when it differs from the role's.
