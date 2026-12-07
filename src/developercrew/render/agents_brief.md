## What this is

A crew of agents that works software where it lives: it files issues a maintainer's agent can fix from, builds and
publishes the account's own plugins and apps, and serves customer deployments of a self-hosted product. It runs as
the `/developer` skill in Claude Code and is built on crewkit. `README.md` says what it does and how; the crew's
record of any one folder lives in that folder's `agents/`, never in this clone.

## Install

If the user opened Claude Code in this clone and asks you to "install the skill" (or anything like it), run, from this
folder:

```bash
uv run --project . developer install
```

It links `skills/developer` into `~/.claude/skills/`, copies the role agents to `~/.claude/agents/`, writes
`~/.config/developercrew/crew-path`, and adds the SessionStart, PreToolUse and SubagentStop hooks. Running it again
changes nothing. Report the prerequisite check it prints as it is, then tell the user to restart Claude Code and run
`/developer <folder>`. `uv run --project . developer uninstall` removes only what it added. If `uv run` fails fetching
`crewkit`, check that `https://github.com/deliciousmonster/crewkit` is reachable; don't work around a failed fetch.

## Layout

```
crew.spec.yaml          the one source; src/developercrew/config/, main.py, guard.py, the [tool.crewkit] tables and
                        tests/test_contract.py are generated from it
knowledge/              the crew's rules and procedures, and languages/, one profile per language (indexed below)
skills/developer/       SKILL.md, the router; flows/, one file per mode; roles/, each role's rendered prompt
src/developercrew/      render/ (this file, the agents and the policy), tools/ (gates, catalog, second opinion,
                        usage, workspace), run.py and crew.py (the headless CrewAI run)
.claude/                rendered: the role agents, roles.json (the guard's policy) and settings.json
templates/workspace/    a folder's agents/ record as it starts; interviews/ holds its setup interview
docs/                   the reference: guard, gates, second opinion, catalog, language profiles, CrewAI
tests/                  unittest
```

## Rules for working here

- Never write owner data (names, projects, accounts, paths) into this repository; `tests/test_private_terms.py`
  checks, and no file here carries an em or en dash, a home path or a session link.
- This file, `.claude/` and `skills/developer/roles/` are rendered: edit `crew.spec.yaml`, `knowledge/` or
  `src/developercrew/render/agents_brief.md`, then run `uv run crewkit spec generate .` and
  `uv run developer render run`.
- Run `uv run python -m unittest discover -s tests` and `uv run developer lint` before proposing a change.
- Changes are proposed to the user as a diff. Don't commit or push them; a maintainer releases through
  `scripts/push.sh`.
