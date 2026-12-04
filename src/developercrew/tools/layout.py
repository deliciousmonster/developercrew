# The record's layout, read from config/layout.yaml: where it sits in a working folder, the paths code
# names, the map rendered into its AGENTS.md, and the older layout. Imports only yaml and crewkit.sdlc's map.
import os
import re
from pathlib import Path

import yaml
from crewkit.sdlc import SDLC_MAP

LAYOUT = yaml.safe_load((Path(__file__).resolve().parents[1] / "config" / "layout.yaml").read_text())
ROOT = LAYOUT["root"]
PATHS = {k: Path(v) for k, v in LAYOUT["paths"].items()}
SDLC = LAYOUT["sdlc"]  # load_when for crewkit's deliverables, and the legacy files that are their draft sources
MAP = LAYOUT["map"] | {p: {"holds": h, "load_when": SDLC["load_when"]} for p, h in SDLC_MAP.items()}  # path -> {holds, load_when}
LEGACY = LAYOUT["legacy"]  # root, moves and history of the agents/developer/ layout
_OLD = {to: name for name, to in LEGACY["moves"].items()}
# Each layout's record, state file and settings, relative to the working folder, the current one first. Until every
# checkout has moved, the guard (from roles.json) and `developer memory state` find a record in either.
LAYOUTS = [{"workspace": ROOT, "state": f"{ROOT}/{PATHS['state']}", "settings": f"{ROOT}/{PATHS['settings']}"},
           {"workspace": LEGACY["root"], "state": f"{LEGACY['root']}/{_OLD[str(PATHS['state'])]}",
            "settings": f"{LEGACY['root']}/{_OLD[str(PATHS['settings'])]}"}]
MAP_OPEN, MAP_CLOSE = "<!-- map: the crew's config/layout.yaml; rewritten by developer workspace init -->", "<!-- /map -->"


def record(cwd) -> tuple[Path, dict] | None:
    """(folder, layout) for the nearest folder at or above cwd that holds a record: agents/state/workspace.yaml or
    state.md, else agents/developer/workspace.yaml or state.md, the layout before 2026-10-28."""
    d = Path(os.path.abspath(cwd))
    return next(((p, lay) for p in (d, *d.parents) for lay in LAYOUTS
                 if (p / lay["settings"]).is_file() or (p / lay["state"]).is_file()), None)


def render_map() -> str:
    return "\n".join([MAP_OPEN, *(f"- `{p}`: {e['holds']}" for p, e in MAP.items()), MAP_CLOSE])


def write_map(ws: Path) -> bool:
    """Rewrite the map between the markers in ws/AGENTS.md; True when it changed."""
    f = Path(ws) / PATHS["map"]
    if not f.exists():
        return False
    text = f.read_text()
    m = re.search(re.escape(MAP_OPEN.split(":")[0]) + r".*?" + re.escape(MAP_CLOSE), text, re.S)
    if not m:
        return False
    new = text[:m.start()] + render_map() + text[m.end():]
    if new != text:
        f.write_text(new)
    return new != text
