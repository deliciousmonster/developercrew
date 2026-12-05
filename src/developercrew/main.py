# Generated from crew.spec.yaml by `crewkit spec generate`; edit the spec, then generate.
# `developer <command>`: crewkit's installer, `sdlc`, `wake` and `console`, then this crew's commands
# (crewkit.app).
import sys
from pathlib import Path

from crewkit import app

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = app.INSTALLER
COMMANDS = {
    "workspace": "developercrew.tools.workspace:cli",
    "render": "developercrew.render:cli",
    "gates": "developercrew.tools.gates:cli",
    "memory": "developercrew.tools.state:cli",
    "catalog": "developercrew.tools.catalog:cli",
    "second-opinion": "developercrew.tools.second_opinion:cli",
    "usage": "developercrew.tools.usage:cli",
    "path": "developercrew.main:path",
}


def path(argv=None) -> int:
    """This crew's clone, for a skill to read its flows from."""
    print(ROOT)
    return 0


def headless(args: list, dry: bool = False):
    """The headless run: developercrew.run:entry."""
    from developercrew.run import entry

    return entry(list(args), dry=dry)


def run() -> None:
    headless(sys.argv[1:])


def dry_run() -> None:
    headless(sys.argv[1:], dry=True)


def main(argv=None):
    sys.exit(app.main("developer", ROOT, COMMANDS, argv))


if __name__ == "__main__":
    main()
