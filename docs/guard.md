# The guard

`developer install` adds two hooks besides SessionStart, run by `src/developercrew/guard.py` from the
`.claude/roles.json` that `developer render` writes, in every permission mode, bypass included:

- PreToolUse, on Bash, Monitor (whose command runs in the same shell), MCP, Agent, Task, Workflow,
  Edit, Write, NotebookEdit, WebFetch and WebSearch, denies a crew role (an agent whose type is a
  rendered role, such as `developer-engineer-rust`) any command `tools.yaml` lists under `ask` or under
  an outbound capability the role does not hold, so an Engineer cannot file and a Janitor cannot ssh;
  any tool no capability it holds binds, so a Janitor cannot Edit; and any spawn, since every role
  runs as one copy. It denies the never-list to every agent, the Lead included, whose working
  directory is inside a workspace (a record at `agents/`). Reads and builds pass. A `general-purpose` agent is held to the
  never-list only, since it has no role.
- SubagentStop sends back, once, a role holding `gates` that edited code (not `.md`, not the
  record) with no passing `developer gates` run after its last edit.

A workspace whose practice differs sets a `roles:` section in its `state/workspace.yaml` (the template
shows it, commented out), read on every call:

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
  at project start (`skills/developer/flows/setup.md`). The crew's own clone has no workspace, so its
  `.claude/settings.json` denies both tiers.
- `gate.command` is the run that clears a gated role's edits there instead of `developer gates`, and
  a role that ends its report with `gate.hold` stops without one, for a project that holds builds
  until the operator's go.

It is a seatbelt, not a boundary. A rule meets each simple command as the shell runs it: split at its
operators outside quotes, with comments and heredoc bodies left out, each command substitution run
as its own command, `env`, `nohup`, `time`, `timeout`, `command`, `xargs`, a launcher's `run ... --` and `sh -c`
peeled off, git's global options (`-C`, `-c`) dropped and an output redirect read as `> <path>`. It fails
open if it cannot read its input. The rules in `knowledge/` still bind.

## Settings in this repository

`.claude/settings.json` holds the permissions for a session in this repository: each outbound command
under `ask` and the never list under `deny`. A pattern matches the command as written, so `git -C <dir> push` needs its own pattern and a
quoted `git 'push'` escapes both; the rules in `knowledge/rules.md` bind, and the patterns are a
backstop. The Gmail tool names are the claude.ai connector's (`mcp__claude_ai_Gmail__*`); another
Gmail server changes the prefix in `src/developercrew/config/tools.yaml`.
