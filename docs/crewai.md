# The CrewAI runtime

Claude Code is the default runtime; CrewAI is the secondary, run only by an explicit `uv run run_crew` from
`src/developercrew/`, for running the crew where Claude Code is not. It is slower:
the first end-to-end baseline under CrewAI on the plan backend took 629 s and 55 model calls, each a
fresh `claude -p` process sent the whole transcript again, 4.9M prompt characters for 72k of reply.
crewkit 0.5.0 keeps one process per conversation and sends it only the new turns, which cut process
startup from 1.24 s to 0.14 s a call on a small benchmark; the crew-scale baseline has not been rerun.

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
