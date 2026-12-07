# The target argument and the workspace, with github.com rewritten to a local bare repository so clone and
# pull run for real, offline.
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from developercrew.tools import workspace
from developercrew.tools.workspace import TEMPLATE, NotATarget, parse


class Ran:
    """What one `developer workspace` command did: its exit code and everything it printed."""
    def __init__(self, *args):
        import contextlib
        import io

        from crewkit import rebuild

        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                self.exit_code = rebuild.main([str(a) for a in args], workspace.spec()) or 0
            except SystemExit as e:
                self.exit_code = e.code
        self.output = out.getvalue()


def git(d, *args):
    return subprocess.run(["git", "-C", str(d), *args], capture_output=True, text=True, check=True).stdout.strip()


class Target(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp()).resolve()
        cls.home, cls.bare, cls.seed = cls.tmp / "home", cls.tmp / "bare.git", cls.tmp / "seed"
        cls.home.mkdir()
        cls.env = mock.patch.dict(os.environ, {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
                                               "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.file://{cls.bare}.insteadOf",
                                               "GIT_CONFIG_VALUE_0": "https://github.com/Org/Repo.git",
                                               "GH_CONFIG_DIR": str(cls.tmp / "gh"), "GH_TOKEN": "", "GITHUB_TOKEN": "",
                                               "DEVELOPERCREW_CLONE_ROOT": ""})
        cls.env.start()
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(cls.bare)], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", str(cls.seed)], check=True)
        cls.commit("one")
        git(cls.seed, "remote", "add", "origin", str(cls.bare))
        git(cls.seed, "push", "-q", "origin", "main")

    @classmethod
    def tearDownClass(cls):
        cls.env.stop()

    @classmethod
    def commit(cls, text):
        (cls.seed / "a.txt").write_text(text)
        git(cls.seed, "add", "a.txt")
        git(cls.seed, "commit", "-q", "-m", text)
        git(cls.seed, "push", "-q", "origin", "main") if text != "one" else None

    def resolve(self, *words, **kw):
        return workspace.resolve(list(words), cwd=kw.pop("cwd", self.tmp), home=self.home, **kw)

    def test_1_a_word_is_a_path_or_a_github_repository(self):
        self.assertEqual(parse("./home", self.tmp), ("path", self.home))
        for word in ["@a/b", "a/b", "https://github.com/a/b", "https://github.com/a/b.git", "git@github.com:a/b.git", "https://github.com/a/b/"]:
            self.assertEqual(parse(word, self.tmp), ("github", ("a", "b")), word)
        for word in ["./missing", "https://gitlab.com/a/b", "https://github.com/a/b/issues/3", "words"]:
            self.assertRaises(NotATarget, parse, word, self.tmp)

    def test_2_a_dry_run_clones_nothing(self):
        got = self.resolve("Org/Repo", dry=True)["target"]
        self.assertEqual((got["dir"], got["pull"]["note"]), (self.home / "src/Org/Repo", "dry run"))
        self.assertFalse(got["dir"].exists())

    def test_3_a_repository_is_cloned_with_a_push_url_that_cannot_resolve(self):
        found = self.resolve("https://github.com/Org/Repo")
        d = found["target"]["dir"]
        self.assertEqual(found["target"]["record"], self.tmp / "agents/targets/repo")
        self.assertEqual(git(d, "remote", "get-url", "--push", "upstream"), "DO-NOT-PUSH-upstream-is-read-only")

    def test_4_an_existing_checkout_is_reused_whatever_the_case_and_pulled(self):
        self.commit("two")
        got = self.resolve("@org/repo")["target"]
        self.assertEqual(got["dir"], self.home / "src/Org/Repo")
        self.assertTrue(got["pull"]["ok"])
        self.assertEqual((got["dir"] / "a.txt").read_text(), "two")

    def test_5_a_pull_that_cannot_fast_forward_leaves_the_tree(self):
        d = self.home / "src/Org/Repo"
        (d / "a.txt").write_text("local edit")
        self.commit("three")
        found = self.resolve(str(d))
        self.assertEqual((found["workdir"], found["target"]["record"]), (d, d / "agents"))
        self.assertTrue(found["target"]["pull"]["note"].startswith("not pulled, tree left as it was"))
        self.assertEqual((d / "a.txt").read_text(), "local edit")

    def test_6_a_folder_that_is_no_github_checkout_takes_no_pull(self):
        self.assertEqual(self.resolve(cwd=self.home)["target"]["pull"], {"ran": False, "note": "not a git repository"})
        self.assertEqual(self.resolve(str(self.seed))["target"]["pull"], {"ran": False, "note": "no github.com remote"})

    def test_7_a_missing_workspace_lists_older_records_and_init_makes_it(self):
        (self.seed / "agents/older").mkdir(parents=True)
        (self.seed / "agents/older/state.md").write_text("s")
        found = self.resolve(str(self.seed), init=False, dry=True)
        self.assertEqual((found["exists"], found["found"]), (False, ["agents/older"]))
        found = self.resolve(str(self.seed), init=True, dry=True)
        self.assertTrue(found["exists"])
        self.assertIn("state/workspace.yaml", found["created"])
        self.assertEqual(found["vcs"]["kind"], "git")

    def test_9_the_clone_root_is_the_workspace_setting_then_the_environment_then_src(self):
        ws = self.tmp / "rooted/agents"
        (ws / "state").mkdir(parents=True)
        self.assertEqual(workspace.clone_root(ws, self.home), self.home / "src")
        with mock.patch.dict(os.environ, {"DEVELOPERCREW_CLONE_ROOT": str(self.tmp / "from-env")}):
            self.assertEqual(workspace.clone_root(ws, self.home), self.tmp / "from-env")
            (ws / "state/workspace.yaml").write_text("clone_root: ~/code\n")
            self.assertEqual(workspace.clone_root(ws, self.home), self.home / "code")
        got = self.resolve("Org/Repo", cwd=ws.parent, dry=True)
        self.assertEqual((got["clone_root"], got["target"]["dir"]), (self.home / "code", self.home / "code/Org/Repo"))
        self.assertNotIn("Developer", str(workspace.clone_root(None, self.home)), "no owner layout as the default")

    def test_8_the_account_is_the_gh_login_or_none_and_the_git_author(self):
        git(self.seed, "config", "user.name", "Some One")
        git(self.seed, "config", "user.email", "one@example.com")
        self.assertEqual(self.resolve(str(self.seed), dry=True)["account"], {"github": None, "git_author": "Some One <one@example.com>"})


class Gather(unittest.TestCase):
    """A record kept elsewhere in the folder, found by resolve and gathered into agents/ by migrate --from."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(__import__("shutil").rmtree, self.d)
        git(self.d, "init", "-q")
        for rel, text in {"notes/state.md": "Where it stands.\n", "notes/journal/2026-10-27.md": "# 2026-10-27\n\nran\n",
                          "notes/knowledge/Gate.md": "Run the gate.\n"}.items():
            (self.d / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.d / rel).write_text(text)

    def test_resolve_names_it_and_migrate_gathers_it_once(self):
        from developercrew.tools import layout
        found = workspace.resolve([], cwd=self.d, home=self.d, dry=True)
        self.assertEqual((found["workdir"], found["exists"]), (self.d, False))
        self.assertIn("notes", found["found"])
        self.assertEqual(Ran("init", self.d).exit_code, 0)
        out = Ran("migrate", self.d, "--from", self.d / "notes", "--apply")
        self.assertEqual(out.exit_code, 0, out.output)
        ws = self.d / "agents"
        self.assertEqual((ws / "state.md").read_text(), "Where it stands.\n")
        self.assertEqual((ws / "journal/2026-10-27.md").read_text(), "# 2026-10-27\n\nran\n")
        self.assertIn(layout.render_map(), (ws / "AGENTS.md").read_text())
        before = {str(p.relative_to(self.d)): p.read_bytes() for p in sorted(self.d.rglob("*")) if p.is_file() and ".git" not in p.parts}
        out = Ran("migrate", self.d, "--apply")
        self.assertIn("already in this layout", out.output)
        self.assertIn("applied 0 steps", out.output)
        after = {str(p.relative_to(self.d)): p.read_bytes() for p in sorted(self.d.rglob("*")) if p.is_file() and ".git" not in p.parts}
        self.assertEqual(after, before, "a rerun changes no byte")


class Sdlc(unittest.TestCase):
    """A new workspace gets crewkit's SDLC deliverables; an existing one, a live record, gets nothing from an update
    until `migrate --sdlc` moves it on purpose."""
    DELIVERABLES = ["sdlc/brief.md", "sdlc/design/feedback.md", "sdlc/design/index.md", "sdlc/development.md",
                    "sdlc/interview.md", "sdlc/requirements.md"]

    def setUp(self):
        self.run = Ran
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(__import__("shutil").rmtree, self.d)
        git(self.d, "init", "-q")

    def files(self):
        return {str(p.relative_to(self.d)): p.read_bytes() for p in sorted(self.d.rglob("*")) if p.is_file() and ".git" not in p.parts}

    def live(self):
        """A workspace as the crew's 0.1.0 left one: state, map, a target and a PLAN.md, no deliverables."""
        for rel, text in {"agents/state/state.md": "# State\n\n## Status\n\n| Item | State | Next |\n",
                          "agents/state/workspace.yaml": "vcs:\n  kind: git\n", "agents/AGENTS.md": "# Ours\n\nno map here\n",
                          "agents/targets/example/PLAN.md": "# Plan\n", "agents/journal/2026-11-01.md": "x\n"}.items():
            (self.d / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.d / rel).write_text(text)
        return self.files()

    def test_init_writes_the_template_and_the_sdlc_deliverables_into_a_new_workspace(self):
        out = self.run("init", self.d)
        self.assertEqual(out.exit_code, 0, out.output)
        ws = self.d / "agents"
        self.assertEqual(sorted(str(p.relative_to(ws)) for p in (ws / "sdlc").rglob("*.md")), self.DELIVERABLES)
        self.assertIn("`sdlc/brief.md`", (ws / "AGENTS.md").read_text())
        self.assertNotIn("| Item | State |", (ws / "state/state.md").read_text(), "task status lives in development.md")
        found = workspace.resolve([], cwd=self.d, home=self.d, dry=True)
        self.assertTrue(found["exists"])

    def test_resolve_init_scaffolds_a_new_workspace_too(self):
        found = workspace.resolve([], cwd=self.d, home=self.d, dry=True, init=True)
        self.assertIn("sdlc/requirements.md", found["created"])
        self.assertIsNone(found["browser"]["agent"])  # never asked: the Lead asks before any flow
        self.assertIn("developer browser --ws <ws> set", found["browser"]["check"])
        from crewkit import browser

        browser.record(self.d / "agents/state/workspace.yaml", "claude-in-chrome")
        again = workspace.resolve([], cwd=self.d, home=self.d, dry=True)
        self.assertIn("tabs_context_mcp", again["browser"]["check"])

    def test_nothing_the_update_runs_writes_into_a_live_workspace(self):
        from developercrew.tools.state import render

        before = self.live()
        found = workspace.resolve([], cwd=self.d / "agents/targets", home=self.d, dry=True, init=True)
        self.assertEqual((found["exists"], found["created"]), (True, None))
        self.assertIn("sdlc: no sdlc/brief.md", render(self.d))
        plan = self.run("migrate", self.d)
        self.assertEqual(plan.exit_code, 0, plan.output)
        self.assertNotIn("scaffold", plan.output)
        self.assertIn("applied 0 steps", self.run("migrate", self.d, "--apply").output)
        self.assertEqual(self.files(), before, "no byte of the live workspace changed")

    def test_init_on_a_live_workspace_overwrites_nothing_and_adds_no_deliverable(self):
        from developercrew.tools import layout

        self.live()
        agents = self.d / "agents/AGENTS.md"
        agents.write_text("# Ours\n\n" + layout.MAP_OPEN + "\n- `old`: stale\n" + layout.MAP_CLOSE + "\n\ntail\n")
        before = self.files()
        out = self.run("init", self.d)
        self.assertEqual(out.exit_code, 0, out.output)
        after = self.files()
        self.assertEqual(agents.read_text(), "# Ours\n\n" + layout.render_map() + "\n\ntail\n")
        self.assertFalse(any((self.d / "agents" / rel).exists() for rel in self.DELIVERABLES), "deliverables: `migrate --sdlc`")
        self.assertEqual({k: v for k, v in after.items() if k in before and k != "agents/AGENTS.md"},
                         {k: v for k, v in before.items() if k != "agents/AGENTS.md"}, "it overwrites nothing")
        again = self.files()
        self.run("init", self.d)
        self.assertEqual(self.files(), again, "a second init changes nothing")

    def test_migrate_sdlc_scaffolds_on_purpose_and_names_a_plan_as_a_draft_source(self):
        before = self.live()
        dry = self.run("migrate", self.d, "--sdlc")
        self.assertEqual(dry.exit_code, 0, dry.output)
        self.assertIn("targets/example/PLAN.md: draft source for sdlc/design/index.md", dry.output)
        self.assertEqual(self.files(), before, "a plan writes nothing")
        out = self.run("migrate", self.d, "--sdlc", "--apply")
        self.assertEqual(out.exit_code, 0, out.output)
        added = sorted(set(self.files()) - set(before))
        self.assertEqual(added, [f"agents/{rel}" for rel in self.DELIVERABLES])
        self.assertEqual({k: v for k, v in self.files().items() if k in before}, before, "it overwrites nothing")

    def test_migrate_sdlc_plans_the_same_from_the_project_or_its_agents_folder(self):
        self.live()
        plans = [self.run("migrate", d, "--sdlc") for d in (self.d, self.d / "agents")]
        for out in plans:
            self.assertEqual(out.exit_code, 0, out.output)
            self.assertNotIn("agents/agents", out.output)
            self.assertIn("targets/example/PLAN.md: draft source for sdlc/design/index.md", out.output)
        self.assertEqual(plans[0].output, plans[1].output)
        applied = self.run("migrate", self.d / "agents", "--sdlc", "--apply")
        self.assertIn("applied 6 steps", applied.output)
        self.assertFalse((self.d / "agents/agents").exists())
        self.assertTrue(all((self.d / "agents" / rel).is_file() for rel in self.DELIVERABLES))

    def test_migrate_from_a_folder_inside_the_workspace_plans_for_the_workspace(self):
        before = self.live()
        out = self.run("migrate", self.d / "agents/targets", "--sdlc")
        self.assertEqual(out.exit_code, 0, out.output)
        self.assertEqual(out.output, self.run("migrate", self.d, "--sdlc").output)
        self.assertEqual(self.files(), before)


if __name__ == "__main__":
    unittest.main()


class Layout(unittest.TestCase):
    def test_the_template_map_and_the_code_come_from_layout_yaml(self):
        from developercrew.tools import layout
        self.assertIn(layout.render_map(), (TEMPLATE / "AGENTS.md").read_text())
        self.assertEqual((TEMPLATE / "CLAUDE.md").read_text(), "@AGENTS.md\n")
        self.assertEqual(layout.PLACE, {"workspace": layout.ROOT, "state": f"{layout.ROOT}/state/state.md",
                                        "settings": f"{layout.ROOT}/state/workspace.yaml"})
        self.assertEqual(workspace.DIR, layout.ROOT)
        from crewkit.sdlc import SDLC_MAP
        for p in set(layout.MAP) - set(SDLC_MAP):
            self.assertTrue((TEMPLATE / p.split("/")[0]).exists() or "<" in p.split("/")[0], p)
        for name in ("map", "claude", "settings", "state", "decisions", "findings"):
            self.assertTrue((TEMPLATE / layout.PATHS[name]).is_file(), name)

    def test_write_map_refreshes_an_old_list_and_leaves_the_rest(self):
        from developercrew.tools import layout
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "AGENTS.md"
            f.write_text("# Mine\n\n" + layout.MAP_OPEN + "\n- old\n" + layout.MAP_CLOSE + "\n\ntail\n")
            self.assertTrue(layout.write_map(Path(tmp)))
            self.assertIn(layout.render_map(), f.read_text())
            self.assertTrue(f.read_text().endswith("tail\n"))
            self.assertFalse(layout.write_map(Path(tmp)))
