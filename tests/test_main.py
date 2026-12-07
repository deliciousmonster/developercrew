# run_crew's target argument resolves as /developer's does; dry runs clone and pull nothing.
import contextlib
import io
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from crewkit import app

from developercrew.main import COMMANDS, INSTALLER, ROOT, main
from developercrew.run import resolve

AREAS, DISPATCH = COMMANDS, app.CREWKIT


class Target(unittest.TestCase):
    def setUp(self):
        self.dir = Path(os.path.realpath(tempfile.mkdtemp()))
        self.cwd = os.getcwd()
        os.chdir(self.dir)
        self.env = mock.patch.dict(os.environ, {"DEVELOPER_ROOTS": "", "DEVELOPERCREW_CLONE_ROOT": str(self.dir / "clones")})
        self.env.start()

    def tearDown(self):
        os.chdir(self.cwd)
        self.env.stop()

    def test_dot_is_the_current_directory_and_its_record_is_its_workspace(self):
        args = resolve([".", "s", "go", "find leaks", "baseline"], dry=True)
        self.assertEqual(args[0], str(self.dir / "agents"))
        self.assertEqual(args[3], f"find leaks (checkout: {self.dir})")
        self.assertEqual(args[1:3] + args[4:], ["s", "go", "baseline"])
        self.assertIn(str(self.dir), os.environ["DEVELOPER_ROOTS"].split(os.pathsep))

    def test_a_repository_maps_to_its_checkout_and_a_record_under_targets(self):
        args = resolve(["https://github.com/Some/Thing", "s", "go", "r", "baseline"], dry=True)
        self.assertEqual(args[0], str(self.dir / "agents/targets/thing"))
        self.assertIn(f"(checkout: {self.dir / 'clones/Some/Thing'})", args[3])
        self.assertIn(str(self.dir / "clones"), os.environ["DEVELOPER_ROOTS"].split(os.pathsep), "the file tools may read the clone")

    def test_a_folder_inside_a_workspace_passes_as_it_is(self):
        (self.dir / "agents/state").mkdir(parents=True)
        (self.dir / "agents/state/workspace.yaml").write_text("vcs: {kind: none}\n")
        args = [str(self.dir / "agents/targets/repo"), "s", "go", "r", "baseline"]
        self.assertEqual(resolve(args, dry=True), args)
        (self.dir / "src/agents").mkdir(parents=True)
        self.assertEqual(resolve([str(self.dir / "src/agents"), "s"], dry=True)[0], str(self.dir / "src/agents/agents"),
                         "a project's own agents/ code is a working directory, not a record")

    def test_a_word_that_is_no_target_stops_the_run(self):
        with self.assertRaises(SystemExit):
            resolve(["not a target", "s", "go", "r", "baseline"], dry=True)


class Agents(unittest.TestCase):
    def test_roles_that_build_have_room_past_crewais_25_turns(self):
        from crewkit.builder import build_agent

        from developercrew.crew import config

        with mock.patch.dict(os.environ, {"CREW_LLM_BACKEND": "plan"}):
            for role in ("scout", "engineer", "reviewer"):
                inputs = {"target": "t", "slug": "s", "language": "go", "request": "r"}
                self.assertGreaterEqual(build_agent(config(), role, inputs).max_iter, 60, role)


class Update(unittest.TestCase):
    """/developer checks for updates first, through crewkit's `update`, which reports and changes nothing."""

    def test_update_is_an_installer_command_and_reaches_crewkits_check(self):
        self.assertIn("update", INSTALLER)
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"HOME": home}), \
                mock.patch("crewkit.update.check", return_value=["update: something is behind", "pull"]) as check:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as e:
                main(["update", "--force"])
        self.assertEqual(e.exception.code, 0, out.getvalue())
        self.assertEqual(out.getvalue(), "update: something is behind\npull\n")
        (root, name, kept, force), _ = check.call_args
        self.assertEqual((root, name, force), (ROOT, "developercrew", True))
        self.assertEqual(kept, Path(home) / ".config/developercrew/update-check.json")

    def test_the_skill_runs_it_before_the_workspace_and_every_command_it_names_exists(self):
        skill = (ROOT / "skills/developer/SKILL.md").read_text()
        before = skill[skill.index("## Before any work"):]
        self.assertLess(before.index("`uv run --project <crew> developer update`"), before.index("1. The workspace."))
        self.assertIn("update: something is behind", before)
        text = "\n".join(p.read_text() for p in (ROOT / "skills").rglob("*.md"))
        named = set(re.findall(r"`(?:uv run (?:--project <crew> )?)?developer ([a-z][\w-]*)", text))
        self.assertLessEqual(named, set(AREAS) | set(INSTALLER) | set(DISPATCH))
        self.assertIn("update", named)


class Sdlc(unittest.TestCase):
    """`developer sdlc` is crewkit's own command, reached through crewkit's dispatch table."""

    def test_developer_sdlc_runs_crewkits_command_with_its_exit_codes(self):
        import subprocess
        import sys

        self.assertEqual(DISPATCH, {"sdlc": "crewkit.sdlc", "wake": "crewkit.wake", "console": "crewkit.console",
                                    "workspace": "crewkit.rebuild", "flow": "crewkit.flow", "upload": "crewkit.upload",
                                    "usage": "crewkit.usage", "questions": "crewkit.questions", "mail": "crewkit.mail"})
        self.assertEqual((app.table(COMMANDS)["usage"], app.table(COMMANDS)["workspace"]), ("crewkit.usage", "crewkit.rebuild"))
        self.assertIn("sdlc", app.table(COMMANDS))
        developer = str(Path(sys.executable).with_name("developer"))
        with tempfile.TemporaryDirectory() as tmp:
            run = lambda *a: subprocess.run([developer, "sdlc", "--ws", tmp, *a], capture_output=True, text=True)  # noqa: E731
            self.assertEqual((run("status").returncode, run("status").stdout), (0, "sdlc: no sdlc/brief.md in this workspace; `sdlc init` starts one.\n"))
            self.assertEqual(run("init").returncode, 0)
            self.assertTrue((Path(tmp) / "agents/sdlc/requirements.md").is_file(), "a folder names its agents/")
            self.assertIn("stage brief", run("status").stdout)
            self.assertEqual(run("approve", "requirements", "--words", "yes").returncode, 1, "refused: nothing to approve yet")
            self.assertEqual(run("nonsense").returncode, 2)
            self.assertIn("The agent SDLC", run("guide").stdout)


class Wake(unittest.TestCase):
    """`developer wake check --session <id>` is crewkit.wake's own check, reached through DISPATCH, on the
    transcript under ~/.claude/projects that the id names. Fixtures are cut from crewkit's, outputs redacted."""

    SID = "0b7e6c1e-5f43-4d0a-9c1e-2d4b8a6f0e11"

    def check(self, fixture):
        import subprocess
        import sys

        home = Path(tempfile.mkdtemp(prefix="developer-wake-"))
        sid = self.SID
        (home / ".claude/projects/p").mkdir(parents=True)
        (home / f".claude/projects/p/{sid}.jsonl").write_bytes((Path(__file__).parent / "fixtures/wake" / fixture).read_bytes())
        developer = str(Path(sys.executable).with_name("developer"))
        return subprocess.run([developer, "wake", "check", "--session", sid], capture_output=True, text=True, check=False,
                              env={**os.environ, "HOME": str(home)})

    def test_developer_wake_check_exits_0_with_nothing_in_flight_and_1_on_a_silent_agent(self):
        self.assertIn("wake", app.table(COMMANDS))
        done = self.check("shell-done.jsonl")
        self.assertEqual((done.returncode, done.stdout), (0, "nothing in flight\n"), done.stderr)
        silent = self.check("agent-open.jsonl")
        self.assertEqual(silent.returncode, 1, silent.stdout + silent.stderr)
        self.assertRegex(silent.stdout, r"a22df4e756b1d0b60 .*\(agent\).* silent\n")

    def test_the_fixtures_carry_no_session_id_but_the_neutral_one(self):
        import re
        for f in (Path(__file__).parent / "fixtures/wake").glob("*.jsonl"):
            ids = set(re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", f.read_text()))
            self.assertLessEqual(ids, {self.SID}, f.name)


if __name__ == "__main__":
    unittest.main()
