# The fails-on-base gate: each test file a branch changes fails on its base with only the test changes
# applied, and passes at its head, each side built in a temporary worktree removed on every path out.
import errno
import shlex
import signal
import subprocess
import tempfile
from pathlib import Path

import click

from .core import SetupError, checkout, git, names, tidy, try_git, verdict
from .release import check_practice, is_test, load_json, matches, merge_base_of, plan_tests

DEFAULT_TESTS = ["**/*.test.*", "**/*.spec.*", "**/*_test.*", "**/test_*.*"]
OPERATORS = {"&&", "||", "|", ";", "&", ">", "<", ">>"}


def split_args(text: str) -> list[str]:
    """A command line split as a POSIX shell would, with no expansion and no operators."""
    try:
        argv = shlex.split(text)
    except ValueError:
        raise SetupError("a command has an unterminated quote") from None
    if not argv:
        raise SetupError("a command is empty")
    if OPERATORS & set(argv):
        raise SetupError("a command runs without a shell, so give each step its own --setup")
    return argv


def with_file(argv, file):
    """The command for one test file: {file} replaced where it appears, else the file appended."""
    if any("{file}" in arg for arg in argv):
        return [arg.replace("{file}", file) for arg in argv]
    return [*argv, file]


def run_command(argv, cwd, timeout: float):
    """(exit, first stderr line or stdout's when stderr is empty), never the argv."""
    try:
        done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=timeout,
                              stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "timeout", f"timed out after {timeout:g} s"
    except OSError as error:
        return 127, f"{Path(argv[0]).name} did not start ({errno.errorcode.get(error.errno, 'error')})"
    first = [line.strip() for line in (done.stderr + "\n" + done.stdout).split("\n") if line.strip()]
    return done.returncode, first[0] if done.returncode and first else ""


def describe(result) -> str:
    return f"exit {result[0]}" + (f": {tidy(result[1])[:200]}" if result[1] else "")


def test_selector(tests=(), plan=None, practice=None):
    """Test paths from --tests globs, a plan's tests and a practice file's tests.collect; DEFAULT_TESTS without."""
    globs = [*tests, *(t["path"] for t in plan_tests(plan))] if plan else list(tests)
    known = check_practice(load_json(practice), practice) if practice else None
    globs = globs if globs or known else DEFAULT_TESTS
    return lambda path: matches(globs, path) or bool(known and is_test(known, path))


def _side(label, cwd, setups, command, files, timeout):
    for setup in setups:
        if (result := run_command(setup, cwd, timeout))[0] != 0:
            raise SetupError(f"setup on {label} failed, {describe(result)}")
    return [run_command(with_file(command, file), cwd, timeout) for file in files]


def fails_on_base(repo, base, head="HEAD", test_cmd="node --test", setup=(), selected=None, timeout=900.0):
    """Each changed test file with its result on the base, test changes applied, and at the head."""
    root = checkout(repo)
    merge_base = merge_base_of(root, base, head)
    if not (head_sha := (try_git(root, "rev-parse", "--verify", f"{head}^{{commit}}") or "").strip()):
        raise SetupError(f"head {head} does not resolve")
    changed = names(git(root, "diff", "--name-only", "--no-renames", "--diff-filter=AM", "-z", merge_base, head_sha))
    if not (files := sorted(filter(selected or test_selector(), changed))):
        raise SetupError(f"no test file changes between {merge_base[:9]} and {head}, so there is nothing to fail on base")
    plan = ([split_args(s) for s in setup], split_args(test_cmd), files, timeout)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    with tempfile.TemporaryDirectory(prefix="crew-fails-on-base-") as scratch:
        try:
            git(root, "worktree", "add", "--detach", "--quiet", f"{scratch}/base", merge_base)
            git(f"{scratch}/base", "checkout", head_sha, "--", *files)
            on_base = _side("base", f"{scratch}/base", *plan)
            git(root, "worktree", "add", "--detach", "--quiet", f"{scratch}/head", head_sha)
            on_head = _side("head", f"{scratch}/head", *plan)
        finally:
            for side in ("base", "head"):
                try_git(root, "worktree", "remove", "--force", f"{scratch}/{side}")
            git(root, "worktree", "prune")
    return merge_base, head_sha, list(zip(files, on_base, on_head))


def base_findings(results):
    found = []
    for path, base, head in results:
        if base[0] == 0:
            found.append((path, "passes on base with the test changes applied, so it proves nothing"))
        if head[0] != 0:
            found.append((path, f"fails on head, {describe(head)}"))
    return found


@click.command("fails-on-base")
@click.option("--repo", default=".")
@click.option("--base", required=True)
@click.option("--head", default="HEAD")
@click.option("--test-cmd", default="node --test", help="Run once per changed test file, at {file} or with it appended.")
@click.option("--tests", multiple=True, help="A glob naming test files; repeatable.")
@click.option("--plan")
@click.option("--practice")
@click.option("--setup", multiple=True, help="A step run before the tests on each side; repeatable.")
@click.option("--timeout", type=click.FloatRange(min=0, min_open=True), default=900.0, help="Seconds per command.")
def fails_on_base_command(repo, base, head, test_cmd, tests, plan, practice, setup, timeout):
    """Whether each test file the branch changes fails on its base and passes at its head."""
    selected = test_selector(tests, plan, practice)
    merge_base, head_sha, results = fails_on_base(repo, base, head, test_cmd, setup, selected, timeout)
    for path, on_base, on_head in results:
        click.echo(f"{path}: base {describe(on_base)}; head {describe(on_head)}")
    for path, message in (found := base_findings(results)):
        click.echo(f"{path}: fails-on-base: {message}")
    verdict(f"fails-on-base on {len(results)} test files, {merge_base[:9]} with the head's tests, then {head_sha[:9]}", found)
