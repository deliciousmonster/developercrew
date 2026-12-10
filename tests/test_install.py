# `developer install` and `uninstall` against a temp HOME: the skill link, the SessionStart hook, and
# a settings.json the owner already had, left as it was.
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEVELOPER = str(Path(sys.executable).with_name("developer"))
HOOK = f"uv run --no-sync --project {ROOT} developer memory state"
MARKER = "agents/state/workspace.yaml"  # the settings file that scopes the wake hook to the crew's sessions


class Install(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="developer-home-")).resolve()
        self.env = {**os.environ, "HOME": str(self.home)}
        self.env.pop("DEVELOPERCREW_HOME", None)

    def developer(self, *args):
        r = subprocess.run([DEVELOPER, *args], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_install_links_the_skill_adds_the_hook_and_uninstall_leaves_the_rest(self):
        settings = self.home / ".claude/settings.json"
        settings.parent.mkdir(parents=True)
        mine = {"model": "x", "permissions": {"allow": ["Read"]}}
        settings.write_text(json.dumps(mine))
        self.assertIn("restart Claude Code", self.developer("install"))
        link = self.home / ".claude/skills/developer"
        self.assertEqual(link.resolve(), (ROOT / "skills/developer").resolve())
        self.assertEqual((self.home / ".config/developercrew/crew-path").read_text().strip(), str(ROOT))
        hooks = json.loads(settings.read_text())["hooks"]["SessionStart"]
        self.assertEqual(hooks, [{"hooks": [{"type": "command", "command": HOOK}]}])
        stops = [h["command"] for g in json.loads(settings.read_text())["hooks"]["Stop"] for h in g["hooks"]]
        [wake] = [c for c in stops if "crewkit.hooks.wake" in c]
        self.assertIn(f" --workspace {MARKER} ", wake)
        self.assertIn("already linked", self.developer("install"))
        self.assertEqual(len(json.loads(settings.read_text())["hooks"]["SessionStart"]), 1)
        self.developer("uninstall")
        self.assertFalse(link.is_symlink())
        self.assertEqual(json.loads(settings.read_text()), mine)



class StopHook(unittest.TestCase):
    """C1: the crew declares crewkit's stop line and wake hook once each, in crewkit's form, only in pyproject.toml.
    The wake's crew argument is the console command, `developer`, which `developer wake check` answers to, and
    `--workspace` scopes it to sessions in a folder holding the workspace's state file (crewkit 0.20.2)."""

    def test_c1_the_stopline_and_wake_stop_hooks_in_crewkits_form_and_none_in_the_skill(self):
        import tomllib
        from crewkit.hooks import stopline
        hooks = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["crewkit"]["hooks"]
        stops = [h for h in hooks if h["event"] == "Stop"]
        from crewkit.hooks import survey, wake
        self.assertEqual(stops, [{"event": "Stop", "command": stopline.COMMAND.replace("{skill}", "developer")},
                                 {"event": "Stop", "command": wake.COMMAND.replace("{crew}", f"developer --workspace {MARKER}")},
                                 {"event": "Stop", "command": survey.COMMAND.replace("stop", f"stop --workspace {MARKER}")}])
        front = (ROOT / "skills/developer/SKILL.md").read_text().split("---")[1]
        self.assertNotIn("hooks", front)

    def test_the_declared_wake_hook_blocks_a_stop_with_an_agent_in_flight_and_no_cron(self):
        import tomllib
        hooks = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["crewkit"]["hooks"]
        [cmd] = [h["command"] for h in hooks if "crewkit.hooks.wake" in h["command"]]
        sid = "0b7e6c1e-5f43-4d0a-9c1e-2d4b8a6f0e11"
        ours = Path(tempfile.mkdtemp(prefix="developer-ws-")).resolve()
        (ours / MARKER).parent.mkdir(parents=True)
        (ours / MARKER).write_text("")
        (ours / "src").mkdir()
        other = Path(tempfile.mkdtemp(prefix="developer-other-")).resolve()
        ev = {"hook_event_name": "Stop", "session_id": sid, "cwd": str(ours / "src"),
              "transcript_path": str(ROOT / "tests/fixtures/wake/agent-open.jsonl")}

        def run(**extra):
            return subprocess.run(cmd.replace("{crew_path}", str(ROOT)), shell=True, capture_output=True, text=True,
                                  input=json.dumps({**ev, **extra}), timeout=30)
        out = run()
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["decision"], "block", out.stdout + out.stderr)
        self.assertIn(f"prompt 'developer wake check --session {sid}'", out.stdout)
        self.assertEqual(run(stop_hook_active=True).stdout, "")
        self.assertEqual(run(cwd=str(other)).stdout, "", "silent in another crew's folder")


if __name__ == "__main__":
    unittest.main()
