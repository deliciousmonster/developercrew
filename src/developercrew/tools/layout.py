# The record's layout, read from config/layout.yaml: where it sits in a working folder, the paths code
# names, the map rendered into its AGENTS.md, and the older layout. Read by crewkit.layout.
from pathlib import Path

from crewkit.layout import WorkspaceLayout

LAYOUT_FILE = WorkspaceLayout.load(Path(__file__).resolve().parents[1] / "config" / "layout.yaml",
                                   by="developer workspace init")
LAYOUT = LAYOUT_FILE.data
ROOT = LAYOUT_FILE.root
PATHS = LAYOUT_FILE.paths
SDLC = LAYOUT["sdlc"]  # load_when for crewkit's deliverables, and the legacy files that are their draft sources
MAP = LAYOUT_FILE.map  # path -> {holds, load_when}: the layout's map, then crewkit.sdlc.SDLC_MAP's deliverables
LEGACY = LAYOUT_FILE.legacy  # root, moves and history of the agents/developer/ layout
# Each layout's record, state file and settings, relative to the working folder, the current one first. Until every
# checkout has moved, the guard (from roles.json) and `developer memory state` find a record in either.
LAYOUTS = LAYOUT_FILE.layouts()
MAP_OPEN, MAP_CLOSE = LAYOUT_FILE.map_open, "<!-- /map -->"
record, render_map, write_map = LAYOUT_FILE.record, LAYOUT_FILE.render_map, LAYOUT_FILE.write_map
