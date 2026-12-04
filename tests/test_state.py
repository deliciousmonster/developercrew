# On scratch repositories: the workspace developercrew.tools.workspace makes, and the `developer memory state` SessionStart hook.
import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from click.testing import CliRunner
from crewkit.workspace import init as ws_init

from developercrew.tools import workspace
from developercrew.tools.state import CAP, find_repo, lead_rules, read_stdin, render
from developercrew.tools.workspace import DIR, TEMPLATE, skeleton

DEVELOPER = str(Path(sys.executable).with_name("developer"))


def scratch(name="repo") -> Path:
    return Path(tempfile.mkdtemp(prefix=f"developer-{name}-")).resolve()


def git(d, *args) -> str:
    return subprocess.run(["git", "-C", str(d), *args], capture_output=True, text=True, check=True).stdout.strip()


def repo(d: Path | None = None) -> Path:
    """A repository with one commit on main and a local author."""
    d = d or scratch()
    d.mkdir(parents=True, exist_ok=True)
    git(d, "init", "-q", "-b", "main")
    for k, v in [("user.name", "Test"), ("user.email", "test@example.com"), ("commit.gpgsign", "false")]:
        git(d, "config", k, v)
    (d / "README.md").write_text("# r\n")
    git(d, "add", "README.md")
    git(d, "commit", "-q", "-m", "init")
    return d


def init(d: Path) -> Path:
    ws_init(d, d / DIR, TEMPLATE)
    return d / DIR


class Workspace(unittest.TestCase):
    def test_init_makes_a_plain_folder_in_the_checkout(self):
        d = repo()
        head, ws = git(d, "rev-parse", "HEAD"), init(d)
        self.assertTrue(all((ws / name).exists() for name in skeleton()))
        self.assertEqual(git(d, "rev-parse", "HEAD"), head, "nothing is committed")
        self.assertIn("agents/state/state.md", git(d, "status", "--porcelain", "--untracked-files=all"))
        self.assertIn("kind: git", (ws / "state/workspace.yaml").read_text())

    def test_a_second_init_changes_nothing_and_a_path_below_the_top_is_refused(self):
        d = repo()
        init(d)
        (d / DIR / "state/state.md").write_text("# State\n\nKept.\n")
        self.assertEqual(ws_init(d, d / DIR, TEMPLATE), [])
        self.assertEqual((d / DIR / "state/state.md").read_text(), "# State\n\nKept.\n")
        (d / "docs").mkdir()
        self.assertIn("not the top of its checkout", CliRunner().invoke(workspace.cli, ["init", str(d / "docs")]).output)
        self.assertIn("kind: none", (init(scratch("plain")) / "state/workspace.yaml").read_text())


def hook(*args, stdin=None, cwd=None) -> subprocess.CompletedProcess:
    io_ = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
    return subprocess.run([DEVELOPER, "memory", "state", *args], capture_output=True, text=True, cwd=cwd, timeout=10, **io_)


class State(unittest.TestCase):
    def test_it_finds_the_state_from_anywhere_below_and_prints_the_hook_json(self):
        d = repo()
        (init(d) / "state/state.md").write_text("# State\n\nThe queue is empty.\n")
        (d / "a/b").mkdir(parents=True)
        self.assertEqual((find_repo(d / "a/b"), find_repo(d / DIR / "knowledge"), find_repo(scratch("none"))), (d, d, None))
        out = json.loads(hook("--cwd", str(d / "a")).stdout)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "SessionStart")
        self.assertIn("The queue is empty.", out["additionalContext"])
        self.assertIn("The queue is empty", hook(stdin=json.dumps({"cwd": str(d), "hook_event_name": "SessionStart"})).stdout)
        self.assertEqual(hook("--cwd", str(scratch("none"))).stdout, "", "no repository, no output")
        text = hook("--cwd", str(d), "--text").stdout
        self.assertTrue(text.startswith("## Primary edicts\n") and "\n## Standing rules" in text
                        and "\n# Developer crew workspace for" in text)
        self.assertIn("1. Never add Claude attribution of any kind (Co-Authored-By,", text)
        self.assertLess(text.index("## Primary edicts"), text.index("## Standing rules"))

    def test_it_prints_the_state_of_a_record_in_either_layout(self):
        """Until every checkout has moved, a record at agents/developer/ prints as one at agents/state/ does; where a
        folder holds both, the current layout's."""
        for state in ("agents/state/state.md", "agents/developer/state.md"):
            with self.subTest(state=state):
                d = scratch()
                (d / state).parent.mkdir(parents=True)
                (d / state).write_text("# State\n\nThe queue is empty.\n")
                (d / state).with_name("workspace.yaml").write_text("vcs: {kind: none}\n")
                for cwd in (d, d / Path(state).parent, d / "agents"):
                    self.assertEqual(find_repo(cwd), d)
                    text = hook("--cwd", str(cwd), "--text").stdout
                    self.assertIn("The queue is empty.", text)
                    self.assertIn(f"from `{d / state}`", text)
                    out = json.loads(hook("--cwd", str(cwd)).stdout)["hookSpecificOutput"]["additionalContext"]
                    self.assertIn("The queue is empty.", out)
        d = scratch()
        for state, line in (("agents/developer/state.md", "Old."), ("agents/state/state.md", "New.")):
            (d / state).parent.mkdir(parents=True, exist_ok=True)
            (d / state).write_text(f"# State\n\n{line}\n")
        self.assertIn("New.", render(d))
        self.assertNotIn("Old.", render(d))
        only = scratch()
        (only / "agents/developer").mkdir(parents=True)
        (only / "agents/developer/workspace.yaml").write_text("vcs: {kind: none}\n")
        self.assertEqual((find_repo(only), hook("--cwd", str(only)).stdout), (None, ""), "a record with no state prints nothing")

    def test_it_prints_the_leads_standing_rules_ahead_of_the_state_at_start_and_after_compact(self):
        """The owner's word of 2026-11-18: the Lead delegates and works only in worktrees, told so on every start."""
        d = repo()
        (init(d) / "state/state.md").write_text("# State\n\n" + "a line of state\n" * 2000)
        rules = ("Stay available.", "subagent in the background", "Work only in worktrees.",
                 "never in the main checkout", "fast-forward merges", "reruns run in the lane's worktree")
        for source in ("startup", "compact"):
            run = hook(cwd=d, stdin=json.dumps({"cwd": str(d), "hook_event_name": "SessionStart", "source": source}))
            out = json.loads(run.stdout)["hookSpecificOutput"]["additionalContext"]
            for phrase in rules:
                self.assertIn(phrase, out, source)
            self.assertLess(out.index("Work only in worktrees."), out.index("# Developer crew workspace for"))
            self.assertLessEqual(len(out.encode()), CAP, "rules and state together stay under the cap")
            self.assertIn("[cut at", out)
        self.assertEqual(hook("--cwd", str(scratch("none"))).stdout, "", "no record, no rules")
        lead = (Path(__file__).resolve().parents[1] / "skills/developer/roles/lead.md").read_text()
        self.assertIn(lead_rules(), lead, "lead.md carries the same rules the hook prints")
        from crewkit.agents import LEAD_WAKE
        self.assertIn(LEAD_WAKE, lead_rules(), "crewkit's wake rules follow the Lead's own")
        self.assertIn(LEAD_WAKE, out, "and the hook prints them at start and after /compact")

    def test_it_caps_the_text_at_8_kb_cutting_at_a_line_and_naming_the_file(self):
        d = repo()
        (init(d) / "state/state.md").write_text("# State\n\n" + "a line of state é\n" * 2000)
        text = render(d)
        self.assertLessEqual(len(text.encode()), CAP)
        self.assertRegex(text, r"\[cut at \d+ bytes; Read .*state\.md for the rest\]\n\n## SDLC\n\nsdlc: .*\n$")
        self.assertRegex(text, r"a line of state é\n\n\[cut")

    def test_it_prints_the_sdlc_line_after_the_state_in_the_current_layout_only(self):
        from crewkit.sdlc import scaffold

        d = repo()
        ws = init(d)
        text = render(d)
        self.assertLess(text.index("Nothing recorded yet."), text.index("## SDLC\n\nsdlc: no brief.md"))
        scaffold(ws)
        out = json.loads(hook("--cwd", str(d / "src")).stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertRegex(out, r"## SDLC\n\nsdlc project: brief; next: .+\n$")
        old = repo()
        (old / "agents/developer").mkdir(parents=True)
        (old / "agents/developer/state.md").write_text("# Old state\n")
        self.assertNotIn("## SDLC", render(old))

    def test_no_stdin_is_read_with_cwd_an_unreadable_one_counts_as_empty_and_it_starts_fast(self):
        class Broken(io.StringIO):
            def read(self, *_):
                raise OSError(35, "Resource temporarily unavailable")

        self.assertEqual((read_stdin("/x", io.StringIO("{}")), read_stdin(None, Broken())), ("", ""))
        d = repo()
        init(d)
        for run in [hook("--cwd", str(d)), hook(cwd=d, stdin=""), hook(cwd=d)]:
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("# State", json.loads(run.stdout)["hookSpecificOutput"]["additionalContext"])
        started = time.monotonic()
        hook("--cwd", str(d))
        self.assertLess(time.monotonic() - started, 2, "the hook imports nothing heavy")
