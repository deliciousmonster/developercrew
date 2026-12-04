# What every gate shares: the language profile, git, the branch's changes and the click group that
# turns a setup error into exit 2. README.md, Language profiles, defines the profile's fields.
import math
import os
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import click
import yaml

CREW_ROOT = Path(__file__).resolve().parents[4]
HUNK = re.compile(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
REQUIRED = {"language": str, "name": str, "extensions": list, "comments.max_lines": int, "limits.file_lines": int,
            "limits.function_lines": int, "functions.body": str, "functions.start": str, "duplication.min_tokens": int}


class SetupError(Exception):
    """Something a gate needs is missing or malformed: exit 2, never a pass."""


def tidy(text) -> str:
    return str(text).replace(str(Path.home()), "~")


def read(path) -> str:
    return Path(path).read_text(encoding="utf-8", errors="replace")


def git(cwd, *args) -> str:
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"}
    done = subprocess.run(["git", "-C", str(cwd), "-c", "core.quotePath=false", *args], capture_output=True,
                          text=True, errors="replace", env=env, stdin=subprocess.DEVNULL)
    if done.returncode:
        raise SetupError(f"git {args[0]}: {(done.stderr.strip().splitlines() or ['failed'])[0]}")
    return done.stdout


def try_git(cwd, *args) -> str | None:
    try:
        return git(cwd, *args)
    except SetupError:
        return None


def names(text: str) -> list[str]:
    return [name for name in text.split("\0") if name]


def frontmatter(text: str):
    match = re.match(r"---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.S)
    return yaml.safe_load(match[1]) if match else None


def touches(lines, start: int, end: int) -> bool:
    return bool(lines) and not lines.isdisjoint(range(start, end + 1))


def _compile(source):
    def compile_(pattern):
        try:
            return None if pattern is None else re.compile(pattern)
        except re.error as error:
            raise SetupError(f"{source}: the pattern {pattern} does not compile ({error})")
    return compile_


def _comments(c: dict, source, compile_) -> dict:
    doc = c.get("doc_max_lines", c["max_lines"])
    if doc != "unlimited" and not isinstance(doc, int):
        raise SetupError(f"{source}: comments.doc_max_lines must be a number or unlimited")
    for key in ("block", "doc_block"):
        if not all(isinstance(p, dict) and isinstance(p.get("open"), str) and isinstance(p.get("close"), str)
                   for p in c.get(key) or []):
            raise SetupError(f"{source}: comments.{key} entries need open and close")
    return {**{k: c.get(k) or [] for k in ("line", "doc_line", "block", "doc_block")},
            "ignore": [compile_(p) for p in c.get("ignore") or []], "doc_stop": compile_(c.get("doc_stop")),
            "max_lines": c["max_lines"], "doc_max_lines": math.inf if doc == "unlimited" else doc}


def check_profile(data, source) -> dict:
    """The profile's frontmatter, checked, with defaults filled and patterns compiled."""
    if not isinstance(data, dict):
        raise SetupError(f"{source} has no YAML frontmatter")
    for path, kind in REQUIRED.items():
        value = data
        for key in path.split("."):
            value = value.get(key) if isinstance(value, dict) else None
        if not isinstance(value, kind) or kind is list and not value:
            raise SetupError(f"{source}: {path} must be a {'non-empty list' if kind is list else kind.__name__}")
    if data["functions"]["body"] not in ("braces", "indent"):
        raise SetupError(f"{source}: functions.body must be braces or indent")
    compile_ = _compile(source)
    c, f = _comments(data["comments"], source, compile_), data["functions"]
    f = {**f, "start": compile_(f["start"]), "quotes": f.get("quotes", ['"', "'"])}
    lines = sorted(c["doc_line"] + c["line"], key=len, reverse=True)
    blocks = sorted(c["doc_block"] + c["block"], key=lambda b: -len(b["open"]))
    openers = lines + [b["open"] for b in blocks] + f["quotes"] + (["/"] if f.get("regex_literals") else [])
    return {**data, "exclude": data.get("exclude") or [], "manifests": data.get("manifests") or [],
            "comments": {**c, "starts": lines, "blocks": blocks}, "functions": f,
            "opener": re.compile("|".join(map(re.escape, openers))),
            "limits": {**data["limits"], "file_stop": compile_(data["limits"].get("file_stop"))},
            "classes": {"start": compile_((data.get("classes") or {}).get("start"))},
            "dependencies": data.get("dependencies") or {}}


def load_profile(name_or_path: str, root: Path = CREW_ROOT) -> dict:
    """A profile by language name from knowledge/languages/, or by path."""
    file = Path(name_or_path)
    if not file.is_file():
        file = root / "knowledge" / "languages" / f"{name_or_path}.md"
    if not file.is_file():
        raise SetupError(f"no language profile {name_or_path} (looked for {file})")
    return check_profile(frontmatter(read(file)), file)


def checkout(dir_) -> Path:
    root = try_git(Path(dir_).resolve(), "rev-parse", "--show-toplevel")
    if not root:
        raise SetupError(f"{dir_} is not inside a git checkout")
    return Path(root.strip())


def profile_files(root: Path, profile: dict) -> list[str]:
    """Tracked and unignored files the profile covers, outside its excluded prefixes."""
    listed = names(git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"))
    return sorted(p for p in set(listed) if p.endswith(tuple(profile["extensions"]))
                  and not p.startswith(tuple(profile["exclude"])) and (root / p).is_file())


def parse_added(diff: str) -> dict[str, set[int]]:
    """Added line numbers per path in the new side of a unified diff with no context."""
    added, file = {}, None
    for line in diff.split("\n"):
        if line.startswith("+++ "):
            path = line[4:].removesuffix("\t")
            file = None if path == "/dev/null" else path.removeprefix("b/")
            if file:
                added.setdefault(file, set())
        elif file and (hunk := HUNK.match(line)):
            start = int(hunk[1])
            added[file].update(range(start, start + int(hunk[2] or "1")))
    return added


def branch_changes(root: Path, base: str | None):
    """What the branch brings against base, working tree included, or None for the whole tree."""
    if not base:
        return None
    merge_base = (try_git(root, "merge-base", base, "HEAD") or "").strip()
    if not merge_base:
        raise SetupError(f"base {base} does not resolve or shares no history with HEAD")
    flags = ["--no-color", "--no-ext-diff", "--no-renames", "--src-prefix=a/", "--dst-prefix=b/"]
    added = parse_added(git(root, "diff", *flags, "-U0", merge_base))
    for path in names(git(root, "ls-files", "-z", "--others", "--exclude-standard")):
        added[path] = set(range(1, read(root / path).count("\n") + 2))
    return SimpleNamespace(merge_base=merge_base, added=added,
                           changed=names(git(root, "diff", "--name-only", "-z", merge_base)),
                           at_base=lambda path: try_git(root, "show", f"{merge_base}:{path}"))


class Guarded(click.Group):
    """A group whose commands exit 2 with one line on a setup error or an interrupt."""

    def invoke(self, ctx):
        try:
            return super().invoke(ctx)
        except (click.ClickException, click.exceptions.Exit, click.Abort):
            raise
        except (Exception, KeyboardInterrupt) as error:
            text = (str(error).strip() or "interrupted").splitlines()[0]
            click.echo(f"{ctx.invoked_subcommand or self.name}: {tidy(text)}")
            ctx.exit(2)


def verdict(summary: str, findings: list):
    """The closing line of a gate's report, and its exit: 1 on any finding, else 0."""
    click.echo(f"{summary}: {f'fail, {len(findings)} findings' if findings else 'pass'}")
    raise SystemExit(1 if findings else 0)
