# The quality gates on a checkout with a language profile: exit 0 on a pass, 1 on a finding, 2 when
# something is missing. knowledge/quality.md says what each gate checks and who runs it.
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import click

from .core import (Guarded, SetupError, branch_changes, checkout, load_profile, profile_files, read,
                   touches, verdict, tidy)
from .failsonbase import fails_on_base_command
from .release import placement_command, test_layers_command
from .scan import comment_runs, file_code_lines, find_duplicates, function_spans, tokenize

GATES = ["comments", "lengths", "duplication", "deps"]
HELP = {"all": "Every gate but deps, which reads the network.", "comments": "Comment runs over the profile's limit.",
        "lengths": "Files and functions over the profile's limits.", "duplication": "Token windows that appear twice.",
        "deps": "The profile's outdated and audit commands, which read the registry."}
MISSING = re.compile(r"command not found|no such (?:sub)?command|unrecognized subcommand|task '[^']+' not found|"
                     r"no plugin found", re.I)


def _scope(ctx):
    return [p for p in ctx.files if ctx.changes.added.get(p)] if ctx.changes else ctx.files


def gate_comments(ctx):
    c = ctx.profile["comments"]
    for path in _scope(ctx):
        for run in comment_runs(read(ctx.dir / path), c):
            limit = c["doc_max_lines"] if run["doc"] else c["max_lines"]
            if run["lines"] > limit and (not ctx.changes or touches(ctx.changes.added.get(path), run["start"], run["end"])):
                kind = "doc comment" if run["doc"] else "comment"
                yield path, run["start"], f"{kind} of {run['lines']} lines, over {limit}"


def gate_lengths(ctx):
    p, changes = ctx.profile, ctx.changes
    file_limit, limit = p["limits"]["file_lines"], p["limits"]["function_lines"]
    for path in _scope(ctx):
        text = read(ctx.dir / path)
        before = changes.at_base(path) if changes else None
        lines = file_code_lines(text, p)
        if lines > file_limit and (before is None or file_code_lines(before, p) <= file_limit):
            yield path, 1, f"file {'has' if before is None else 'grew to'} {lines} lines of code, over {file_limit}"
        old = {s["name"]: s for s in reversed(function_spans(before, p))} if before is not None else {}
        for span in function_spans(text, p):
            previous = old.get(span["name"])
            if span["lines"] <= limit or previous and previous["lines"] > limit:
                continue
            if not changes or touches(changes.added.get(path), span["start"], span["end"]):
                how = "grew to" if previous else "has"
                yield path, span["start"], f"function {span['name']} {how} {span['lines']} lines of code, over {limit}"


def gate_duplication(ctx):
    added = ctx.changes.added if ctx.changes else None
    files = [(path, tokenize(read(ctx.dir / path), ctx.profile)) for path in ctx.files]
    for a, b, tokens in find_duplicates(files, ctx.profile["duplication"]["min_tokens"], added):
        in_b = added is None or touches(added.get(b[0]), b[1], b[2])
        if in_b or touches(added.get(a[0]), a[1], a[2]):
            here, there = (b, a) if in_b else (a, b)
            yield here[0], here[1], f"{tokens} tokens repeat {there[0]}:{there[1]}-{there[2]}"


def gate_deps(ctx):
    p = ctx.profile
    if ctx.changes and not any(Path(path).name in p["manifests"] for path in ctx.changes.changed):
        ctx.notes.append("deps: skipped, the branch changes no manifest the profile names")
        return
    for kind in ("outdated", "audit"):
        if not (command := p["dependencies"].get(kind)):
            ctx.notes.append(f"deps: the profile names no {kind} command")
            continue
        try:
            done = subprocess.run(["sh", "-c", command], cwd=ctx.dir, capture_output=True, text=True,
                                  errors="replace", timeout=600, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            yield ".", 0, f"{kind} timed out after 600 s"
            continue
        output = done.stdout + done.stderr
        if done.returncode == 127 or MISSING.search(output):
            ctx.notes.append(f"deps: {kind} unavailable ({command.split(' ')[0]} is not installed here)")
        elif done.returncode:
            yield ".", 0, f"{kind} exited {done.returncode}: {' | '.join(output.strip().splitlines()[-5:])}"


RUNNERS = {"comments": gate_comments, "lengths": gate_lengths, "duplication": gate_duplication, "deps": gate_deps}


def run_gates(gates, profile, dir_=".", base=None):
    """The findings [(gate, path, line, message)], the notes and the file count."""
    root = checkout(dir_)
    ctx = SimpleNamespace(profile=profile, dir=root, files=profile_files(root, profile),
                          changes=branch_changes(root, base), notes=[])
    findings = [(gate, *finding) for gate in gates for finding in RUNNERS[gate](ctx)]
    return findings, ctx.notes, len(ctx.files)


@click.group(cls=Guarded)
def cli():
    """The quality gates: exit 0 on a pass, 1 on a finding, 2 when something is missing."""


def _profiled(gate: str):
    @cli.command(gate, help=HELP[gate])
    @click.option("--profile", required=True, help="A language under knowledge/languages/, or a profile file.")
    @click.option("--dir", "dir_", default=".", help="Any directory inside the checkout.")
    @click.option("--base", help="Report only what the branch brings against this ref.")
    def command(profile, dir_, base):
        profile = load_profile(profile)
        gates = [g for g in GATES if g != "deps"] if gate == "all" else [gate]
        findings, notes, files = run_gates(gates, profile, dir_, base)
        for name, path, line, message in findings:
            click.echo(f"{path}:{line}: {name}: {message}")
        for note in notes:
            click.echo(f"note: {tidy(note)}")
        scope = f"what the branch brings against {base}" if base else "the whole tree"
        verdict(f"gates {', '.join(gates)} with {profile['language']} on {files} files, {scope}", findings)


for _gate in ["all", *GATES]:
    _profiled(_gate)
for _command in (placement_command, fails_on_base_command, test_layers_command):
    cli.add_command(_command)
__all__ = ["cli", "run_gates", "SetupError"]
