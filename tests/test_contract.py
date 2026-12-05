# Generated from crew.spec.yaml by `crewkit spec generate`; edit the spec, then generate.
# The crew holds crewkit's contract: its spec generates its files, its config holds crewkit's schema, and its
# rendered files are current.
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from crewkit import app, generate, schema

from developercrew.main import COMMANDS

ROOT = Path(__file__).resolve().parents[1]


class Contract(unittest.TestCase):
    def test_the_spec_generates_the_crew(self):
        code, lines = generate.generate(ROOT, check=True)
        self.assertEqual(code, 0, "\n".join(lines))

    def test_the_config_holds_crewkits_schema(self):
        self.assertEqual(schema.check(schema.load(ROOT / "src" / "developercrew" / "config")), [])

    def test_the_rendered_files_are_current(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = app.run("developer", "render", COMMANDS["render"], ['run', '--check'])
        self.assertEqual(code, 0, out.getvalue())


if __name__ == "__main__":
    unittest.main()
