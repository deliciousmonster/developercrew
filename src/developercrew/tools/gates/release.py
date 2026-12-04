# The gates that read a plan: placement, where a branch's tests sit against a target's
# upstream-practice.json, and test-layers, whether the diff adds a test under each layer the plan names.
import json
import re
from functools import lru_cache
from pathlib import Path

import click

from .core import SetupError, frontmatter, git, names, read, verdict

PROSE = ["**/*.md", "**/*.txt", "**/*.rst", "**/*.adoc"]
GLOB = re.compile(r"\*\*/|\*\*|\*|\?|\[[^\]]*\]|.", re.S)
FIXED = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
WILD = re.compile(r"[*?\[{]")
# A line names a system when a string literal or a build condition does, never a comment; a target's
# upstream-practice.json may replace these under platformCode.
PLATFORM_CODE = {
    "windows": ["([\'\"`])(win32|windows)\\1", r'\bcfg\(\s*(target_os\s*=\s*"windows"|windows)',
                r"^//go:build .*\bwindows\b", r"os\.name\s*==\s*(['\"])nt\1"],
    "darwin": ["([\'\"`])(darwin|macos)\\1", r'\bcfg\(\s*target_os\s*=\s*"macos"', r"^//go:build .*\bdarwin\b"],
    "linux": ["([\'\"`])linux\\1", r'\bcfg\(\s*target_os\s*=\s*"linux"', r"^//go:build .*\blinux\b"],
}


@lru_cache(maxsize=4096)
def glob_re(glob: str):
    """A pattern matching a whole path against a glob with **, *, ?, {a,b} and [...]."""
    out, depth = [], 0
    for t in GLOB.findall(glob):
        if t == "{" or depth and t in "},":
            depth += (t == "{") - (t == "}")
            out.append({"{": "(?:", "}": ")", ",": "|"}[t])
        else:
            out.append(FIXED.get(t, t if len(t) > 1 else re.escape(t)))
    return re.compile("".join(out))


def matches(globs, path: str) -> bool:
    return any(glob_re(glob).fullmatch(path) for glob in globs or ())


def load_json(path):
    if not Path(path).is_file():
        raise SetupError(f"{path} does not exist")
    return json.loads(read(path))


def check_practice(practice, source):
    """The parts of upstream-practice.json the gates read, checked, so a typo is exit 2 and not a pass."""
    def need(ok, what):
        if not ok:
            raise SetupError(f"{source}: {what}")
    need(isinstance((practice or {}).get("tests", {}).get("collect"), list), "tests.collect must list the globs that name a test file")
    need(isinstance(practice.get("legs"), list) and practice["legs"], "legs must list at least one CI leg")
    for leg in practice["legs"]:
        need(leg.get("name") and isinstance(leg.get("os"), list) and isinstance(leg.get("select"), list),
             f"each leg needs a name, an os list and a select list ({leg.get('name', 'unnamed')})")
        need(all(isinstance(s.get("collect"), list) for s in leg["select"]), f"{leg['name']}: each selection needs a collect list")
    return practice


def legs_collecting(practice, path):
    return [leg for leg in practice["legs"]
            if any(matches(s["collect"], path) and not matches(s.get("exclude"), path) for s in leg["select"])]


def is_test(practice, path):
    return matches(practice["tests"]["collect"], path) and not matches(practice["tests"].get("exclude"), path)


def plan_block(path, key: str, missing: str):
    """The plan's front matter list under key, which must be there and non-empty, so a gate never passes blind."""
    if not Path(path).is_file():
        raise SetupError(f"{path} does not exist")
    block = (frontmatter(read(path)) or {}).get(key)
    if block is None:
        raise SetupError(f"{path}: the front matter has no {key} {missing}")
    if not isinstance(block, list) or not block:
        raise SetupError(f"{path}: {key} must list at least one {key.rstrip('s')}")
    return block


def plan_tests(path):
    tests = plan_block(path, "tests", "block, so placement has nothing to check the plan against")
    if not all(isinstance(t, dict) and t.get("path") for t in tests):
        raise SetupError(f"{path}: each test needs a path")
    return [{"path": t["path"], "ci": t["ci"] if isinstance(t.get("ci"), list) else [t["ci"]] if t.get("ci") else []}
            for t in tests]


def platform_touches(practice, changes) -> dict:
    """For each system whose legs collect a test tree, the first file outside the test roots whose added lines
    name it in code."""
    systems = {os for leg in practice["legs"] if any(WILD.search(g) for s in leg["select"] for g in s["collect"])
               for os in leg["os"]}
    roots = [p[:p.rfind("/") + 1] for p in (WILD.split(g)[0] for g in practice["tests"]["collect"]) if "/" in p]
    code = [c for c in changes if not matches(PROSE, c[0]) and not is_test(practice, c[0])
            and not c[0].startswith(tuple(roots))]
    touched = {}
    for os, patterns in (practice.get("platformCode") or PLATFORM_CODE).items():
        regexps = [re.compile(p, re.I | re.M) for p in patterns] if os in systems else []
        if hit := next((path for path, lines in code if any(r.search(ln) for ln in lines for r in regexps)), None):
            touched[os] = hit
    return touched


def placement(practice, added, planned=(), touched=None):
    """Each test the branch adds or the plan names, the legs that collect it, and what is missing."""
    fresh = [path for path in added if is_test(practice, path)]
    report, findings = [], []
    for path in sorted({*fresh, *(t["path"] for t in planned)}):
        legs = legs_collecting(practice, path)
        report.append((path, [f"{leg['name']} [{', '.join(leg['os'])}]" for leg in legs]))
        systems = {os for leg in legs for os in leg["os"]}
        plan_os = next((t["ci"] for t in planned if t["path"] == path), [])
        findings += [(path, "no CI leg collects it")] if not legs else []
        findings += [(path, f"the plan needs a {os} leg to collect it, and none does") for os in plan_os if os not in systems]
        if path in fresh and legs:
            findings += [(path, f"the diff has {os} code ({file}), and no {os} leg collects it")
                         for os, file in (touched or {}).items() if os not in plan_os and os not in systems]
    return report, findings


def merge_base_of(repo, base, head=None) -> str:
    try:
        return git(repo, "merge-base", base, head or "HEAD").strip()
    except SetupError:
        raise SetupError(f"{repo}: base {base} does not resolve or shares no history with {head or 'HEAD'}") from None


def added_files(repo, base, head=None) -> list[str]:
    """Files added since the merge base, at head or in the working tree when head is omitted."""
    since = [merge_base_of(repo, base, head), *([head] if head else [])]
    added = names(git(repo, "diff", "--name-only", "--no-renames", "--diff-filter=A", "-z", *since))
    return added + ([] if head else names(git(repo, "ls-files", "-z", "--others", "--exclude-standard")))


def added_lines(repo, base, head=None) -> list[tuple[str, list[str]]]:
    """Each file the branch changes with the lines it adds; untracked files count whole."""
    since = [merge_base_of(repo, base, head), *([head] if head else [])]
    changes = []
    for line in git(repo, "diff", "-U0", "--no-color", "--no-renames", "--no-ext-diff", "--src-prefix=a/",
                    "--dst-prefix=b/", *since).split("\n"):
        if line.startswith("+++ "):
            changes.append((line[4:].removeprefix("b/"), []))
        elif line.startswith("+") and changes:
            changes[-1][1].append(line[1:])
    if not head:
        changes += [(p, read(Path(repo) / p).split("\n")) for p in names(git(repo, "ls-files", "-z", "--others", "--exclude-standard"))]
    return [change for change in changes if change[0] != "/dev/null"]


@click.command("placement")
@click.option("--practice", required=True, help="The target's upstream-practice.json.")
@click.option("--dir", "dir_", default=".")
@click.option("--base", required=True)
@click.option("--head", help="Read this commit instead of the working tree.")
@click.option("--plan", required=True, help="The plan whose tests block names the tests and their systems.")
def placement_command(practice, dir_, base, head, plan):
    """Whether the CI legs that run the branch's code collect the tests it adds."""
    practice = check_practice(load_json(practice), practice)
    planned = plan_tests(plan)
    touched = platform_touches(practice, added_lines(dir_, base, head))
    report, findings = placement(practice, added_files(dir_, base, head), planned, touched)
    for os, file in touched.items():
        click.echo(f"platform code: {os} in {file}")
    for path, legs in report:
        click.echo(f"{path}: {'; '.join(legs) or 'no leg'}")
    for path, message in findings:
        click.echo(f"{path}: placement: {message}")
    verdict(f"placement on {len(report)} tests against {base}", findings)


def plan_layers(path):
    layers = plan_block(path, "layers", "list, so there is no layer to check the diff against")
    if not all(isinstance(entry, dict) and entry.get("name") and entry.get("path") for entry in layers):
        raise SetupError(f"{path}: each layer needs a name and a path glob")
    return [(str(e["name"]), [str(p) for p in (e["path"] if isinstance(e["path"], list) else [e["path"]])]) for e in layers]


def layer_tests(layers, changes):
    """Each layer with the files under it to which the diff adds lines."""
    touched = [path for path, lines in changes if lines]
    return [(name, globs, sorted(p for p in touched if matches(globs, p))) for name, globs in layers]


@click.command("test-layers")
@click.option("--repo", default=".")
@click.option("--base", required=True)
@click.option("--head")
@click.option("--plan", required=True, help="The plan whose layers list names each layer's globs.")
def test_layers_command(repo, base, head, plan):
    """Whether the diff adds a test under each layer the plan names."""
    layers = layer_tests(plan_layers(plan), added_lines(repo, base, head))
    findings = []
    for name, globs, tests in layers:
        click.echo(f"{name} ({', '.join(globs)}): {', '.join(tests) or 'no test added'}")
        findings += [] if tests else [(name, f"the diff adds no test under {', '.join(globs)}")]
    for name, message in findings:
        click.echo(f"{name}: test-layers: {message}")
    verdict(f"test-layers on {len(layers)} layers against {base}", findings)
