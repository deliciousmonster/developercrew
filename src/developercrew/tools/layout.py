# The record's layout, read from config/layout.yaml: where it sits in a working folder, the paths code
# names and the map rendered into its AGENTS.md. Read by crewkit.crew.layout.
from pathlib import Path

from crewkit.crew.layout import WorkspaceLayout

LAYOUT_FILE = WorkspaceLayout.load(Path(__file__).resolve().parents[1] / "config" / "layout.yaml",
                                   by="developer workspace init")
LAYOUT = LAYOUT_FILE.data
ROOT = LAYOUT_FILE.root
PATHS = LAYOUT_FILE.paths
SDLC = LAYOUT["sdlc"]  # load_when for crewkit's deliverables, and the files that are their draft sources
MAP = LAYOUT_FILE.map  # path -> {holds, load_when}: the layout's map, then crewkit.sdlc.SDLC_MAP's deliverables
# The record's folder, state file and settings, relative to the working folder: where the guard (from roles.json)
# and `developer memory state` find it.
PLACE = LAYOUT_FILE.place
MAP_OPEN, MAP_CLOSE = LAYOUT_FILE.map_open, "<!-- /map -->"
record, render_map, write_map = LAYOUT_FILE.record, LAYOUT_FILE.render_map, LAYOUT_FILE.write_map
