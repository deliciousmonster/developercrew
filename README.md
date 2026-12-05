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
Once crewkit is installed (it's one `curl`, then `crewkit` in your agent; see [Getting started](https://github.com/deliciousmonster/crewkit#getting-started)),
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
   `agents/state/state.md` (or `agents/developer/state.md`, a record not yet lifted) at session start and
   after compaction. Running it again changes
   nothing; `developer doctor` repeats the prerequisite check, and `developer update` reports whether this clone or its
   crewkit pin is behind (once a day, changing nothing; `/developer` runs it first).
2. Restart Claude Code (or open a new session).
3. Run `/developer <folder>`. The crew keeps its record in that folder's `agents/`, never
   in the clone. `uv run --project . developer uninstall` removes only what the install added.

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

## Runtimes

Claude Code is the default runtime: `/developer` makes the session the Lead and every other role a
subagent it briefs, from the files `uv run developer render run` writes. Use it for all work.
CrewAI is the secondary, run only by an explicit `uv run run_crew` from `src/developercrew/`
on the shared `crewkit` package, `deliciousmonster/crewkit` (under CrewAI below). It is slower:
the first end-to-end baseline under CrewAI on the plan backend took 629 s and 55 model calls, each a
fresh `claude -p` process sent the whole transcript again, 4.9M prompt characters for 72k of reply.
crewkit 0.5.0 keeps one process per conversation and sends it only the new turns, which cut process
startup from 1.24 s to 0.14 s a call on a small benchmark; the crew-scale baseline has not been rerun.
Keep it for running the crew where Claude Code is not.

## Models and billing

Each role runs at a tier, and a task in `tasks.yaml` may set its own. It's `deep` (Opus) for the Lead, the Engineer,
the Maintainer proxy, the Editor, the Correspondent and the deployments roles; `chore` (Haiku) for the Janitor and the
Clerk; and `standard` (Sonnet) for the rest. `src/developercrew/config/models.yaml` maps each tier to a model.
To move a role or one task to another model or provider, give it a `model:` in `agents.yaml` or `tasks.yaml`
(`deep`, `openai:standard`, `openai/<model id>`; crewkit's [Models and billing](https://github.com/deliciousmonster/crewkit#models-and-billing)), then
run `developer render run` and the tests. A role at another provider still runs as a Claude subagent, so the guard
checks its tools, and hands its drafting and judging to its model through `crewkit model run`. `crewkit model show
<clone>` lists every role's and task's model.

Run as `/developer`, the crew bills whatever Claude Code is signed in with, which is your Claude plan unless it
uses an API key. The CrewAI path bills `CREW_LLM_BACKEND`, with `plan` going through `claude -p` and `api` through
`ANTHROPIC_API_KEY`.

## Layout

The repository is a CrewAI project (`crewai create crew` lays one out the same way), with three
additions: `skills/developer/` and the rendered `.claude/` and `INDEX.md`, which are the same crew
run by Claude Code, and `templates/workspace/`, a working folder's record as it starts.

```
crew.spec.yaml               the crew's source: its areas, headless run, guard, install tables and every config
                             file. `crewkit spec generate` writes config/*.yaml, main.py, guard.py, the
                             [tool.crewkit] tables and tests/test_contract.py from it; edit the spec, not those
knowledge/                   the crew's rules and procedures, each with frontmatter (summary, load_when)
  languages/                 one profile per language, selected at intake
src/developercrew/
  main.py                    generated: run_crew and dry_run, and `developer <area>` (one click group per
                             area, imported only when named, so the SessionStart hook stays cheap)
  run.py                     the headless CrewAI run, with the target argument resolved as /developer does
  guard.py                   generated: the PreToolUse and SubagentStop hooks, on tools/guard.py's gate
  crew.py                    DeveloperCrew().crew(tasks, inputs), built by crewkit from config/
  render/                    `developer render`: role prompts, agents, policy, settings, INDEX.md, task briefs
  config/
    agents.yaml tasks.yaml   CrewAI's schema: 16 roles; tasks in workflow order, each with its track
    crew.yaml                manager, inputs, tracks, each role's knowledge, parallelism, INDEX entries
    models.yaml tools.yaml   tiers per runtime; capabilities, permissions and bindings, the never-list
    layout.yaml              the record in a working folder: where it sits, its paths, its map
    lint/                    size-rule configs for the Go and TypeScript profiles
  tools/
    custom_tool.py           the CrewAI BaseTools tools.yaml binds (files.py, local.py, web.py, run.py)
    workspace.py             `developer workspace resolve|init|migrate`
    layout.py state.py       the layout as code; `developer memory state`, the SessionStart hook
    guard.py                 the SubagentStop gate, and what the guard's tests match rules through
    gates/                   `developer gates`: quality, placement, fails-on-base and test-layers gates
    catalog.py               `developer catalog`: the Cartographer's catalog builder and search
    second_opinion.py        `developer second-opinion`, the review leg on a non-Anthropic model
    usage.py                 `developer usage`: tokens and API list price per ticket, and the cycle's line
skills/developer/            the /developer skill: SKILL.md, modes/, and roles/, each role's rendered prompt
.claude/ INDEX.md            rendered by `developer render run`; never edited by hand (.claude/roles.json
                             is the policy guard.py reads)
templates/workspace/         what `developer workspace init` copies into <folder>/agents/
tests/                       uv run python -m unittest discover -s tests
```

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

`developer install` adds two hooks besides SessionStart, run by `src/developercrew/guard.py` from the
`.claude/roles.json` that `developer render` writes, in every permission mode, bypass included:

- PreToolUse, on Bash, Monitor (whose command runs in the same shell), MCP, Agent, Task, Workflow,
  Edit, Write, NotebookEdit, WebFetch and WebSearch, denies a crew role (an agent whose type is a
  rendered role, such as `developer-engineer-rust`) any command `tools.yaml` lists under `ask` or under
  an outbound capability the role does not hold, so an Engineer cannot file and a Janitor cannot ssh;
  any tool no capability it holds binds, so a Janitor cannot Edit; and any spawn, since every role
  runs as one copy. It denies the never-list to every agent, the Lead included, whose working
  directory is inside a workspace (a record at `agents/`, or one at `agents/developer/` not yet
  lifted). Reads and builds pass. A `general-purpose` agent is held to the
  never-list only, since it has no role.
- SubagentStop sends back, once, a role holding `gates` that edited code (not `.md`, not the
  record) with no passing `developer gates` run after its last edit.

A workspace whose practice differs sets a `roles:` section in its `state/workspace.yaml` (the template
shows it, commented out; `agents/developer/workspace.yaml` in a record not yet lifted), read on every call:

- `grant` and `revoke` map a role (`engineer` covers each `developer-engineer-<language>`, `*` every role) to
  capability names, so a project whose Engineers push their own lanes grants them `lane-push`.
- `never` adds rules no agent runs there, `general-purpose` included, such as `Bash(ssh *)`, and
  `subagents.never` rules only a subagent's call meets. Both join from every workspace above the
  working directory, so a checkout's rules also bind a worktree inside it that carries a record. A
  bare `mcp__<server>` names every tool of that server.
- `allow` lifts a guarded act for the Lead alone, never a subagent. `tools.yaml` splits its never-list
  in two: `claude_code.deny` holds the hard rules no workspace lifts (a sweeping add or commit, stash,
  `checkout --`, a push upstream, the Gmail sends and deletes, a subagent's `sdlc approve`), and
  `guarded` holds outward acts that fit one project and not another, each with an id and one line:
  `repo-create`, `repo-fork`, `image-push`, `registry-login` and `pr-review`. Each entry records the
  owner's answer, `{acts: [repo-create], words: "...", date: 2026-11-21}`, and one without both words
  and a date lifts nothing; the denial names the act's id and the entry that allows it. The Lead asks
  at project start (`skills/developer/modes/setup.md`). The crew's own clone has no workspace, so its
  `.claude/settings.json` denies both tiers.
- `gate.command` is the run that clears a gated role's edits there instead of `developer gates`, and
  a role that ends its report with `gate.hold` stops without one, for a project that holds builds
  until the operator's go.

It is a seatbelt, not a boundary. A rule meets each simple command as the shell runs it: split at its
operators outside quotes, with comments and heredoc bodies left out, each command substitution run
as its own command, `env`, `nohup`, `time`, `timeout`, `command`, `xargs`, `doppler run --` and `sh -c`
peeled off, git's global options (`-C`, `-c`) dropped and an output redirect read as `> <path>`. It fails
open if it cannot read its input. The rules in `knowledge/` still bind.

The record keeps to `agents/` inside the folder it serves rather than spreading across it, since a
repository's root belongs to its project. It takes the employment crew's shape: only `AGENTS.md`
(the map) and `CLAUDE.md` (`@AGENTS.md`) at its root, `state/` for the state, settings, decisions
and findings, and `journal/`, `knowledge/`, `evidence/`, `tools/`, `targets/` and `archive/` beside
it. `config/layout.yaml` declares it once: the paths code names, and what each file holds and when
to load it, which `developer workspace init` writes into the record's `AGENTS.md` and `developer
render` into `INDEX.md`. A record in the older `agents/developer/` layout is lifted into `agents/`
by `developer workspace migrate <folder> [--apply]` (crewkit's migrate): `git mv` for what is
tracked, refused with each collision listed before anything moves, and `archive/path-moves.md`
mapping each old path to its new one.

## Claude Code

    uv run developer render run          # writes skills/developer/roles/, .claude/ and INDEX.md
    uv run developer render run --check  # writes nothing; exits 1 when a rendered file is out of date
    uv run developer render task <task>     # prints one task's entry, its role and tier, and the knowledge it names

A role prompt inlines `rules` and `voice-and-claims`, the two `src/developercrew/config/crew.yaml` names under
`inline_knowledge`, and an Engineer its language profile. Every other knowledge file a role lists
renders as its path, its summary and when to read it, from the file's frontmatter.

`/developer [<path>] [@org/repo]`, with an optional issue number, URL, quoted description, goal or
`import <dir>`, starts the crew in the path (or the current directory) with the session as the Lead, on
that folder or on the repository named after it. `skills/developer/SKILL.md` is the skill itself, a router
that reads the arguments and the shared rules; each mode it can run (survey, verify, carry an issue,
build a product, deliver, pursue a goal, set up the workspace, import, and a local target) is a file under `skills/developer/modes/`,
read only when that mode runs. `developer install` links `~/.claude/skills/developer/` to the directory. A test
checks that every task, crew path and mode file it names exists.

## Configuration

| Variable | Meaning | Default |
|---|---|---|
| `DEVELOPER_ROOTS` | Extra folders the crew's file tools may read, `:`-separated | unset |

The Lead is the main session that runs `/developer`, which reads `skills/developer/roles/lead.md`
itself; it is never a subagent. The other roles are subagents the Lead briefs, one per unit of work.
`developer install` copies `.claude/agents/developer-<role>.md` to `~/.claude/agents/` (`agents_dir`
in `pyproject.toml`): a thin agent holding the name, the description, the tier's model id and a
pointer that has it read `skills/developer/roles/<role>.md` on every invocation, so a rendered change
reaches the next invocation with no restart, while a new role or a new description needs a new
session. The Engineer renders once per language profile, as `developer-engineer-<language>`, with
that profile inlined; intake records which one a target uses. A task whose tier differs from its
role's, such as `benchmark_issue` at deep for the Scout, is briefed with that tier's alias as the
`model`, and the Lead's prompt lists every task with its track and tier.

`.claude/settings.json` holds the permissions for a session in this repository: each outbound command
under `ask` and the never list under `deny`. A pattern matches the command as written, so `git -C <dir> push` needs its own pattern and a
quoted `git 'push'` escapes both; the rules in `knowledge/rules.md` bind, and the patterns are a
backstop. The Gmail tool names are the claude.ai connector's (`mcp__claude_ai_Gmail__*`); another
Gmail server changes the prefix in `src/developercrew/config/tools.yaml`.

## CrewAI

`pyproject.toml` makes this repository a CrewAI project (`[tool.crewai] type = "crew"`), pinned to
CrewAI 1.15.28. `src/developercrew/crew.py` points the shared `crewkit` package
(`deliciousmonster/crewkit`, a git dependency pinned to a release tag) at `src/developercrew/config/` and `knowledge/`, and `crewkit` builds a
hierarchical crew for any run of tasks, with the Lead as `manager_agent`. Each role's knowledge is
inlined into its backstory as an input, frontmatter stripped, since CrewAI's knowledge store embeds
documents and the crew runs on Anthropic models alone. CrewAI refuses a manager that holds tools, so
the outbound capabilities have no CrewAI binding: the crew prepares an act, and the owner, or the
Lead under Claude Code, performs it once the owner has asked. The crew's own tools are in
`src/developercrew/tools/`, registered by the class name `tools.yaml` binds; each runs from an
argument list, never a shell string, and refuses what its binding says it refuses. `DockerLocalTool`,
`BoardReadTool`, `BoxCleanupTool` and `SecretsStoreTool` are not built, and their `crewai_note` in
`tools.yaml` says why; crewkit skips a binding whose class is not registered.

    uv sync
    uv run dry_run <target> <slug> <language> "<request>" <task> [<task> ...]   # builds and prints, no model call
    uv run run_crew <target> <slug> <language> "<request>" <task> [<task> ...]
    uv run python -m unittest discover -s tests                                  # every tool and the render

`<target>` takes what `/developer` takes, through `developer workspace resolve`: `.` for the current
directory, a path, or a GitHub repository (`org/repo` or its URL), cloned to
`<clone_root>/<org>/<repo>` when missing. The clone root is `clone_root:` in the workspace's
`state/workspace.yaml`, else `$DEVELOPERCREW_CLONE_ROOT`, else `~/src`. A folder with a github.com remote gets
`git pull --ff-only` first, and one that cannot fast-forward is left as it was. The task's
`{target}` is then the target's record (the workspace for the working directory, or
`agents/targets/<repo>/` for a repository), and the checkout's path is added to the
request; a folder already inside a workspace passes as it is.

`CREW_LLM_BACKEND` picks the billing: `api` uses CrewAI's Anthropic provider and `ANTHROPIC_API_KEY`,
read from the environment or from `~/.config/developercrew/ANTHROPIC_API_KEY` at the point of
use; `plan` sends each model call through `claude -p` with the key stripped from its environment, so
it bills the plan Claude Code is signed in to; `auto`, the default, takes the key when one is set or
filed and the plan otherwise. `crewai run` calls `run_crew` with no arguments and so prints the usage;
use `uv run` to pass the inputs.

A task without an agent is the Lead's, and in the hierarchical process the manager then delegates it
to any worker; a task with one is delegated to that agent only. A task's `tier` builds a second agent
of the same role on that tier. A task's `track` reaches CrewAI in its config and is ignored there,
measured with CrewAI 1.15.23 on 2026-10-05. Gmail binds through `MCPServerAdapter` filtered to the tool names in
`src/developercrew/config/tools.yaml`, on a Gmail MCP server signed in as the acting account.

## Language profiles

A profile is `knowledge/languages/<language>.md`: YAML frontmatter the gates read, then prose the
Engineer works from (toolchain, commands, idioms, comments, size limits, duplication and bloat,
dependencies, soak and load). Intake picks the profile from the target's manifests and the target's
guide records it; the Scout builds the baseline with it; the Engineer renders once per profile. A
polyglot slug gets one Engineer per language, working in turn in the slug's one worktree under one
Reviewer. `frontend` and `typescript-node` share `package.json` as their manifest; intake tells them
apart by where the code runs, as the frontend profile's Toolchain says, and a full stack repository
takes both.

| Field | Meaning |
|---|---|
| `language` | The profile's name, equal to its file name |
| `name` | The language as a reader names it |
| `extensions` | File suffixes the gates read |
| `exclude` | Path prefixes the gates skip, such as build output and vendored code |
| `manifests` | Files that select the profile at intake; a branch that changes one runs the deps gate |
| `comments.line`, `comments.doc_line` | Line comment prefixes, doc prefixes checked first |
| `comments.block`, `comments.doc_block` | Block delimiters as `open` and `close` pairs |
| `comments.ignore` | Patterns for directive lines that are not prose, such as a build tag |
| `comments.doc_stop` | A pattern after which a doc comment's lines stop counting, such as its tags |
| `comments.max_lines`, `comments.doc_max_lines` | The limits, in lines that carry text; `unlimited` turns doc comments off |
| `limits.file_lines`, `limits.function_lines` | Size limits in lines of code, blanks and comments left out |
| `limits.file_stop` | A pattern after which a file's lines stop counting, such as a test module |
| `functions.body` | `braces` or `indent` |
| `functions.start` | A pattern for the line a function starts on; its first group names it |
| `functions.quotes` | String delimiters; a tripled one is a multi-line string |
| `functions.regex_literals` | True where `/.../` literals exist, so `//` inside one is not a comment |
| `classes.start` | A pattern for the line a class, struct or other type body starts on, for the catalog |
| `duplication.min_tokens` | The smallest token window counted as a duplicate |
| `dependencies.outdated`, `dependencies.audit` | Shell commands that exit non-zero on a finding |

The patterns are heuristics: a function signature that opens a brace outside its parentheses, or a
regex literal after an identifier, can mislead them, and the Reviewer's quality lens reads design
the gates cannot.

Where a profile names a linter's size rules, the config lives in `src/developercrew/config/lint/` with the limits
the profile states, so a target's own config is never touched: `go-size.yml` for golangci-lint v2,
and `crew.oxlintrc.json` and `crew.eslint.config.mjs` for TypeScript and JavaScript. The ESLint config
takes the TypeScript parser from the target's own install and skips `.ts` without one. Measured on
darwin: oxlint 1.83.0 loads the oxlint config and reports its rules, and ESLint 9.39.4 reports on
`.js` with no TypeScript parser installed. golangci-lint was not
installed, so `go-size.yml` has not run.

## Quality gates

    uv run developer gates all --profile <language> --dir <worktree> --base upstream/main
    uv run developer gates deps --profile <language> --dir <checkout>

`all` runs the comment, length and duplication gates; `deps` reads the network and runs by name.
With `--base`, a gate reports only what the branch brings, working tree included. Duplication uses
jscpd when it is on the path (`--jscpd on|off|auto`) and a built-in token-window hash otherwise; the
jscpd path has not run here. Exit 0 is a pass, 1 a finding, 2 a missing profile or checkout.
`knowledge/quality.md` says who runs them and when.

    uv run developer gates placement --practice <target>/upstream-practice.json --dir <checkout> \
      --base upstream/main [--head <ref>] --plan <target>/<slug>/plan.md

Two release gates run on product branches, `uv run developer gates fails-on-base` and
`uv run developer gates test-layers`, owned by the Reviewer, with `developer second-opinion` beside
them; the `release_gates` task records one that did not run as not run.

`placement` takes no profile and stays out of `all`. It lists each test file the branch adds and
each test the plan's front matter names, with the CI legs `upstream-practice.json` says collect it.
It exits 2 when `--plan` is missing or the plan has no `tests` block, and 1 on any of these: no leg
collects a test; no leg on a system the plan's `ci` list names collects it; or the diff names a
system in code outside the test directories, as `process.platform === 'win32'` does, and no leg on
that system collects an added test. A system counts for that last rule only when one of its legs
collects a tree of tests rather than named files, and the patterns that name one can be replaced
per target (`knowledge/upstream-practice.md`). `--head` reads a commit without checking it out.
It reads where a test sits, never whether it passes there.

    uv run developer gates fails-on-base --repo <checkout> --base upstream/main --head <ref> \
      [--test-cmd "<cmd>"] [--tests <glob>]... [--plan <plan.md>] [--practice <file>] [--setup "<cmd>"]...

`fails-on-base` makes a temporary worktree at the merge base of `--base` and `--head`, checks out
only the head's versions of the test files the branch adds or modifies, runs `--setup` steps in
order and then the test command once per test file, and repeats that in a worktree at the head. A
test file that passes on the base proves nothing, and one that fails at the head is broken; either
is exit 1. No changed test file, a failed setup step or a malformed command is exit 2. Test files
are those matching `--tests`, the paths in the plan's `tests` block, or `tests.collect` in
`upstream-practice.json`, and `**/*.test.*`, `**/*.spec.*`, `**/*_test.*` and `**/test_*.*` when
none is given. The command defaults to `node --test`, takes the file at `{file}` or at its end, and
runs without a shell: quotes group words, nothing expands, and `&&` is refused, so each build step
is its own `--setup`. A failure is reported by its exit and its first stderr line, or first stdout line when stderr is empty, never its argv.
The worktrees are removed on every path out, an interrupt included.

    uv run developer gates test-layers --repo <checkout> --base upstream/main [--head <ref>] --plan <plan.md>

`test-layers` reads the `layers` list of the plan's front matter, each layer a `name` and a `path`
glob or list of globs, and exits 1 when the diff adds lines to no file under some layer; a plan with
no `layers` list is exit 2. It reads where tests were added, not what they assert.

## The second opinion

    uv run developer second-opinion --diff <file|-> [--plan <file>] [--prompts <dir-or-file>]... \
      [--provider gemini|openai] [--model <id>] [--out <file>]

It sends a diff, its plan and a target's review prompts, such as a target's own
prompt files, to a model outside the Anthropic family and prints its findings as JSON:
`{provider, model, ran, reason?, findings: [{severity, file, line, claim, evidence}]}`, with
severity `must-fix`, `should-fix` or `note` and `line` null when none applies. A directory given to
`--prompts` is read for `.md`, `.txt`, `.yaml` and `.yml` files, dot entries skipped. The diff is cut
at 200,000 characters, the plan at 40,000 and the prompts at 120,000, each at a line break with a
note in the prompt and on stderr. A request times out after 180 seconds, and a 429 or 5xx is retried
once after its `Retry-After`, capped at 30 seconds, or 2 seconds without one. Exit 0 is a run, 1 a
provider failure or a response that does not parse, with the HTTP status and the provider's message
in `reason`, 2 a usage error or an unreadable input, and 3 no key file. The same JSON goes to stdout and to `--out`.

Prompt files are named in the request relative to the `--prompts` path given, so no local path goes with them.

The key file is looked for first, so a run without one exits 3 before it reads anything. Inputs carrying a token, a private key, a session link or this account's home path exit 4
with `ran: false`, and nothing is sent.
The key is read from `~/.config/developercrew/GEMINI_API_KEY` or `OPENAI_API_KEY` when the
request is built, and goes only into the header the provider requires; it is never taken from argv
or the environment, and any echo of it in a provider's error message is replaced with
`[redacted]`. A key file readable by group or others draws a warning. Without `--provider`, the
first key file that exists is used, Gemini before OpenAI. No key has been issued, so today every run
exits 3 with `ran: false` and `reason: "no key file for gemini or openai"`, or `"no key file for
<provider>"` when one is named. The owner enables it by writing the key to that file and running
`chmod 600` on it; nothing else changes.

`CREW_SECOND_OPINION_BASE_URL` replaces the provider's origin, for the tests' local stub only.
Checked against the providers' documentation on 2026-10-05: Gemini's `models.generateContent` at
`/v1beta/models/<model>:generateContent` with the `x-goog-api-key` header,
`generationConfig.responseMimeType` and `responseJsonSchema`, the text at
`candidates[].content.parts[].text`, and `gemini-3.8-flash` listed as its newest stable model;
OpenAI's `/v1/responses` with a bearer token, `text.format` of type `json_schema` with `strict`, the
text in `output[]` messages' `output_text` parts, and `gpt-6-astra` the model it recommends for
reasoning and coding. Assumed and not checked: both error bodies carrying `error.message`, Gemini
accepting this schema under `responseJsonSchema`, and either default model's quality on review.
Neither provider has been called; the tests run against a local stub.

## The catalog

    uv run developer catalog build --profile <language> --dir <first lane> --dir <lane> ... \
      --base upstream/main --merge <catalog.json> --out <catalog.json>
    uv run developer catalog find --catalog <catalog.json> <words...>

`build` records every file, function and class with its signature, callers and callees by name, a
body hash, and whether the branch touched it, plus clusters of symbols that share a token window or
an identical body. The first `--dir` is read whole and each further lane in what its branch brings,
and with `--base` clusters form only around touched code. Symbols come from Universal Ctags when it
is installed (not tried here, where only BSD ctags is) and from the profile's patterns otherwise.
The Cartographer writes each symbol's purpose, inputs, outputs and side effects and each cluster's
tag and canonical home; `--merge` carries them forward while the code is unchanged. `find` ranks
symbols by the words of their name, signature and purpose. Measured on darwin: three lanes of one
TypeScript repository against `upstream/main`, 1655 files and 10917 symbols, in about 9 seconds. `knowledge/catalog.md`
says how the lookup and the sweep use it.

## Tests

    uv run python -m unittest discover -s tests
    uv run developer render run --check
    uv run developer gates all --profile python --dir src

The tests check that the render is stable and current, the config's invariants, the framing and
parity reviews' place before code and before filing, the `/developer` skill's references, the crew's fit to a target with its own harness, board and box rules,
the gates, the placement, fails-on-base and test-layers gates and the catalog on fixtures and scratch
repositories, the second opinion against a local provider stub, and that no file here or
rendered carries an em or en dash, a home path, a session link or a welded hyphen.

### Private terms

The crew holds no owner's name, project or path. `tests/test_private_terms.py` runs crewkit's
`denylist.assert_clean` over the tracked files against the list at `$CREWKIT_PRIVATE_TERMS` or
`~/.config/crewkit/private-terms`, kept outside the repository; with no list it skips, and the
structural check for home paths and real email addresses still runs. `uv run crewkit denylist`
runs the same scan by hand. To stop a hit before it is committed, run it as a pre-commit hook:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: private-terms
        name: private terms
        entry: uv run crewkit denylist
        language: system
        pass_filenames: false
```

CI (`.github/workflows/ci.yml`) runs the term scan only when the repository secret `PRIVATE_TERMS`
is set: the step writes it to a temporary file and points `CREWKIT_PRIVATE_TERMS` at it. Without the
secret, and on forks, the step skips.
