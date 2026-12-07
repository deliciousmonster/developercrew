# The CrewAI runtime

Claude Code is the default runtime; CrewAI is the secondary, run only by an explicit `uv run run_crew` from
`src/developercrew/`, for running the crew where Claude Code isn't. It's slower: on the plan backend, the
first end-to-end baseline under CrewAI took 629 s and 55 model calls. Each call was a fresh `claude -p`
process sent the whole transcript again, 4.9M prompt characters for 72k of reply. Version 0.5.0 of crewkit
keeps one process per conversation and sends it only the new turns, which cut process startup from 1.24 s
to 0.14 s a call on a small benchmark; the crew-scale baseline hasn't been rerun.

In `pyproject.toml`, `[tool.crewai] type = "crew"` makes this repository a CrewAI project, pinned to
CrewAI 1.15.28. The module `src/developercrew/crew.py` points the shared `crewkit` package
(`deliciousmonster/crewkit`, a git dependency pinned to a release tag) at `src/developercrew/config/`
and `knowledge/`. From there `crewkit` builds a hierarchical crew for any run of tasks, with the Lead as
`manager_agent`. Each role's knowledge is inlined into its backstory as an input, frontmatter stripped,
since CrewAI's knowledge store embeds documents and the crew runs on Anthropic models alone. Because
CrewAI refuses a manager that holds tools, the outbound capabilities have no CrewAI binding: the crew
prepares an act, and the owner, or the Lead under Claude Code, performs it once the owner has asked.

In `src/developercrew/tools/` are the crew's own tools, registered by the class name `tools.yaml` binds.
Each runs from an argument list, never a shell string, and refuses what its binding says it refuses.
The four tools `DockerLocalTool`, `BoardReadTool`, `BoxCleanupTool` and `SecretsStoreTool` aren't built,
and their `crewai_note` in `tools.yaml` says why. If a binding's class isn't registered, crewkit skips it.

    uv sync
    uv run dry_run <target> <slug> <language> "<request>" <task> [<task> ...]   # builds and prints, no model call
    uv run run_crew <target> <slug> <language> "<request>" <task> [<task> ...]
    uv run python -m unittest discover -s tests                                  # every tool and the render

The `<target>` argument takes what `/developer` takes, through `developer workspace resolve`: `.` for the current
directory, a path, or a GitHub repository (`org/repo` or its URL), cloned to
`<clone_root>/<org>/<repo>` when missing. If the workspace's `state/workspace.yaml` sets `clone_root:`,
that's the clone root; else `$DEVELOPERCREW_CLONE_ROOT`, else `~/src`. Any folder with a github.com remote
gets `git pull --ff-only` first, and one that can't fast-forward is left as it was. Then the task's
`{target}` is the target's record (the workspace for the working directory, or
`agents/targets/<repo>/` for a repository), and the checkout's path is added to the
request. A folder already inside a workspace passes as it is.

Billing is picked by `CREW_LLM_BACKEND`: `api` uses CrewAI's Anthropic provider and `ANTHROPIC_API_KEY`,
read from the environment or from `~/.config/developercrew/ANTHROPIC_API_KEY` at the point of
use. With `plan`, each model call goes through `claude -p` with the key stripped from its environment,
so it bills the plan Claude Code is signed in to. The default, `auto`, takes the key when one is set or
filed and the plan otherwise. Since `crewai run` calls `run_crew` with no arguments, it prints the usage;
use `uv run` to pass the inputs.

If a task has no agent, it's the Lead's, and in the hierarchical process the manager then delegates it
to any worker; a task with one is delegated to that agent only. Setting a task's `tier` builds a second
agent of the same role on that tier. As measured with CrewAI 1.15.23 on 2026-10-05, a task's `track`
reaches CrewAI in its config and is ignored there. Gmail binds through `MCPServerAdapter` filtered to
the tool names in `src/developercrew/config/tools.yaml`, on a Gmail MCP server signed in as the acting
account.
