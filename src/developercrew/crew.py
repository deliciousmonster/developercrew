# The crew, as CrewAI's scaffold names it: DeveloperCrew().crew(tasks, inputs), built by crewkit from
# config/ and the repository's knowledge/, with the tools custom_tool.py registers.
from pathlib import Path

from crewkit.inference.builder import build_crew
from crewkit.crew.config import CrewConfig

from developercrew.tools.custom_tool import TOOLS

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = Path(__file__).resolve().parent
KEY_FILE = Path.home() / ".config/developercrew/ANTHROPIC_API_KEY"


def config() -> CrewConfig:
    return CrewConfig(PACKAGE / "config", ROOT / "knowledge", key_file=KEY_FILE)


class DeveloperCrew:
    def __init__(self):
        self.config = config()

    def crew(self, tasks: list, inputs: dict):
        return build_crew(self.config, tasks, inputs, TOOLS, {})
