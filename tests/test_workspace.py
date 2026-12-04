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


class AgentsRoot(unittest.TestCase):
    """An agents/developer/ record, the older layout, found by resolve and lifted into agents/ by migrate."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        git(self.d, "init", "-q")
        old = self.d / "agents/developer"
        for rel, text in {"README.md": "# Our record\n\nRead `state.md` first, then `decisions.md`.\n",
                          "state.md": "Record: `agents/developer/`. Gate: `zsh agents/developer/tools/gate.sh`.\n",
                          "workspace.yaml": "roles:\n  gate: {command: agents/developer/tools/gate.sh}\n",
                          "decisions.md": "- 2026-10-16: the record is agents/developer.\n", "findings.md": "# Findings\n",
                          "MIGRATION.md": "m\n", "journal/2026-10-27.md": "Wrote agents/developer/evidence/2026-10-27/x.log.\n",
                          "knowledge/INDEX.md": "Paths are relative to `agents/developer/knowledge/`.\n",
                          "knowledge/roles/lead.md": "`python3 agents/developer/tools/status.py`\n",
                          "evidence/2026-10-08/a.log": "a\n", "tools/gate.sh": "echo agents/developer/evidence\n",
                          "procedures/merge-roll-smoke.md": "Run agents/developer/tools/gate.sh.\n"}.items():
            (old / rel).parent.mkdir(parents=True, exist_ok=True)
            (old / rel).write_text(text)
        (old / "evidence-2026-10-08").symlink_to("evidence/2026-10-08")

    def test_resolve_names_the_older_record_and_initializes_nothing_over_it(self):
        found = workspace.resolve([], cwd=self.d / "agents/developer/knowledge", home=self.d, dry=True, init=True)
        self.assertEqual((found["workdir"], found["exists"], found["created"]), (self.d, False, None))
        self.assertEqual(found["legacy"], self.d / "agents/developer")
        self.assertIn("agents/developer", found["found"])
        self.assertFalse((self.d / "agents/state").exists())

    def test_migrate_lifts_it_into_agents_and_renders_the_map(self):
        from click.testing import CliRunner

        from developercrew.tools import layout
        out = CliRunner().invoke(workspace.cli, ["migrate", str(self.d), "--apply"])
        self.assertEqual(out.exit_code, 0, out.output)
        ws = self.d / "agents"
        self.assertEqual(sorted(p.name for p in ws.iterdir() if p.is_file()), ["AGENTS.md", "CLAUDE.md"])
        self.assertEqual(sorted(p.name for p in ws.iterdir() if p.is_dir()),
                         ["archive", "evidence", "journal", "knowledge", "state", "targets", "tools"])
        text = (ws / "AGENTS.md").read_text()
        self.assertTrue(text.startswith("# Our record\n\nRead `state/state.md` first, then `state/decisions.md`.\n"), text)
        self.assertIn(layout.render_map(), text)
        self.assertEqual((ws / "state/state.md").read_text(), "Record: `agents/`. Gate: `zsh agents/tools/gate.sh`.\n")
        self.assertIn("agents/tools/gate.sh", (ws / "state/workspace.yaml").read_text())
        self.assertIn("agents/developer", (ws / "state/decisions.md").read_text(), "a ruling keeps its words")
        self.assertIn("agents/developer/evidence", (ws / "journal/2026-10-27.md").read_text(), "history keeps its paths")
        self.assertEqual((ws / "knowledge/roles/lead.md").read_text(), "`python3 agents/tools/status.py`\n")
        self.assertEqual((ws / "knowledge/procedures/merge-roll-smoke.md").read_text(), "Run agents/tools/gate.sh.\n",
                         "procedures/, which dev's tree still tracks, folds into knowledge/")
        self.assertTrue((ws / "archive/MIGRATION.md").is_file() and (ws / "archive/path-moves.md").is_file())
        self.assertFalse((ws / "developer").exists())
        found = workspace.resolve([], cwd=ws / "state", home=self.d, dry=True)
        self.assertEqual((found["workdir"], found["exists"], found["legacy"]), (self.d, True, None))
        self.assertTrue(workspace.inside(ws / "knowledge") and not workspace.inside(self.d))

    def test_a_second_migrate_changes_nothing(self):
        from click.testing import CliRunner

        def files():
            return {str(p.relative_to(self.d)): p.read_bytes() for p in sorted(self.d.rglob("*")) if p.is_file() and ".git" not in p.parts}

        self.assertEqual(CliRunner().invoke(workspace.cli, ["migrate", str(self.d), "--apply"]).exit_code, 0)
        (self.d / "agents/knowledge/INDEX.md").write_text("# Index\n")  # a target's role index keeps its name
        before = files()
        out = CliRunner().invoke(workspace.cli, ["migrate", str(self.d), "--apply"])
        self.assertEqual(out.exit_code, 0, out.output)
        self.assertIn("already in this layout", out.output)
        self.assertIn("applied 0 steps", out.output)
        self.assertEqual(files(), before, "a rerun on the lifted record changes no byte")

    def test_a_collision_refuses_and_moves_nothing(self):
        from click.testing import CliRunner

        (self.d / "agents/developer/evidence-2026-10-09").mkdir()
        (self.d / "agents/developer/evidence-2026-10-09/b.log").write_text("b\n")
        (self.d / "agents/developer/evidence/2026-10-09").mkdir()
        (self.d / "agents/developer/evidence/2026-10-09/b.log").write_text("other\n")
        out = CliRunner().invoke(workspace.cli, ["migrate", str(self.d), "--apply"])
        self.assertNotEqual(out.exit_code, 0)
        self.assertIn("evidence-2026-10-09/b.log", out.output)
        self.assertTrue((self.d / "agents/developer/state.md").is_file())
        self.assertFalse((self.d / "agents/AGENTS.md").exists())


class Sdlc(unittest.TestCase):
    """A new workspace gets crewkit's SDLC deliverables; an existing one, a live record, gets nothing from an update
    until `migrate --sdlc` moves it on purpose."""
    DELIVERABLES = ["brief.md", "design/feedback.md", "design/index.md", "development.md", "interview.md", "requirements.md"]

    def setUp(self):
        from click.testing import CliRunner

        self.run = lambda *args: CliRunner().invoke(workspace.cli, [str(a) for a in args])
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(__import__("shutil").rmtree, self.d)
        git(self.d, "init", "-q")

    def files(self):
        return {str(p.relative_to(self.d)): p.read_bytes() for p in sorted(self.d.rglob("*")) if p.is_file() and ".git" not in p.parts}

    def live(self):
        """A workspace as the crew's 0.1.0 left one: state, map, a target and a legacy PLAN.md, no deliverables."""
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
        self.assertEqual(sorted(str(p.relative_to(ws)) for p in [*ws.glob("*.md"), *ws.glob("design/*.md")]
                                if p.name not in ("AGENTS.md", "CLAUDE.md")), self.DELIVERABLES)
        self.assertIn("`brief.md`", (ws / "AGENTS.md").read_text())
        self.assertNotIn("| Item | State |", (ws / "state/state.md").read_text(), "task status lives in development.md")
        found = workspace.resolve([], cwd=self.d, home=self.d, dry=True)
        self.assertTrue(found["exists"])

    def test_resolve_init_scaffolds_a_new_workspace_too(self):
        found = workspace.resolve([], cwd=self.d, home=self.d, dry=True, init=True)
        self.assertIn("requirements.md", found["created"])

    def test_nothing_the_update_runs_writes_into_a_live_workspace(self):
        from developercrew.tools.state import render

        before = self.live()
        self.assertIn("already in place", self.run("init", self.d).output)
        found = workspace.resolve([], cwd=self.d / "agents/targets", home=self.d, dry=True, init=True)
        self.assertEqual((found["exists"], found["created"]), (True, None))
        self.assertIn("sdlc: no brief.md", render(self.d))
        plan = self.run("migrate", self.d)
        self.assertEqual(plan.exit_code, 0, plan.output)
        self.assertNotIn("scaffold", plan.output)
        self.assertIn("applied 0 steps", self.run("migrate", self.d, "--apply").output)
        self.assertEqual(self.files(), before, "no byte of the live workspace changed")

    def test_init_on_a_live_workspace_refreshes_only_its_map(self):
        from developercrew.tools import layout

        self.live()
        agents = self.d / "agents/AGENTS.md"
        agents.write_text("# Ours\n\n" + layout.MAP_OPEN + "\n- `old`: stale\n" + layout.MAP_CLOSE + "\n\ntail\n")
        before = self.files()
        out = self.run("init", self.d)
        self.assertEqual(out.exit_code, 0, out.output)
        self.assertIn("map refreshed", out.output)
        after = self.files()
        self.assertEqual(agents.read_text(), "# Ours\n\n" + layout.render_map() + "\n\ntail\n")
        self.assertEqual(set(after), set(before), "no file added: no deliverable, no template file")
        self.assertEqual({k: v for k, v in after.items() if k != "agents/AGENTS.md"},
                         {k: v for k, v in before.items() if k != "agents/AGENTS.md"})
        self.assertIn("nothing changed", self.run("init", self.d).output)

    def test_migrate_sdlc_scaffolds_on_purpose_and_names_a_plan_as_a_draft_source(self):
        before = self.live()
        dry = self.run("migrate", self.d, "--sdlc")
        self.assertEqual(dry.exit_code, 0, dry.output)
        self.assertIn("targets/example/PLAN.md: draft source for design/index.md", dry.output)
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
            self.assertIn("targets/example/PLAN.md: draft source for design/index.md", out.output)
        self.assertEqual(plans[0].output, plans[1].output)
        applied = self.run("migrate", self.d / "agents", "--sdlc", "--apply")
        self.assertIn("applied 6 steps", applied.output)
        self.assertFalse((self.d / "agents/agents").exists())
        self.assertTrue(all((self.d / "agents" / rel).is_file() for rel in self.DELIVERABLES))

    def test_migrate_refuses_a_folder_inside_the_workspace(self):
        before = self.live()
        out = self.run("migrate", self.d / "agents/targets", "--sdlc")
        self.assertEqual(out.exit_code, 2, out.output)
        self.assertIn("neither a project nor its workspace", out.output)
        self.assertEqual(self.files(), before)


if __name__ == "__main__":
    unittest.main()


class Layout(unittest.TestCase):
    def test_the_template_map_and_the_code_come_from_layout_yaml(self):
        from developercrew.tools import layout
        self.assertIn(layout.render_map(), (TEMPLATE / "AGENTS.md").read_text())
        self.assertEqual((TEMPLATE / "CLAUDE.md").read_text(), "@AGENTS.md\n")
        self.assertEqual(layout.LAYOUTS, [
            {"workspace": layout.ROOT, "state": f"{layout.ROOT}/state/state.md", "settings": f"{layout.ROOT}/state/workspace.yaml"},
            {"workspace": "agents/developer", "state": "agents/developer/state.md", "settings": "agents/developer/workspace.yaml"}])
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
