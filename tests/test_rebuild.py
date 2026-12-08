"""The record's rebuild: a fresh record and a lived-in one both rebuild to a fixed point, a file no rule names stops a
rebuild, and the onboarding answers a record holds start a fresh one with the same settings."""
import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml
from crewkit.interview import onboard
from crewkit.workspace import rebuild

from developercrew.tools import workspace


def _record(tmp: Path) -> Path:
    subprocess.run(["git", "init", "-q", str(tmp)], check=True)
    with contextlib.redirect_stdout(io.StringIO()):
        assert rebuild.main(["init", str(tmp)], workspace.spec()) == 0
    return tmp / workspace.DIR


class Rebuild(unittest.TestCase):
    def setUp(self):
        self.spec = workspace.spec()

    def test_a_fresh_record_has_nothing_to_rebuild(self):
        with tempfile.TemporaryDirectory() as t:
            ws = _record(Path(t))
            first, second = rebuild.verify(ws, self.spec)
            self.assertEqual({p: s for p, (s, _) in first.items() if s not in rebuild.KEEP}, {})
            self.assertEqual(first["AGENTS.md"][1].kind, "derived")

    def test_a_lived_in_record_rebuilds_to_a_fixed_point(self):
        with tempfile.TemporaryDirectory() as t:
            ws = _record(Path(t))
            (ws / "journal/2026-11-01.md").write_text("# 2026-11-01\n\n- did a thing\n")
            (ws / "evidence/2026-11-01").mkdir(parents=True)
            (ws / "evidence/2026-11-01/run.log").write_text("ok\n")
            (ws / "evidence/2026-11-01/__pycache__").mkdir()
            (ws / "evidence/2026-11-01/__pycache__/m.pyc").write_bytes(b"\0")
            (ws / "targets/acme/AGENTS.md").parent.mkdir(parents=True)
            (ws / "targets/acme/AGENTS.md").write_text("# acme\n")
            (ws / "AGENTS.md").write_text((ws / "AGENTS.md").read_text().replace("SessionStart", "Session start"))
            first, second = rebuild.verify(ws, self.spec)
            self.assertEqual(first["AGENTS.md"][0], "refreshed")
            self.assertEqual(first["evidence/2026-11-01/__pycache__/m.pyc"][0], "dropped")
            self.assertEqual(first["targets/acme/AGENTS.md"][0], "kept")
            self.assertEqual({p: s for p, (s, _) in second.items() if s not in rebuild.KEEP}, {})
            with tempfile.TemporaryDirectory() as o:
                a, b = Path(o, "a"), Path(o, "b")
                rebuild.build(ws, a, self.spec)
                rebuild.build(a, b, self.spec)
                self.assertEqual(rebuild.digest(a), rebuild.digest(b))

    def test_a_file_no_rule_names_stops_a_rebuild(self):
        with tempfile.TemporaryDirectory() as t:
            ws = _record(Path(t))
            (ws / "loose").mkdir()
            (ws / "loose/thing.bin").write_bytes(b"x")
            self.assertIsNone(self.spec.classify("loose/thing.bin"))
            with self.assertRaisesRegex(ValueError, "loose/thing.bin"):
                rebuild.build(ws, Path(t, "out"), self.spec)

    def test_onboarding_answers_round_trip(self):
        layout = self.spec.layout.data
        answers = {"account": {"github": "pat", "git_author": "Pat Doe <pat@example.com>"},
                   "vcs": {"commit": "yes", "push": "ask", "base": "origin/dev"}, "clone_root": "~/src"}
        with tempfile.TemporaryDirectory() as t:
            ws = _record(Path(t))
            onboard.apply(ws, layout, answers)
            self.assertEqual(onboard.extract(ws, layout), answers)
            text = (ws / "state/workspace.yaml").read_text()
            self.assertIn("# The account the crew acts as here", text)
            self.assertEqual(yaml.safe_load(text)["vcs"]["base"], "origin/dev")
            self.assertEqual(rebuild.restart(ws, self.spec), [])

    def test_the_workspace_commands_reach_crewkit(self):
        with tempfile.TemporaryDirectory() as t:
            _record(Path(t))
            import contextlib
            import io

            from crewkit import app
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = app.run("developer", "workspace", "crewkit.workspace.rebuild", ["verify", t], root=Path(__file__).resolve().parents[1])
            self.assertEqual(code, 0, out.getvalue())
            self.assertIn("fixed point", out.getvalue())
            self.assertEqual(workspace.spec().root_of(t), Path(t).resolve() / workspace.DIR)


if __name__ == "__main__":
    unittest.main()
