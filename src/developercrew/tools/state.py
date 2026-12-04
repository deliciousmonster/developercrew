# `developer memory state`, the SessionStart hook: inside a record it prints crewkit's primary edicts, the Lead's rules,
# the record's state.md and crewkit's sdlc line, together capped at 8 KB, as additionalContext; elsewhere nothing.
import json
import os
import sys
from pathlib import Path

import click
import yaml
from crewkit.agents import LEAD_WAKE, edicts

from developercrew.tools import layout

CAP = 8192
CREW = Path(__file__).resolve().parents[1] / "config" / "crew.yaml"


def lead_rules(rules: list[str] | None = None) -> str:
    """The Lead's standing rules as numbered markdown under their heading, crew.yaml's when `rules` is None, then
    crewkit's wake rules (agents.LEAD_WAKE)."""
    if rules is None:
        crew = yaml.safe_load(CREW.read_text(encoding="utf-8"))
        rules = crew["roles"][crew["manager"]].get("standing_rules") or []
    items = "\n".join(f"{i}. {' '.join(str(r).split())}" for i, r in enumerate(rules, 1))
    head = "## Standing rules\n\nThe Lead follows these in every session and after every /compact.\n\n"
    return f"{head}{items}\n\n{LEAD_WAKE}\n" if rules else ""


def find_repo(cwd) -> Path | None:
    """The folder at or above `cwd` whose record, in either layout (layout.record), holds a state file."""
    found = layout.record(cwd)
    return found[0] if found and (found[0] / found[1]["state"]).is_file() else None


def sdlc_line(ws: Path) -> str:
    """crewkit's stage and next gate for the workspace's projects, after the state; none in the older layout."""
    from crewkit.sdlc import line

    try:
        return f"\n## SDLC\n\n{line(ws)}\n"
    except (OSError, ValueError) as e:  # a half-written deliverable must not cost the session its state
        return f"\n## SDLC\n\n`developer sdlc status` failed here: {e}\n"


def render(repo: Path, cap: int = CAP) -> str:
    lay = layout.record(repo)[1]
    file, ws = repo / lay["state"], repo / lay["workspace"]
    tail = sdlc_line(ws) if lay is layout.LAYOUTS[0] else ""
    cap -= len(tail.encode())
    mapped = ("mapped by its AGENTS.md (state/, journal/, knowledge/, evidence/, targets/)" if lay is layout.LAYOUTS[0] else
              "in the layout before 2026-10-28, which `developer workspace migrate` lifts into agents/")
    text = (f"# Developer crew workspace for `{repo}`\n\nPrinted by the developer crew's `developer memory state` from `{file}`. "
            f"The rest of this folder's record is in\n`{ws}/`, {mapped}.\n\n{file.read_text(errors='replace').strip()}\n")
    if len(text.encode()) <= cap:
        return text + tail
    note = f"\n[cut at {cap} bytes; Read {file} for the rest]\n"
    cut = text.encode()[: cap - len(note.encode())].decode(errors="ignore")
    return (cut[: cut.rfind("\n") + 1] if cut.rfind("\n") > 0 else cut) + note + tail


def read_stdin(given_cwd, stream=None) -> str:
    """The hook's stdin, or '' with --cwd, on a terminal, or when it cannot be read."""
    stream = stream or sys.stdin
    try:
        return "" if given_cwd or stream is None or stream.isatty() else stream.read()
    except (OSError, ValueError):
        return ""


def hook_cwd(given_cwd, stdin: str) -> str:
    if given_cwd:
        return given_cwd
    try:
        cwd = json.loads(stdin).get("cwd") if stdin.strip() else None
    except (ValueError, AttributeError):
        cwd = None  # not the hook's JSON; keep the working directory
    return cwd if isinstance(cwd, str) else os.getcwd()


@click.command()
@click.option("--cwd", help="Start here and read no stdin.")
@click.option("--text", is_flag=True, help="Print the text without the hook's JSON.")
def state(cwd, text):
    """Print the nearest workspace's state.md for a SessionStart hook."""
    repo = find_repo(hook_cwd(cwd, read_stdin(cwd)))
    if repo:
        rules = f"{edicts()}\n{lead_rules()}"  # crewkit's primary edicts before the Lead's own rules
        out = f"{rules}\n{render(repo, CAP - len(rules.encode()) - 1)}" if rules else render(repo)
        hook = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": out}}
        sys.stdout.write(out if text else json.dumps(hook, ensure_ascii=False, separators=(",", ":")) + "\n")


cli = click.Group("memory", commands=[state], help="The SessionStart hook.")
