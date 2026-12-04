# Entry points as CrewAI lays them out: run_crew|dry_run <target> <slug> <language> "<request>" <task> ...,
# and `developer <area>`, which imports only the named area and never CrewAI (see the README's Runtimes).
import os
import sys
from pathlib import Path

from crewkit import app

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = app.INSTALLER

AREAS = {
    "workspace": "developercrew.tools.workspace",
    "render": "developercrew.render",
    "gates": "developercrew.tools.gates",
    "memory": "developercrew.tools.state",
    "catalog": "developercrew.tools.catalog",
    "second-opinion": "developercrew.tools.second_opinion",
    "usage": "developercrew.tools.usage",
}
COMMANDS = {name: f"{module}:cli" for name, module in AREAS.items()}
# crewkit's own commands, run through its dispatch table with their own argparse: `developer sdlc status`.
DISPATCH = app.CREWKIT


def resolve(args: list[str], dry: bool) -> list[str]:
    """The target argument as /developer takes it: `.` or `-` the current directory, a path, or a GitHub
    repository cloned under the workspace's clone root, each pulled when it has a github.com remote. `{target}`
    becomes the target's record in its workspace, and a folder already inside a workspace passes as it is.
    The working directory and the clone root join DEVELOPER_ROOTS."""
    from developercrew.tools import workspace

    if not args or args[0].startswith("-") and args[0] != "-":
        return args
    word = "" if args[0] in (".", "-") else args[0]
    if word and workspace.inside(word):
        return args
    try:
        found = workspace.resolve([word] if word else [], dry=dry)
    except (workspace.NotATarget, NotADirectoryError) as e:
        raise SystemExit(str(e)) from None
    target = found["target"]
    print(f"target {target['dir']} ({target['kind']}), workspace {found['ws']}, pull: {target['pull']['note']}", file=sys.stderr)
    joined = (os.environ.get("DEVELOPER_ROOTS"), str(found["workdir"]), str(found["clone_root"]))
    os.environ["DEVELOPER_ROOTS"] = os.pathsep.join(p for p in joined if p)
    rest = list(args[1:])
    if len(rest) >= 3:
        rest[2] = f"{rest[2]} (checkout: {target['dir']})"
    return [str(target["record"]), *rest]


def entry(dry: bool) -> None:
    from crewkit.cli import main as kickoff

    from developercrew.crew import TOOLS, config

    args = sys.argv[1:]
    dry = dry or args[:1] == ["--dry-run"]
    args = args[1:] if args[:1] == ["--dry-run"] else args
    kickoff(config(), argv=resolve(args, dry), registry=TOOLS, dry=dry)


def main(argv=None):
    """The developer crew's tools, through crewkit.app: crewkit's installer, `sdlc` and `wake`, then each area."""
    sys.exit(app.main("developer", ROOT, COMMANDS, argv))


def run():
    entry(False)


def dry_run():
    entry(True)


if __name__ == "__main__":
    run()
