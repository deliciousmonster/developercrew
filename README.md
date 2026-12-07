# developercrew

A crew of agents that works software where it lives. Start it in a folder, or point it at one, and it keeps its
record of the work in that folder's `agents/`. That record is versioned however the folder is: committed with the
code, kept by a synced drive, or not at all. This repository holds only the mechanics (roles, tasks, tools, knowledge
and the renderer) and nothing about any one owner, target or account, so the same crew runs in any project.

It works three tracks. On the issue track it files issues a maintainer's agent can fix from, with the reproduction, a
failing test written into the issue as code, the invariant and the upstream design that applies. It won't open a fix
branch or pull request unless a maintainer asks and the owner decides. On the product track it authors, gates, soaks,
publishes and markets the account's own plugins and apps. And on the deployments track it serves a self-hosted
runtime the owner's own company ships, from a customer's intake to the handover, with every act on a customer host
waiting until the owner names that host.

Public work is attributed to whatever account the working directory's own credentials act as. The workspace records
it, and every outward act re-reads it (`knowledge/acting-account.md`).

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

`/developer [<path>] [@org/repo]` starts the crew in the path (or the current directory), with the session as the
Lead, on that folder or on the repository named after it. After it can come an issue number, a URL, a quoted
description, a goal in plain words, or `import <dir>`. `skills/developer/SKILL.md` is a router that reads those
arguments and the shared rules. Each mode it can run (survey, verify, carry an issue, build a product, deliver,
pursue a goal, set up the workspace, import, or a local target) is a file under `skills/developer/flows/`, read only
when that mode runs.

| Variable | Meaning | Default |
|---|---|---|
| `DEVELOPER_ROOTS` | Extra folders the crew's file tools may read, `:`-separated | unset |

The roles' own tools are commands too, and each has a page:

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

"Both" is the issue and product tracks, and a test holds every task in `tasks.yaml` to a role that serves its
track. On a target with its own agent harness, the crew follows that harness and its never-list and adds only the roles
it lacks (`knowledge/target-harness.md`). There it works as the observer or the worker the owner set, under the author
the target's record names, through the target's own lanes, gates, skills and board. On a machine shared with other
sessions, every role that builds or runs keeps to `knowledge/shared-box.md`, so peers are asked first and build slots
and the disk floor are counted across sessions.

Whichever session runs `/developer` is the Lead; it reads `skills/developer/roles/lead.md` itself and isn't ever a
subagent. Every other role is a subagent it briefs, one per unit of work. `developer install` copies each
`.claude/agents/developer-<role>.md` to `~/.claude/agents/`, a thin agent holding the role's name, description and
model, and a pointer to `skills/developer/roles/<role>.md`. Since the role reads that file on every invocation, a
rendered change reaches the next one with no restart. A new role or description won't load until a new session. The Engineer
renders once per language profile ([docs/languages.md](docs/languages.md)), as `developer-engineer-<language>`.

From `crew.spec.yaml`, `crewkit spec generate .` writes `src/developercrew/config/`, `main.py`, the guard entry, the
`[tool.crewkit]` tables and the contract test. Then `developer render run` writes the role prompts, the agents,
`.claude/roles.json` and `AGENTS.md`. Each prompt inlines `rules` and `voice-and-claims` (an Engineer, its language
profile too) and lists every other knowledge file it may need with a line on when to read it. The guard hooks read
`.claude/roles.json` on every call, which is why an Engineer can't file and a Janitor can't ssh
([docs/guard.md](docs/guard.md)).

Most roles run at `standard` (Sonnet). The Lead runs at `deep` (Opus), as do the Engineer, the Maintainer proxy, the
Editor, the Correspondent and the deployments roles, while the Janitor and the Clerk run at `chore` (Haiku). `crewkit
model show <clone>` lists them, and crewkit's [docs/models.md](https://github.com/deliciousmonster/crewkit/blob/main/docs/models.md) says how to move one and who pays.
CrewAI reads the same YAML as a slower, secondary runtime ([docs/crewai.md](docs/crewai.md)).

## Workspace

In the folder it serves, the record keeps to `agents/`, since a repository's root belongs to its project. Inside it
sits the standard workspace ([crewkit's standard](https://github.com/deliciousmonster/crewkit/blob/main/docs/standard.md)): `AGENTS.md` (the map) and `CLAUDE.md` at its
top, with `state/` for state, settings, decisions and findings, and `journal/`, `knowledge/`, `evidence/`, `tools/`,
`targets/`, `archive/` and `sdlc/` beside it. `config/layout.yaml` declares it once, and `developer workspace migrate
<folder> [--from <dir>] [--apply]` gathers agent files kept elsewhere into it.

A record rebuilds from what made it. For the one derived file (the map) the layout names the function that computes
it, and for every other file, the role that writes it. So `developer workspace verify <folder>` rebuilds the record
twice in a scratch folder and passes only when every file has a rule and the second rebuild changes nothing.

```sh
developer workspace verify <folder>              # rebuild twice in scratch; passes when nothing moves
developer workspace apply <folder>               # refresh the map in place
developer workspace interview <folder> next      # setup's account and versioning questions, one at a time
developer workspace upgrade <folder>             # bring a record an older release built up to this one
developer sdlc --ws <folder> status              # where a project stands, and its next gate
```

Setup's answers land in `state/workspace.yaml` with its comments kept, and `workspace extract` reads them back out of
any record. To grow the crew itself, `crewkit tool add`, `crewkit flow add` and `crewkit onboard add` each work
through `crew.spec.yaml`.

## Development

```sh
uv run python -m unittest discover -s tests       # the render, the config, the gates, the catalog, the second opinion
uv run crewkit spec generate . --check            # the generated files match crew.spec.yaml
uv run developer render run --check               # the rendered files match config/ and knowledge/
uv run developer lint                             # config/, the flows' tools and crewkit's standard
uv run developer gates all --profile python --dir src
```

Besides the render, the config and the gates, the tests check that no file here or rendered carries an em or en
dash, a home path, a session link or a welded hyphen. `tests/test_private_terms.py` runs crewkit's denylist over the
tracked files ([docs/private-terms.md](https://github.com/deliciousmonster/crewkit/blob/main/docs/private-terms.md)).

In `pyproject.toml`, crewkit is pinned to a release tag. A release moves the pin if it needs to, runs `uv lock` and
the tests, bumps `version`, adds its `CHANGELOG.md` entry and is tagged `vX.Y.Z`. Pushes go through `scripts/push.sh`, and that's the only way they go out.

## License

MIT; see `LICENSE`. It covers the crew, never a record it keeps in someone's folder.
