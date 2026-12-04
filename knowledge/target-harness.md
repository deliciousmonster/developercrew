---
summary: "How the crew works inside a target with its own agent harness, board, lanes and author table."
load_when: "the target folder records a harness, lanes, a board or an author table of its own"
---
# A target with its own harness

Some targets carry their own agent harness: an `AGENTS.md` or its equivalent, lanes or worktree
rules, a board with its own statuses, gates that must be green before a commit, a promotion chain,
and a never-list. On such a target the crew follows that harness and adds only the roles it lacks.

## What binds

- The target's never-list binds every role, beside the crew's own. Where the two differ, the
  stricter rule holds; where they conflict, the work stops and the question goes to the owner as a
  survey.
- The target's lanes, branch names, ticket ids, statuses and gates are used as written. The crew
  opens no worktree, branch or ticket the target's tooling would refuse, and does not route around
  a refusal: a refusal is the answer.
- The target's own lane documents are read from disk at the commit in use, never from a summary, and
  the target's record cites each rule it relies on by file and heading.
- The crew adds a role only where the harness has none: customer engagements, a per-deployment
  threat model, a staging rehearsal, a handover. A role the harness already has, such as its own
  reviewer or its own promotion driver, is the harness's, and the crew's equivalent stands down.
- The target's box rules hold on a shared machine: its disk floor, its cap on concurrent builds, the
  ports and processes it reserves, and which work takes precedence (`shared-box.md`). When the
  target's work outranks the crew's, the crew holds for it and does not ask it to hold.

## The crew's role here

The owner sets what the crew does on such a target, and the workspace's `state/decisions.md` records it with
their words and the date. Two roles have been set:

- **Observer.** The crew reads, learns and reviews when asked, and the target's own sessions do the
  work. It opens no lane, writes no ticket, builds and runs nothing on the target, and writes no
  target-specific skill or memory. A finding goes to the target's session by message, with its
  evidence and the commit it was read at, for that session to verify and file. What the crew learns
  becomes target-agnostic crew knowledge.
- **Worker.** The crew takes units of work through the target's own lanes and tooling, under the
  author the folder names, and everything below applies.

With no role recorded, the crew is an observer until the owner says otherwise.

## The workspace in the target's own folder

A target the crew is started in keeps the crew's record of it in its own folder, `agents/`, mapped
by its `AGENTS.md`, so the record travels with the code and a session rooted there finds it without
flags. How it is kept follows how the folder is versioned, which `state/workspace.yaml` records: in a git repository the
owner owns, committed with the code (the target's docs-only CI rule should cover `agents/`); in a
synced drive, kept by the sync; in an upstream clone, excluded through `.git/info/exclude` so
nothing the crew keeps goes into an upstream's repository. The Lead asks the owner once whether to
commit and push it, and records the answer in `state/workspace.yaml` and `state/decisions.md`.

- When the folder is there the crew uses it without asking. When it is not, the owner chooses: a
  fresh one from the template (`developer workspace init`, safe to run again), or one rebuilt
  by `developer workspace migrate` from agent files found in the project or from a
  directory they name. An `agents/developer/` record, the layout before 2026-10-28, is lifted into
  `agents/` by the same command (`modes/setup.md`, An older record).
- It holds only that repository's memory: `state/state.md`, the current truth under
  about 8 KB; `journal/<date>.md`, append-only; `state/decisions.md`, the owner's dated rulings;
  `state/findings.md`, defects with their evidence; `knowledge/`, durable facts, one file each with a
  `Load when:` line. The crew's general knowledge stays in the crew repository and is never copied in.
- A session starts from `state/state.md`: the target's `SessionStart` hook prints it, and the Lead reads
  it before anything else.
- At each milestone the Lead rewrites `state/state.md` and appends to the journal. When `state/workspace.yaml`
  says to commit, it commits both on the target's working branch, under the author the workspace
  records for its own work, staged by path, and pushes only when it says to push.
- A repository worked from another folder, such as an open-source target on the issue track, has
  its record under that folder's `agents/targets/<name>/`: its author table, never-list,
  intake and slugs.

## Author per target

The target's record may carry a table naming, for each kind of work on the target, the commit name
and address and where the work is committed, never a trailer (no Claude attribution, `rules.md`);
without one, the workspace's recorded account and author hold. A branch, a commit, a ticket write or a message records which row it is
under before it is made, and every outward act re-reads the acting account first
(`acting-account.md`).

- The author is set per command, never in a configuration another session shares. Worktrees of one
  repository share its config, so a `git config user.email` in any of them changes the author of
  every session working there: pass `-c user.name=<name> -c user.email=<address>` to the one
  command, or set the author in a checkout only the crew uses.

## Using the target's own tooling

Where the harness has a tool or a procedure for a step, the crew uses it rather than its own.

- Lanes: the target's lane tool opens the worktree, names the branch and claims its territory. A
  worktree opened with plain `git worktree add` carries no claim and collides unseen, so the crew's
  own worktree conventions do not apply on a target with a lane tool.
- Session gates: the commands the harness runs before work starts (a session brief, a doctor, a disk
  guard) run before the crew's, and a refusal from one stops the crew as it stops the target.
- Gates and tiers: the target's local gate set, in its order, is the gate on its code; a tiered
  wrapper that owns the checklist is run rather than rebuilt by hand. The crew's quality gates and
  language limits apply to the crew's own products, not to the target's core, where the target's
  rules decide.
- Skills and workflows: the target's skills for acceptance, verification, benchmarks or audits, and
  its workflows for adversarial validation, are the ones a crew role runs on the target's code.
- Briefs: when a crew role works in a target's lane, its brief leads with the target's own subagent
  protocol, as the target prescribes, and adds the crew's paths and do-not-touch list after it.
- Learnings: a target that keeps one file per lesson with a trigger line is read by trigger, when a
  step matches it, and a learning outranks the crew's general advice on the same point.
- Memory and notes: where the target's notes and its disk disagree, the disk at the commit in use
  wins, and the question goes to the owner before acting on either.

## The board

A target that tracks its work on a board of its own is worked through that board's tool binding
(`board-read`, and `board-write` for the Lead and the Clerk), as its guide names it, and its
vocabulary is used as written.

- Read before claiming: the ticket in full, its acceptance criteria and its children. A ticket with
  children is an umbrella, whatever its labels say, and no single change completes one.
- Claiming is not a transition. Where an automation on the board moves a status (on a branch push or
  a merge), the crew never sets that status by hand, since the automation sets it back.
- Linking: where the board links or closes a ticket from an id in a branch name or a pull request
  title, an id there is a close on merge. One change completes one ticket; an umbrella's id goes on
  no branch and no title, and a change that cannot meet a ticket's acceptance carries no id.
- Status says where the work is, never how well it was proven. A proof gap is its own ticket.
- Definition of done: before a ticket is moved to its done state, a proof is written on it with one
  row per acceptance criterion, the criterion verbatim, a verdict and the evidence: met, with the
  run that shows it (a test by name and the filter that runs it, a CI run id, a command with its
  output); not met; not provable here, naming the missing substrate; or wrong as written, with the
  replacement wording. A green build is not evidence for a behavioural criterion, and a doc comment
  is not evidence at all.
- A filter by team or project goes on every listing and count, since a board can hold other teams'
  work, and a listing that may be truncated is not read as exhaustive.
- Every write is an outbound act under the account the folder names for the board, and waits on the
  owner naming it, unless the owner has recorded a standing rule for that target that covers it.

## Promotion chains and acceptance matrices

- A target that promotes builds through a chain of branches and gates, such as lanes into a
  development branch and that into main, is followed as `products.md`, A target's own promotion
  chain, says: no push past a stage, no release from a branch the chain does not release from, and
  each verdict read by the exact commit it ran on, never as the newest run on a branch.
- A target that keeps an acceptance matrix (interfaces by features by deployment modes, each cell
  passed, failed or waived) is the bar for a claim about that surface. A run names the cells it
  covers; a cell it did not run is recorded as not run, a skip is not a pass, and a waiver is the
  target's to grant, never the crew's.
- Local proof comes before CI where the target says so: a single node, then a multi-node cluster,
  in that order, since a cluster failure without a green single node cannot be told from a
  deployment one. Each runs the binary built from the commit under test and pinned by path, never
  whatever is installed on the path.
