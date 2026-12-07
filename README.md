# developercrew

A crew of agents that works software where it lives. Start it in a folder, or point it at one, and
it keeps its record of the work in that folder's `agents/`, versioned however the folder
is: committed with the code, kept by a synced drive, or not at all. This repository holds the
mechanics alone (roles, tasks, tools, knowledge and the renderer) and nothing
about any one owner, target or account, so the same crew runs in any project.

It works three tracks. On the issue track it files issues a maintainer's agent can fix from: the
reproduction, a failing test written into the issue as code, the invariant and the upstream design
that applies, and no fix branch, rebase or pull request unless a maintainer asks and the owner
decides. On the product track it authors, gates, soaks, publishes and markets its own plugins and
apps for a product. On the deployments track it serves a product the owner's own company ships as a
self-hosted runtime: customer engagements from intake to handover, with every act on a customer
host waiting on the owner naming that host. Public work is attributed to whatever account the working
directory's own credentials act as, which the workspace records and every outward act re-reads
(`knowledge/acting-account.md`). The roles run in a hierarchical process with the Lead as
manager. The definitions live once, in `src/developercrew/config/` and `knowledge/`, and render to
Claude Code subagents; CrewAI reads the same YAML.

## Quickstart

developercrew is built on [crewkit](https://github.com/deliciousmonster/crewkit), which installs and upgrades it and supplies its renderer and guard.
Once crewkit is installed (it's one `curl`, then `crewkit` in your agent; crewkit's [Quickstart](https://github.com/deliciousmonster/crewkit#quickstart)),
type this in Claude Code:

```
/crewkit install deliciousmonster/developercrew
```

crewkit clones the crew at its newest release and shows you everything it would add to your agent. It installs
only on your yes, after the crew's tests pass. Restart Claude Code, then run `/developer <folder>`.
`/crewkit upgrade developercrew` and `/crewkit uninstall developercrew` manage it from there. It's built and tested
on Claude Code; on Codex, Cursor, opencode or Gemini CLI it installs with its guard advisory (crewkit's
[Agents](https://github.com/deliciousmonster/crewkit#agents)).

It needs macOS or Linux, with git and [uv](https://docs.astral.sh/uv/). Without crewkit, install it from a clone.

1. Clone it anywhere and install the skill:
   ```bash
   git clone https://github.com/deliciousmonster/developercrew && cd developercrew
   uv run --project . developer install
   ```
   It links `skills/developer` to `~/.claude/skills/developer`, writes
   `~/.config/developercrew/crew-path`, and adds a `SessionStart` hook to `~/.claude/settings.json`,
   `uv run --no-sync --project <clone> developer memory state`, which prints the nearest
   `agents/state/state.md` at session start and
   after compaction. Running it again changes
   nothing; `developer doctor` repeats the prerequisite check, and `developer update` reports whether this clone or its
   crewkit pin is behind (once a day, changing nothing; `/developer` runs it first).
2. Restart Claude Code (or open a new session).
3. Run `/developer <folder>`. The crew keeps its record in that folder's `agents/`, never
   in the clone. `uv run --project . developer uninstall` removes only what the install added.

## Usage

`/developer [<path>] [@org/repo]`, with an optional issue number, URL, quoted description, goal or
`import <dir>`, starts the crew in the path (or the current directory) with the session as the Lead, on
that folder or on the repository named after it. `skills/developer/SKILL.md` is the skill itself, a router
that reads the arguments and the shared rules; each mode it can run (survey, verify, carry an issue,
build a product, deliver, pursue a goal, set up the workspace, import, and a local target) is a file under `skills/developer/flows/`,
read only when that mode runs. `developer install` links `~/.claude/skills/developer/` to the directory. A test
checks that every task, crew path and mode file it names exists.

| Variable | Meaning | Default |
|---|---|---|
| `DEVELOPER_ROOTS` | Extra folders the crew's file tools may read, `:`-separated | unset |

The tools the roles run are commands of their own, each with a page:

    uv run developer gates all --profile <language> --dir <worktree> --base upstream/main   # docs/gates.md
    uv run developer catalog find --catalog <catalog.json> <words...>                     # docs/catalog.md
    uv run developer second-opinion --diff <file|-> [--plan <file>]                       # docs/second-opinion.md
    uv run developer usage                                                                # tokens and API price per ticket

## How it works

| Role | Tier | Tracks | What it does |
|---|---|---|---|
| Lead | deep | all three | Decomposes work, integrates after rerunning each gate, owns the owner's surveys and every outbound act |
| Scout | standard | both | Intake, the baseline, the engineering intake, reproducing a defect and writing its failing test and issue, product intake, landing records and the issue benchmark, the three-hourly upstream check |
| Cartographer | standard | both | The context brief: upstream's notes and primitives for an issue, the upstream APIs for a product change; the catalog and its consolidation sweep on deep |
| Editor | deep | all three | The crew's voice and the issue-quality check; cold reads of everything filed or published, and of customer drafts and handovers |
| Correspondent | deep | both | Reads maintainer and user replies and drafts answers in Gmail for the owner to send; the poll task runs on standard |
| Engineer | deep | products | Design before code and the build of one product change in one worktree, in the language its profile names |
| Reviewer | standard | products | Adversarial, quality and operator-experience lenses on a scratch copy, in rounds; owns the fails-on-base and test-layers release gates and runs the second opinion; a fresh Reviewer reproduces each must-fix |
| Maintainer proxy | deep | products | Reads a product plan and branch as the target's maintainers would: the framing review before code, the parity review before release |
| Soak operator | standard | products | The soak and load harness, soak hours on the pack that will publish, the CI legs this machine skips; the only role that runs Docker |
| Release manager | standard | products | The account's packages, weekly dependency upkeep, and each release's outbound act prepared for the Lead |
| Advocate | standard | products | READMEs, package metadata, docs pages, release notes and announcement drafts, every claim sourced to a soak or test run; drafts only |
| Deployment engineer | deep | deployments | Provisioning, install, TLS and DNS, secrets, rolling upgrade and rollback, backup and restore, monitoring; cited runbooks rehearsed on staging; acts on a host only on the owner's authorization for that host |
| Customer engineer | deep | deployments | Customer intake, access requests, change windows, per-change sign-off and the handover; the only role that speaks to a customer, and drafts only |
| Security reviewer | deep | deployments | The threat model per deployment and the review of TLS, mutual TLS, secrets, authentication, isolation and data handling; blocks a change on an open must-fix |
| Janitor | chore | all three | Keeps a shared build box above its disk floor: a lane's build output deleted as its gate returns, queued lanes and the compiler cache trimmed under the floor, finished lanes, merged clean worktrees and stale temp dirs swept; kills nothing |

"Both" is the issue and product tracks. On a target with its own agent harness the crew follows that
harness and its never-list and adds only the roles it lacks (`knowledge/target-harness.md`): it
works as the observer or the worker the owner set, under the author the target's record names for
each kind of work, through the target's own lanes, gates, skills and board, the last bound as
`board-read` and `board-write` to whatever tracker the record names. On a machine shared with other
sessions every role that builds or runs keeps to `knowledge/shared-box.md`: peers asked first, build
slots and the disk floor counted across sessions, and quiet-box holds for load-sensitive runs.

`src/developercrew/config/tasks.yaml` lists the tasks with a `track` each, and a test holds every task to a role that serves its track.

The Lead is the main session that runs `/developer`, which reads `skills/developer/roles/lead.md` itself; it is never
a subagent. The other roles are subagents the Lead briefs, one per unit of work. `developer install` copies
`.claude/agents/developer-<role>.md` to `~/.claude/agents/`: a thin agent holding the name, the description, the
tier's model id and a pointer that has it read `skills/developer/roles/<role>.md` on every invocation, so a rendered
change reaches the next invocation with no restart, while a new role or a new description needs a new session. The
Engineer renders once per language profile ([docs/languages.md](docs/languages.md)), as
`developer-engineer-<language>`, with that profile inlined.

`crew.spec.yaml` is the one source: `crewkit spec generate .` writes `src/developercrew/config/`, `main.py`, the guard
entry, the `[tool.crewkit]` tables and the contract test from it, and `developer render run` writes the role prompts,
the agents, `.claude/roles.json` and `AGENTS.md`. A role prompt inlines `rules` and `voice-and-claims` and an
Engineer its language profile; every other knowledge file a role lists renders as its path, its summary and when to
read it. The guard hooks read `.claude/roles.json` on every call, so an Engineer can't file and a Janitor can't ssh
([docs/guard.md](docs/guard.md)).

The Lead, the Engineer, the Maintainer proxy, the Editor, the Correspondent and the deployments roles run at `deep`
(Opus), the Janitor and the Clerk at `chore` (Haiku), the rest at `standard` (Sonnet); `crewkit model show <clone>`
lists them, and crewkit's [docs/models.md](https://github.com/deliciousmonster/crewkit/blob/main/docs/models.md) says how to move one and who pays. CrewAI reads the same
YAML as a slower secondary runtime ([docs/crewai.md](docs/crewai.md)).

## Workspace

The record keeps to `agents/` inside the folder it serves rather than spreading across it, since a
repository's root belongs to its project. It takes the employment crew's shape: only `AGENTS.md`
(the map) and `CLAUDE.md` (`@AGENTS.md`) at its root, `state/` for the state, settings, decisions
and findings, and `journal/`, `knowledge/`, `evidence/`, `tools/`, `targets/` and `archive/` beside
it. `config/layout.yaml` declares it once: the paths code names, and what each file holds and when
to load it, which `developer workspace init` writes into the record's `AGENTS.md` and `developer
render` into `AGENTS.md`. `developer workspace migrate <folder> [--from <dir>] [--apply]` (crewkit's
migrate) gathers agent files kept elsewhere into it and puts loose evidence and knowledge in shape.

A record rebuilds from what made it. `config/layout.yaml` (from `crew.spec.yaml`) names the function that
computes its derived file (the map in `AGENTS.md`) and, for every other file, the role that writes it.
`developer workspace verify <folder>` rebuilds `<folder>/agents/` twice in a scratch folder, its files linked rather
than copied, and passes when every file has a rule and the second rebuild changes nothing; `workspace rebuild` writes
the copy and `workspace apply` refreshes the map in place. Setup's account and versioning questions are an
interview, `interviews/onboard.yaml`: `developer workspace interview <folder> next|answer` relays it, `workspace
onboard` writes its answers into `state/workspace.yaml` with its comments kept, and `workspace extract` reads them back
out of any record. `workspace upgrade` brings a record an older release built up to this one. `developer workspace` and `developer
usage` are crewkit's commands (crewkit.rebuild, crewkit.usage): the crew's own `resolve`, `init` and `migrate` are
its words on the first, named in the layout's `workspace.commands`, and a bare `developer usage` prints each ticket's
row, as the spec's `usage.default: keys` says. `developer flow
<mode>` prints a mode's head or one of its sections (crewkit.flow), and `crewkit tool add`, `crewkit flow add` and
`crewkit onboard add` grow the crew from an interview, a frame or a question, each through `crew.spec.yaml`.

The layout is read over crewkit's [standard](https://github.com/deliciousmonster/crewkit/blob/main/docs/standard.md), with the record's `root` at `agents/`.

## Development

```sh
uv run python -m unittest discover -s tests       # the render, the config, the gates, the catalog, the second opinion
uv run crewkit spec generate . --check            # the generated files match crew.spec.yaml
uv run developer render run --check               # the rendered files match config/ and knowledge/
uv run developer lint                             # config/, the flows' tools and crewkit's standard
uv run developer gates all --profile python --dir src
```

The tests also check that no file here or rendered carries an em or en dash, a home path, a session link or a welded
hyphen, and `tests/test_private_terms.py` runs crewkit's denylist over the tracked files (crewkit's
[docs/private-terms.md](https://github.com/deliciousmonster/crewkit/blob/main/docs/private-terms.md)). crewkit is pinned in `pyproject.toml` to a release tag. A release
moves the pin if it needs to, runs `uv lock` and the tests, bumps `version`, adds its `CHANGELOG.md` entry and is
tagged `vX.Y.Z`; pushes go through `scripts/push.sh`.

## License

MIT; see `LICENSE`.
