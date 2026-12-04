# A local target

A path names work that lives on this machine, often the owner's own, and changes these rules:

- **No clone and no fork.** The checkout is the path. Read its own `AGENTS.md`, `CLAUDE.md` and
  README first; where they set rules for agents working there, they bind the crew too. Never edit,
  commit, stash, reset or switch branches in the owner's working tree; the one change made there is
  the fast-forward pull `developer workspace resolve` runs when the folder has a github.com remote.
- **Its own harness.** When the target carries one (lanes, a board, gates, skills, workflows, a
  never-list), read `<crew>/knowledge/target-harness.md` and the target's lane documents from disk,
  and use the target's tooling for every step it covers: its lane tool opens worktrees, its session
  gates and disk guard run first, its gate set and its validation workflows judge its code, and its
  board is worked through `board-read` and `board-write`. Without a lane tool, work in worktrees
  inside it at `<path>/.claude/worktrees/<slug>` (`knowledge/procedure-worktrees.md`), or in a copy
  when it is not a git repository, and remove them when the stage closes unless they hold the result.
- **The crew's role there.** Read the role the target folder records, observer or worker
  (`target-harness.md`, The crew's role here), and with none recorded act as an observer: read,
  review when asked, build and run nothing, and send each finding to the target's own session by
  message with its evidence. Put the role to the owner as a survey when the request needs more.
- **Who else is working there.** Run ListAgents before anything, and message a peer session whose
  name or working directory matches the target, saying what the crew will build and run there. Hold
  builds, suites and anything that binds ports while it is mid-measurement. Where the folder records
  that the target's work takes precedence, hold for it and never ask it to hold.
- **Nothing outbound, and the author the folder names.** No stage files, comments, pushes or
  publishes for a local target, even when it has a GitHub remote. Work the owner puts under another
  author follows that row in the folder (`target-harness.md`, Author per target). Findings, reproductions and failing tests go to the owner as a
  report, or to the target's session where the folder says so; filing them is not the crew's act.
- **Where its records go.** When the path is the working directory, its record is the workspace
  itself, `<path>/agents/`; a local path worked from another folder is recorded under that
  folder's `<ws>/targets/local-<name>/`, `<name>` the last path segment in lower case. Either way it
  is kept out of every public surface. Its `INTAKE.md` records the path, the remote if any and its
  tip at the start; its `AGENTS.md` (or the workspace's `state/state.md`) records the role, the author
  table, the target's never-list with sources, and its box rules.
- **Its workspace.** The folder `<path>/agents/` holds `AGENTS.md`, its map, and `CLAUDE.md`;
  `state/` with `workspace.yaml`, `state.md`, `decisions.md` and `findings.md`; and
  `journal/<date>.md`, `knowledge/`, `evidence/<date>/`, `tools/` and `archive/`.
  Only that folder's record goes there; the crew's general knowledge stays in the crew repository
  and is never copied in.
  - If it is absent, **Set up the workspace** (`modes/setup.md`) has already run; it commits nothing.
  - Read `state/state.md` before anything else; it is the state.
  - At each milestone, rewrite `state/state.md` (under about 8 KB, its Now by TASK id) and append the
    day's history to `journal/<date>.md`. Keep them as `state/workspace.yaml`'s `vcs` says: with
    `commit: yes`, commit both on the target's working branch, staged by path, under the author
    the workspace records; with `push: yes`, push through the target's own
    branch and PR rules. Anything left as `ask` goes to the owner once, as a survey, and the answer
    is written back to `state/workspace.yaml` with the date and to `state/decisions.md`.
  An observer writes nothing in the target beyond its workspace, and asks before creating one.
- Everything else, the roles, the reproduction rule, the gates and the reporting, runs as below,
  except where the target's harness covers the step.
