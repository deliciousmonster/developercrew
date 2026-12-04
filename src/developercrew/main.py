# Entry points as CrewAI lays them out: run_crew|dry_run <target> <slug> <language> "<request>" <task> ...,
# and `developer <area>`, which imports only the named area and never CrewAI (see the README's Runtimes).
import importlib
import os
import sys
from pathlib import Path

import click

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = {"install": "Link the skill and add the SessionStart hook (crewkit).",
             "uninstall": "Remove what install added.", "doctor": "Check the prerequisites.",
             "update": "Report a clone or crewkit pin that is behind, once a day, and change nothing."}

AREAS = {
    "workspace": "developercrew.tools.workspace",
    "render": "developercrew.render",
    "gates": "developercrew.tools.gates",
    "memory": "developercrew.tools.state",
    "catalog": "developercrew.tools.catalog",
    "second-opinion": "developercrew.tools.second_opinion",
    "usage": "developercrew.tools.usage",
}
# crewkit's own commands, run through its dispatch table with their own argparse: `developer sdlc status`.
DISPATCH = {"sdlc": "crewkit.sdlc", "wake": "crewkit.wake"}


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


class Areas(click.Group):
    def list_commands(self, ctx):
        return sorted([*AREAS, *INSTALLER, *DISPATCH])

    def get_command(self, ctx, name):
        if name in INSTALLER:
            return installer(name)
        if name in DISPATCH:
            return dispatched(name)
        return importlib.import_module(AREAS[name]).cli if name in AREAS else None


def installer(name: str) -> click.Command:
    """crewkit's installer for this clone; its own argparse reads the arguments."""
    def run(args):
        from crewkit import install

        sys.exit(install.main([name, *args], root=ROOT))

    return click.Command(name, callback=run, help=INSTALLER[name], add_help_option=False,
                         context_settings={"ignore_unknown_options": True},
                         params=[click.Argument(["args"], nargs=-1, type=click.UNPROCESSED)])


def dispatched(name: str) -> click.Command:
    """A crewkit command from DISPATCH, by crewkit.commands.dispatch."""
    def run(args):
        from crewkit.commands import dispatch

        sys.exit(dispatch(DISPATCH, [name, *args], prog="developer"))

    return click.Command(name, callback=run, help=f"crewkit's `{name}`; `developer {name} --help` lists its commands.",
                         add_help_option=False, context_settings={"ignore_unknown_options": True},
                         params=[click.Argument(["args"], nargs=-1, type=click.UNPROCESSED)])


@click.group(cls=Areas)
def main():
    """The developer crew's tools."""


def run():
    entry(False)


def dry_run():
    entry(True)


if __name__ == "__main__":
    run()
