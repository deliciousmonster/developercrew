# `developer render`: the role prompts, Claude Code agents, their permissions and INDEX.md from config/ and
# knowledge/; `task` prints one brief.
import re

import click

from developercrew.render.agents import CONFIG, PREFIX, ROOT, describe, differences, load, render, role_name, tasks


def task_block(text, name):
    """The lines of tasks.yaml that hold `name`'s entry, from its key to the line before the next key."""
    lines = text.split("\n")
    if f"{name}:" not in lines:
        return None
    start = end = lines.index(f"{name}:")
    while end + 1 < len(lines) and not re.match(r"[^\s#]", lines[end + 1]):
        end += 1
    while end > start and re.fullmatch(r"\s*(#.*)?", lines[end]):
        end -= 1
    return "\n".join(lines[start:end + 1])


def named_knowledge(text, known):
    """Knowledge names a task's text cites, as `knowledge/<name>.md` or a bare `<name>.md`, in order."""
    found = re.findall(r"(?:knowledge/)?([\w-]+(?:/[\w-]+)?)\.md", text, re.ASCII)
    return list(dict.fromkeys(n for n in found if n in known))


def brief(c, name):
    """One task's tasks.yaml entry, its role and tier, and the knowledge it names as paths; None for no such task."""
    if not (task := c.tasks.get(name)):
        return None
    _, _, role, tier = next(t for t in tasks(c) if t[0] == name)
    pass_alias = "" if tier == c.agents[role]["tier"] else \
        f'; pass `model: "{c.models["runtimes"]["claude_code"]["aliases"][tier]}"` to the Agent tool'
    agent = PREFIX + role_name(role, "<language>" if c.crew["roles"][role].get("languages") else None)
    named = named_knowledge(f"{task.get('description') or ''}\n{task.get('expected_output') or ''}", c.knowledge)
    inline = c.crew.get("inline_knowledge") or []
    rest = [f"- `<crew>/knowledge/{k}.md`: inlined in the agent's prompt." if k in inline else f"- {describe(c, k)}"
            for k in c.crew["roles"][role]["knowledge"] if k not in named]
    return "\n".join([
        f"# {name}", "", f"Runs as `{agent}` ({role}) at the {tier} tier{pass_alias}."
        " `<crew>` is the crew repository the skill's preamble resolved (`$DEVELOPERCREW_HOME` when set).", "",
        "```yaml", task_block((ROOT / CONFIG / "tasks.yaml").read_text(), name), "```", "",
        "## Knowledge the task names", "", "\n".join(f"- {describe(c, k)}" for k in named) or "None by name.", "",
        f"## The rest of the {role} role's knowledge", "", "\n".join(rest)]) + "\n"


@click.group(invoke_without_command=True)
@click.pass_context
def cli(ctx):
    """Render the crew's role prompts, agents, settings and INDEX.md (the default), or print one task's brief."""
    if ctx.invoked_subcommand is None:
        ctx.invoke(run)


@cli.command()
@click.option("--check", is_flag=True, help="Write nothing; exit 1 when a rendered file is out of date.")
def run(check=False):
    """Write skills/developer/roles/, .claude/agents/, .claude/roles.json, .claude/settings.json and INDEX.md."""
    files = render(load())
    stale, extra = differences(files)
    if check:
        for p in stale:
            click.echo(f"stale: {p}")
        for p in extra:
            click.echo(f"not rendered: {p}")
        click.echo("render: out of date; run developer render" if stale or extra else f"render: {len(files)} files current")
        raise SystemExit(1 if stale or extra else 0)
    for p in stale:
        (ROOT / p).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / p).write_text(files[p])
        click.echo(f"wrote {p}")
    for p in extra:
        click.echo(f"not rendered, left in place: {p}")
    click.echo(f"render: {len(files)} files, {len(stale)} written")


@cli.command()
@click.argument("name", metavar="TASK")
def task(name):
    """Print one task's brief: its tasks.yaml entry, role, tier and the knowledge it names."""
    c = load()
    if not (text := brief(c, name)):
        click.echo(f"no task {name}; tasks: {', '.join(c.tasks)}", err=True)
        raise SystemExit(2)
    click.echo(text, nl=False)
