# The rendered files, from config/ and knowledge/: role prompts in skills/developer/roles/, a thin agent per role
# in .claude/agents/ that points at its prompt (`developer install` copies them), the policy, settings, AGENTS.md.
import json
import os
import re
from pathlib import Path
from types import SimpleNamespace

import click
import yaml
from crewkit.crew import agents as kit
from crewkit.inference import models as model_refs
from crewkit.crew import render as ck

from developercrew.tools import layout
from developercrew.tools.state import lead_rules

ROOT = Path(__file__).resolve().parents[3]
CONFIG = "src/developercrew/config"
AGENTS = ".claude/agents"
ROLES = "skills/developer/roles"
PREFIX = "developer-"
# Role prompts name no clone path: the agent file that pointed here holds the real one, set at install.
CREW_IS = ("`<crew>` is the crew repository: `$DEVELOPERCREW_HOME` when set, else the folder that holds"
           " `skills/developer/roles/`, where the role prompt you were told to read lives.")
COMMAND = "developer render"
NOTICE = ck.notice(COMMAND, "src/developercrew/config/ and knowledge/")
Error = click.ClickException


def frontmatter(text):
    m = re.match(r"---\r?\n([\s\S]*?)\r?\n---\r?\n?", text)
    return (yaml.safe_load(m[1]), text[m.end():]) if m else (None, text)


def load(root=ROOT):
    """Everything the renderer reads; a knowledge file's frontmatter gives its `summary` and `load_when`."""
    root = Path(root)
    docs = lambda d: {p.stem: frontmatter(p.read_text()) for p in sorted((root / d).glob("*.md"))}  # noqa: E731
    knowledge = docs("knowledge")
    for name, (meta, _) in knowledge.items():
        if not (meta or {}).get("summary") or not meta.get("load_when"):
            raise Error(f"knowledge/{name}.md: frontmatter needs summary and load_when")
    names = ("agents", "tasks", "tools", "models", "crew")
    return SimpleNamespace(
        **{n: yaml.safe_load((root / CONFIG / f"{n}.yaml").read_text()) for n in names},
        knowledge={n: body for n, (_, body) in knowledge.items()}, meta={n: m for n, (m, _) in knowledge.items()},
        languages=docs("knowledge/languages"), config_files=sorted(os.listdir(root / CONFIG)))


kebab = kit.kebab


clean = ck.clean


def embed(markdown, depth):
    """Markdown with its title line dropped and every other heading `depth` levels deeper."""
    fenced, out = False, []
    for line in re.sub(r"^# .*\n+", "", markdown, count=1).split("\n"):
        fenced ^= bool(re.match(r"\s*```", line))
        out.append("#" * depth + line if not fenced and re.match(r"#{1,6} ", line) else line)
    return "\n".join(out).strip()


def fill(text, values):
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m[1], f"<{m[1]}>"), clean(text))


def model(c, tier):
    try:
        return kit.model(c.models, tier)
    except ValueError as e:
        raise Error(f"{CONFIG}/{e}")


def title(c, name):
    m = re.search(r"(?m)^# (.*)", c.knowledge[name])
    return m[1] if m else name


def capabilities(c, role):
    return kit.capabilities(c.tools, role)


def tasks(c):
    """(name, task, role, tier) in tasks.yaml order; a task with no agent is the manager's."""
    for name, task in c.tasks.items():
        role = task.get("agent") or c.crew["manager"]
        yield name, task, role, task.get("tier") or c.agents[role]["tier"]


def describe(c, name, path=None):
    meta = c.meta[name]
    return f"{path or f'`<crew>/knowledge/{name}.md`'}: {clean(meta['summary'])} Read it when {clean(meta['load_when'])}."


def task_model(c, name, role, tier, own):
    """'' when a task runs on its role's model; else what the Lead passes, or the model the role hands it to."""
    task = c.tasks[name]
    if task.get("model"):
        choice = model_refs.for_task(c.models, c.agents, c.tasks, name)
        if choice.text == model_refs.for_role(c.models, c.agents, role).text:
            return ""
        alias = model_refs.claude_code(c.models, choice)
        return f' (`model: "{alias}"`)' if alias else f" (on `{choice.text}`, through `crewkit model run`)"
    return "" if tier == own else f' (`model: "{c.models["runtimes"]["claude_code"]["aliases"][tier]}"`)'


def task_section(c, role):
    own = c.agents[role]["tier"]
    rows = ["Each brief carries its task in full, from `uv run --project <crew> developer render task <task>`; work from"
            " the brief, and print a task this way when a brief names one without its entry.", "",
            "| Task | Track | Tier | Takes the output of |", "|---|---|---|---|"]
    for name, task, r, tier in tasks(c):
        if r == role:
            alias = task_model(c, name, role, tier, own)
            context = ", ".join(f"`{n}`" for n in task.get("context") or [])
            rows.append(f"| `{name}` | {task.get('track') or 'both'} | {tier}{alias} | {context} |")
    return "\n".join(rows)


def only_sections(markdown, headings, where):
    """The `## ` sections of a knowledge file that a role's inline_sections names, in the file's order."""
    chunks = re.split(r"(?m)^(?=## )", markdown)
    named = lambda chunk, h: chunk.startswith(f"## {h}\n")  # noqa: E731
    for h in headings:
        if not any(named(chunk, h) for chunk in chunks):
            raise Error(f'{CONFIG}/crew.yaml: {where} names "{h}", which is no section')
    return "".join([chunks[0], *(ch for ch in chunks[1:] if any(named(ch, h) for h in headings))]).strip()


def knowledge_section(c, role, language):
    """The inlined knowledge, then every other listed doc as a path, a summary and when to read it."""
    parts, inline, config = [], c.crew.get("inline_knowledge") or [], c.crew["roles"][role]
    for name in config["knowledge"]:
        if name not in c.knowledge:
            raise Error(f"{CONFIG}/crew.yaml: {role} names knowledge/{name}.md, which does not exist")
    sections = config.get("inline_sections") or {}
    for name in (n for n in config["knowledge"] if n in inline):
        text = c.knowledge[name]
        body = only_sections(text, sections[name], f"{role}.inline_sections.{name}") if sections.get(name) else text
        parts += [f"### {title(c, name)}", "", embed(body, 2), ""]
    if on_demand := [n for n in config["knowledge"] if n not in inline]:
        parts += ["### Read when the work begins", "", f"These are not in this prompt. {CREW_IS} Read a file whole with"
                  " the Read tool when its work begins, and before acting on what it covers.", ""]
        parts += [describe(c, n, f"- `<crew>/knowledge/{n}.md`, {title(c, n)}") for n in on_demand] + [""]
    if language:
        data, body = c.languages[language]
        parts += [f"### Language profile: {data['name']}", "", embed(body, 2), ""]
    return "\n".join(parts).strip()


def lead_section(c):
    rows = ["| Task | Track | Role | Tier | Claude Code agent |", "|---|---|---|---|---|"]
    for name, task, role, tier in tasks(c):
        agent = PREFIX + role_name(role, "<language>" if (c.crew["roles"].get(role) or {}).get("languages") else None)
        agent = "this session" if role == c.crew["manager"] else f"`{agent}`"
        who = clean(c.agents[role]["role"]).replace("{language} ", "", 1)
        rows.append(f"| `{name}` | {task.get('track') or 'both'} | {who} | {tier} | {agent} |")
    languages = ", ".join(f"`{n}` ({data['name']})" for n, (data, _) in c.languages.items())
    return "\n".join([
        "## The crew and the order of work", "",
        "The tasks run in this order: the shared intake, then the issue track from identify_and_reproduce to"
        " drift_check, then the product track from product_intake to dependency_upkeep, the owner's split of"
        " 2026-10-05, then the deployments track from customer_intake to handover, for a target the owner's company"
        " ships. The Janitor's tasks, clean_after_gate, reclaim_under_floor and sweep_box, run beside any track: as"
        " each lane's gate returns, when free space reads under the floor, and when a sweep is asked for. A task runs"
        " only under a role that serves its track. A task whose tier differs from its role's is briefed with that"
        f" tier's model alias. Engineer agents exist per language profile: {languages}.", "",
        "\n".join(rows), "", "## Running side by side", "",
        "\n".join(f"- {clean(rule)}" for rule in c.crew["parallelism"])])


def role_name(role, language=None):
    """A role's file name and, with PREFIX, its Claude Code agent type: `reviewer`, `engineer-rust`."""
    return f"{kebab(role)}{f'-{language}' if language else ''}"


HIERARCHY = """You run as a subagent under the Lead, the main session, and report to it alone. `<record>` is the
`agents/` folder, or its `targets/<name>/`, that your brief names.

- After this prompt, read `<record>/knowledge/roles/{name}.md` if it exists, then the files it names, and
  nothing more until a trigger in one of them fires. For anything else, find it in
  `<record>/knowledge/INDEX.md` or grep the record. Ask the Lead for what is not there; never guess it.
- Report in ten lines or fewer: what ran and what it showed, each claim measured or expected, with
  commands and paths. Longer output goes into a file the report names.
- Put no question to the owner and survey no one: a decision goes back to the Lead.
- Spawn nothing. One copy of you runs per brief, and the guard denies Agent, Task and Workflow."""


def role_file(c, role, language=None):
    """The role's prompt, which its agent reads at the start of every invocation."""
    agent, config = c.agents[role], c.crew["roles"][role]
    values = {"language": c.languages[language][0]["name"]} if language else {}
    lines = [*ck.opening(NOTICE, agent, lambda text: fill(text, values)), "",
             f"Tracks served: {' and '.join(config.get('tracks') or [])}.", ""]
    lines += [lead_rules(config["standing_rules"])] if config.get("standing_rules") else []
    lines += [lead_section(c), ""] if role == c.crew["manager"] else ["## Context and the Lead", "", HIERARCHY.format(
        name=role_name(role)), ""]
    choice = model_refs.for_role(c.models, c.agents, role)
    lines += ["## Your tasks", "", task_section(c, role), "",
              *([model_refs.bridge(choice), ""] if choice.provider != "anthropic" else []),
              *ck.capabilities_section(c.tools, role), "",
              "## Knowledge", "", knowledge_section(c, role, language), "",
              "## Background work", "", kit.BACKGROUND]
    return "\n".join(lines)


def pointer_file(c, role, language=None):
    """The thin agent Claude Code caches per session, pointing at the prompt it never caches."""
    description = re.sub(r"\s+", " ", clean(c.crew["roles"][role]["claude_code"]["description"]))
    description += f" This one works in {c.languages[language][0]['name']}." if language else ""
    choice = model_refs.for_role(c.models, c.agents, role)
    claude = choice.model if choice.provider == "anthropic" else model(c, c.agents[role]["tier"])
    return ck.pointer(PREFIX + role_name(role, language), description, claude,
                      f"{{crew_path}}/{ROLES}/{role_name(role, language)}.md", NOTICE, kind="role prompt",
                      holds="your tasks, capabilities, rules and knowledge")


def roles(c, subagents=False):
    """(role, language) for each rendered role, each Engineer once per language profile; the Lead, which runs as
    the main session and never as a subagent, only when not `subagents`."""
    return [(role, language) for role in c.agents if not (subagents and role == c.crew["manager"])
            for language in (list(c.languages) if c.crew["roles"][role].get("languages") else [None])]


def settings_file(c):
    cc = [cap.get("claude_code") or {} for cap in c.tools["capabilities"].values()]
    perms = {k: list(dict.fromkeys(p for x in cc for p in x.get(k) or [])) for k in ("allow", "ask")}
    # The crew's own clone has no workspace to lift a guarded act, so its deny list holds both tiers.
    perms["deny"] = list(dict.fromkeys([*(c.tools["never"]["claude_code"]["deny"] or []), *guarded_rules(c)]))
    settings = {"$schema": "https://json.schemastore.org/claude-code-settings.json", "permissions": perms}
    return json.dumps(settings, indent="\t", ensure_ascii=False) + "\n"


def guarded_rules(c):
    return [r for act in (c.tools["never"].get("guarded") or {}).values() for r in act["rules"]]


def roles_file(c):
    """.claude/roles.json, the policy tools/guard.py enforces from Claude Code's hooks (crewkit.crew.agents.policy)."""
    names = {PREFIX + role_name(role, language): role for role, language in roles(c, subagents=True)}
    # Every role runs as one copy and spawns nothing: the Lead fans out by Workflow (crewkit 0.10's `parallel`).
    return ck.role_policy(c.tools, names, layout.LAYOUT, command=COMMAND, source=f"{CONFIG}/tools.yaml", gated="gates",
                          parallel={role: 0 for role in c.agents})


BRIEF = Path(__file__).with_name("agents_brief.md")


def index_file(c):
    """AGENTS.md: the hand-written brief, then one line per knowledge file, language profile, config file and workspace file."""
    line = lambda path, holds, when: f"- `{path}`: {clean(holds)} Load: {clean(when)}."  # noqa: E731
    inline, index = c.crew.get("inline_knowledge") or [], c.crew["index"]
    notice = NOTICE.replace("src/developercrew/config/ and knowledge/", "src/developercrew/render/agents_brief.md, "
                            "src/developercrew/config/crew.yaml and the frontmatter of knowledge/")
    lines = ["# developercrew: agent brief", "", notice, "", BRIEF.read_text().rstrip("\n"), "", "## Index", "",
             "What each file holds and when to load it. The Lead reads this file, the workspace's `state/state.md` and"
             " `state/workspace.yaml`, and a target's `AGENTS.md` and `INTAKE.md` at the start of work, and every other file"
             " only on its trigger. `uv run developer render task <task>` prints one task's brief with the knowledge"
             " it names.", "", "### Knowledge, in this repository", ""]
    lines += [line(f"knowledge/{n}.md", f"{title(c, n)}. {clean(m['summary'])}"
                   f"{' Inlined in every agent.' if n in inline else ''}", m["load_when"]) for n, m in c.meta.items()]
    lines += [line(f"knowledge/languages/{n}.md", f"Language profile, {d['name']}: what selects it, and how its code"
                   " is built, tested and gated. Inlined in its Engineer.",
                   f"intake picks {d['name']}, or a gate runs with this profile") for n, (d, _) in c.languages.items()]
    lines += ["", "### Config, in this repository", ""]
    for file in c.config_files:
        key = file if index["config"].get(file) else f"{file}/"
        if not index["config"].get(key):
            raise Error(f"{CONFIG}/crew.yaml: index.config has no entry for {CONFIG}/{file}")
        lines.append(line(f"{CONFIG}/{key}", index["config"][key]["holds"], index["config"][key]["load_when"]))
    lines += ["", "### The workspace, `<ws>`", ""]
    lines += [line(f"<ws>/{p}", e["holds"], e["load_when"]) for p, e in layout.MAP.items()]
    return "\n".join(lines) + "\n"


def render(c):
    """Every rendered file, by its path from the repository root."""
    for role in c.agents:
        if role not in c.crew["roles"]:
            raise Error(f"{CONFIG}/crew.yaml: no roles entry for {role}")
    files = {f"{ROLES}/{role_name(r, lang)}.md": role_file(c, r, lang) for r, lang in roles(c)}
    files |= {f"{AGENTS}/{PREFIX}{role_name(r, lang)}.md": pointer_file(c, r, lang) for r, lang in roles(c, True)}
    return files | {".claude/settings.json": settings_file(c), ".claude/roles.json": roles_file(c), "AGENTS.md": index_file(c)}


def differences(files, root=ROOT):
    """Paths whose text on disk differs from `files`, and agent or role files on disk that `files` lacks."""
    return ck.differences(files, root, [AGENTS, ROLES])
