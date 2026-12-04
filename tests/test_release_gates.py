# The gates that take no profile: placement against a practice file, fails-on-base on a scratch Python
# project whose build copies src/ to dist/, and test-layers against a plan's layers.
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from test_gates import Scratch, invoke

from developercrew.tools.gates import cli
from developercrew.tools.gates.core import SetupError
from developercrew.tools.gates.failsonbase import describe, run_command, split_args, test_selector, with_file
from developercrew.tools.gates.release import (added_files, added_lines, check_practice, glob_re, layer_tests, placement,
                                         plan_layers, plan_tests, platform_touches)

# The case: a test placed where the routing sends it, which the Windows leg does not collect.
PRACTICE = {
    "tests": {"collect": ["unitTests/**/*test.*js", "integrationTests/**/*.test.ts"], "exclude": ["**/fixtures/**"]},
    "legs": [
        {"name": "unit", "os": ["linux"], "select": [{"collect": ["unitTests/**/*test.*js"], "exclude": ["unitTests/resources/**"]}]},
        {"name": "unit-windows", "os": ["windows"],
         "select": [{"collect": ["unitTests/components/**/*test.*js"], "exclude": ["unitTests/components/flaky.test.js"]}]},
        {"name": "integration", "os": ["linux"], "select": [{"collect": ["integrationTests/**/*.test.ts"]}]},
        {"name": "macos-one-file", "os": ["darwin"], "select": [{"collect": ["unitTests/server/uws.test.js"]}]},
    ],
}
SPAWN = "unitTests/security/spawn.test.js"
LAYERED = "---\nlayers:\n  - name: unit\n    path: \"test/unit/**/*.test.mjs\"\n  - name: integration\n" \
          "    path: [\"test/integration/**/*.test.mjs\", \"test/e2e/**\"]\n---\n# plan\n"


PLANS = tempfile.TemporaryDirectory(prefix="crew-plans-test-")


def tearDownModule():
    PLANS.cleanup()


def plan_file(text):
    path = Path(PLANS.name) / f"{len(os.listdir(PLANS.name))}.md"
    path.write_text(text)
    return path


def planned(path, *systems):
    return [{"path": path, "ci": list(systems)}]


class Placement(unittest.TestCase):
    def test_matches_globs_as_mocha_and_the_ci_scripts_write_them(self):
        for glob, path, expected in [
            ("unitTests/**/*test.*js", "unitTests/security/jsLoader/spawnPidIdentity.test.js", True),
            ("unitTests/**/*test.*js", "unitTests/a.test.mjs", True), ("unitTests/**/*test.*js", "unitTests/fixtures/child.cjs", False),
            ("**/fixtures/**", "unitTests/components/fixtures/named-process/spawn-api.mjs", True),
            ("unitTests/resources/**/*{[Ii]ndex,[Hh]nsw}*.js", "unitTests/resources/deep/hnswSearch.js", True),
            ("unitTests/resources/**/*{[Ii]ndex,[Hh]nsw}*.js", "unitTests/resources/table.js", False),
            ("unitTests/a?.js", "unitTests/ab.js", True), ("unitTests/a.js", "unitTestsXa.js", False)]:
            self.assertEqual(bool(glob_re(glob).fullmatch(path)), expected, f"{glob} {path}")

    def test_flags_a_test_the_plan_runs_on_a_system_whose_leg_skips_it_and_passes_it_once_moved(self):
        report, findings = placement(PRACTICE, [SPAWN], planned(SPAWN, "linux", "windows"))
        self.assertEqual([m for _, m in findings], ["the plan needs a windows leg to collect it, and none does"])
        self.assertEqual(report[0][1], ["unit [linux]"])
        moved = "unitTests/components/spawn.test.js"
        self.assertEqual(placement(PRACTICE, [moved], planned(moved, "linux", "windows"))[1], [])
        self.assertEqual(len(placement(PRACTICE, [], planned("unitTests/components/flaky.test.js", "windows"))[1]), 1)

    def test_flags_an_added_test_no_leg_collects_and_leaves_fixtures_and_other_files_alone(self):
        added = ["unitTests/resources/cache.test.js", "unitTests/components/fixtures/x.test.js", "security/spawn.ts",
                 "integrationTests/a.test.ts"]
        report, findings = placement(PRACTICE, added)
        self.assertEqual([path for path, _ in report], ["integrationTests/a.test.ts", "unitTests/resources/cache.test.js"])
        self.assertEqual(findings, [("unitTests/resources/cache.test.js", "no CI leg collects it")])

    def test_reads_the_tests_block_of_a_plan_and_refuses_a_malformed_practice_file(self):
        text = "---\ntests:\n  - path: unitTests/a.test.js\n    ci: [linux, windows]\n  - path: unitTests/b.test.js\n---\n"
        self.assertEqual(plan_tests(plan_file(text)), planned("unitTests/a.test.js", "linux", "windows") + planned("unitTests/b.test.js"))
        for text, error in [("# no front matter\n", "no tests block"), ("---\ntitle: x\n---\n", "no tests block"),
                            ("---\ntests: []\n---\n", "at least one test")]:
            self.assertRaisesRegex(SetupError, error, plan_tests, plan_file(text))
        for practice in ({"tests": {"collect": []}, "legs": []},
                         {"tests": {"collect": []}, "legs": [{"name": "x", "os": "linux", "select": []}]}):
            self.assertRaises(SetupError, check_practice, practice, "p.json")

    def test_reads_platform_code_from_added_lines_outside_prose_test_roots_and_one_file_legs(self):
        spawn = ("security/spawn.ts", ["// Windows has no zombie", "if (process.platform === 'win32') return null;",
                                       "if (process.platform === 'darwin') return ps(pid);"])
        changes = [spawn, ("security/DESIGN.md", ["on 'linux' the boot id"]),
                   ("unitTests/security/reap.js", ["if (process.platform === 'linux') readProc();"])]
        self.assertEqual(platform_touches(PRACTICE, changes), {"windows": "security/spawn.ts"})
        self.assertEqual(platform_touches(PRACTICE, [(spawn[0], spawn[1][:1])]), {})
        own = {**PRACTICE, "platformCode": {"linux": ["procfs"]}}
        self.assertEqual(platform_touches(own, [("src/a.ts", ["read procfs"])]), {"linux": "src/a.ts"})

    def test_flags_an_added_test_no_leg_on_a_system_the_diff_names_collects_whatever_the_plan_says(self):
        touched = {"windows": "security/spawn.ts"}
        findings = placement(PRACTICE, [SPAWN], planned(SPAWN, "linux"), touched)[1]
        self.assertEqual([m for _, m in findings], ["the diff has windows code (security/spawn.ts), and no windows leg collects it"])
        self.assertEqual(placement(PRACTICE, ["unitTests/components/spawn.test.js"], [], touched)[1], [])
        self.assertEqual(placement(PRACTICE, [], planned(SPAWN, "linux"), touched)[1], [])

    def test_lists_what_a_branch_adds_and_exits_1_0_or_2_from_the_command_line(self):
        repo = Scratch("crew-placement-test-")
        self.addCleanup(repo.remove)
        repo.commit("base", {"unitTests/old.test.js": ""})
        repo.git("tag", "base")
        repo.commit("branch", {SPAWN: ""})
        repo.write("unitTests/components/new.test.js", "")
        self.assertEqual(added_files(repo.dir, "base", "HEAD"), [SPAWN])
        self.assertEqual(sorted(added_files(repo.dir, "base")), ["unitTests/components/new.test.js", SPAWN])
        repo.write("practice.json", json.dumps(PRACTICE))
        args = ["placement", "--practice", repo.dir / "practice.json", "--dir", repo.dir, "--base", "base", "--head", "HEAD"]
        windows, linux = (plan_file(f"---\ntests:\n  - path: {SPAWN}\n    ci: [{os}]\n---\n") for os in ("windows", "linux"))
        code, out = invoke(cli, *args, "--plan", windows)
        self.assertEqual((code, out[-1].endswith("fail, 1 findings")), (1, True))
        self.assertEqual(invoke(cli, *args, "--plan", linux)[0], 0)
        self.assertEqual(invoke(cli, *args)[0], 2)
        self.assertEqual(invoke(cli, *args, "--plan", plan_file("# a plan with no front matter\n"))[0], 2)
        self.assertEqual(invoke(cli, *args[:2], repo.dir / "missing.json", "--base", "base", "--plan", windows)[0], 2)
        self.assertEqual(invoke(cli, *args[:5], "--base", "no-such-ref", "--plan", windows)[0], 2)
        repo.commit("platform code", {"security/spawn.ts": "export const slow = process.platform === 'win32';\n"})
        self.assertEqual(added_lines(repo.dir, "base", "HEAD"), [("security/spawn.ts", ["export const slow = process.platform === 'win32';"])])
        code, out = invoke(cli, *args, "--plan", linux)
        self.assertEqual(code, 1)
        self.assertIn(f"{SPAWN}: placement: the diff has windows code (security/spawn.ts), and no windows leg collects it", out)


class FailsOnBaseParts(unittest.TestCase):
    def test_splits_a_command_line_as_a_shell_would_without_a_shell(self):
        self.assertEqual(split_args("npx mocha {file} --grep 'emits exit after unref'"),
                         ["npx", "mocha", "{file}", "--grep", "emits exit after unref"])
        self.assertEqual(split_args("node -e \"console.log(\\\"a b\\\")\" x\\ y ''"), ["node", "-e", 'console.log("a b")', "x y", ""])
        self.assertEqual(split_args("echo '$HOME' \"$HOME\""), ["echo", "$HOME", "$HOME"])
        for text, error in [("echo 'open", "unterminated"), ("   ", "empty"), ("npm ci && npm test", "without a shell")]:
            self.assertRaisesRegex(SetupError, error, split_args, text)
        self.assertEqual(with_file(["node", "--test"], "t.test.mjs"), ["node", "--test", "t.test.mjs"])
        self.assertEqual(with_file(["mocha", "{file}", "--grep", "x"], "t.js"), ["mocha", "t.js", "--grep", "x"])

    def test_reports_a_failed_command_by_its_exit_and_first_stderr_line_never_its_argv(self):
        here = tempfile.gettempdir()
        result = run_command([sys.executable, "-c", "import sys; print('\\nfirst\\nsecond', file=sys.stderr); sys.exit(3)", "token"], here, 60)
        self.assertEqual((result, describe(result)), ((3, "first"), "exit 3: first"))
        self.assertEqual(run_command([sys.executable, "-c", "print('on stdout'); exit(1)"], here, 60), (1, "on stdout"))
        self.assertRegex(describe(run_command(["crew-no-such-command"], here, 60)), r"^exit 127: crew-no-such-command did not start \(E[A-Z]+\)$")
        self.assertEqual(run_command([sys.executable, "-c", "import time; time.sleep(5)"], here, 0.2)[1], "timed out after 0.2 s")

    def test_selects_test_paths_from_globs_a_plan_and_the_defaults(self):
        self.assertTrue(test_selector()("test/a.test.mjs") and not test_selector()("src/a.mjs"))
        self.assertTrue(test_selector(["spec/**"])("spec/a.mjs") and not test_selector(["spec/**"])("test/a.test.mjs"))
        self.assertRaises(SetupError, test_selector, plan=os.path.join(tempfile.gettempdir(), "crew-no-such-plan.md"))


TEST = "import sys\nsys.path.insert(0, 'dist')\nfrom add import add\nsys.exit(0 if add({0}) == {1} else 'adds')\n"
FIXED = "def add(a, b):\n    return a + b\n"


class FailsOnBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = Scratch("crew-fails-on-base-test-")
        cls.repo.commit("base", {".gitignore": "dist/\n", "build.py": "import shutil\nshutil.copytree('src', 'dist')\n",
                                 "src/add.py": "def add(a, b):\n    return a - b\n", "test/test_zero.py": TEST.format("0, 0", 0)})
        for name, files in [("fix", {"src/add.py": FIXED, "test/test_add.py": TEST.format("1, 2", 3)}),
                            ("weak", {"src/add.py": FIXED, "test/test_zero.py": TEST.format("2, 0", 2)}),
                            ("broken", {"test/test_add.py": TEST.format("1, 2", 3)}), ("source-only", {"src/add.py": FIXED})]:
            cls.repo.git("checkout", "-q", "-b", name, "main")
            cls.repo.commit(name, files)

    @classmethod
    def tearDownClass(cls):
        cls.repo.remove()

    def gate(self, head, *extra):
        code, out = invoke(cli, "fails-on-base", "--repo", self.repo.dir, "--base", "main", "--head", head,
                           "--setup", f"{sys.executable} build.py", "--test-cmd", f"{sys.executable} {{file}}", *extra)
        self.assertEqual(self.repo.git("worktree", "list", "--porcelain").count("worktree "), 1, "every worktree is removed")
        left = [n for n in os.listdir(tempfile.gettempdir()) if n.startswith("crew-fails-on-base-") and "test" not in n]
        self.assertEqual(left, [], "the scratch directory is removed")
        return code, out

    def test_passes_a_test_that_fails_on_base_with_only_the_test_applied_and_passes_at_the_head(self):
        code, out = self.gate("fix")
        self.assertEqual(code, 0, out)
        self.assertRegex(out[0], r"^test/test_add\.py: base exit 1: .*adds.*; head exit 0$")
        self.assertRegex(out[-1], r"fails-on-base on 1 test files, .*: pass$")

    def test_fails_a_test_that_already_passes_on_base_or_fails_at_the_head(self):
        code, out = self.gate("weak")
        self.assertEqual(code, 1, out)
        self.assertIn("test/test_zero.py: fails-on-base: passes on base with the test changes applied, so it proves nothing", out)
        code, out = self.gate("broken")
        self.assertEqual(code, 1, out)
        self.assertTrue(any(line.startswith("test/test_add.py: fails-on-base: fails on head, exit 1") for line in out))
        self.assertFalse(any("proves nothing" in line for line in out))

    def test_exits_2_when_no_test_file_changed_a_setup_step_fails_or_the_base_is_missing(self):
        code, out = self.gate("source-only")
        self.assertEqual(code, 2)
        self.assertIn("no test file changes", out[0])
        code, out = self.gate("fix", "--setup", f"{sys.executable} -c \"exit(4)\"")
        self.assertEqual(code, 2)
        self.assertIn("setup on base failed, exit 4", out[0])
        self.assertEqual(invoke(cli, "fails-on-base", "--repo", self.repo.dir, "--base", "no-such-ref")[0], 2)
        self.assertEqual(invoke(cli, "fails-on-base", "--repo", self.repo.dir)[0], 2)


class TestLayers(unittest.TestCase):
    def test_reads_the_layers_list_of_a_plan_and_refuses_a_plan_without_one(self):
        self.assertEqual(plan_layers(plan_file(LAYERED)), [("unit", ["test/unit/**/*.test.mjs"]),
                                                           ("integration", ["test/integration/**/*.test.mjs", "test/e2e/**"])])
        for text, error in [("# no front matter\n", "no layers list"), ("---\ntests:\n  - path: a.test.js\n---\n", "no layers list"),
                            ("---\nlayers: []\n---\n", "at least one layer"), ("---\nlayers:\n  - name: unit\n---\n", "a name and a path glob")]:
            self.assertRaisesRegex(SetupError, error, plan_layers, plan_file(text))
        changes = [("test/unit/a.test.mjs", ["test()"]), ("test/integration/b.test.mjs", []), ("src/a.mjs", ["x"])]
        self.assertEqual([t for _, _, t in layer_tests(plan_layers(plan_file(LAYERED)), changes)], [["test/unit/a.test.mjs"], []])

    def test_fails_a_branch_missing_a_layer_passes_one_with_every_layer_and_exits_2_without_layers(self):
        repo = Scratch("crew-test-layers-test-")
        self.addCleanup(repo.remove)
        repo.commit("base", {"src/add.mjs": "export const add = (a, b) => a - b;\n", "test/unit/zero.test.mjs": "test('zero');\n"})
        repo.git("checkout", "-q", "-b", "unit-only")
        repo.commit("unit", {"src/add.mjs": "export const add = (a, b) => a + b;\n", "test/unit/add.test.mjs": "test('adds');\n"})
        repo.git("checkout", "-q", "-b", "both")
        repo.commit("integration", {"test/e2e/add.test.mjs": "test('adds end to end');\n"})
        args, plan = ["test-layers", "--repo", repo.dir, "--base", "main"], plan_file(LAYERED)
        code, out = invoke(cli, *args, "--head", "unit-only", "--plan", plan)
        self.assertEqual(code, 1, out)
        self.assertIn("unit (test/unit/**/*.test.mjs): test/unit/add.test.mjs", out)
        self.assertIn("integration: test-layers: the diff adds no test under test/integration/**/*.test.mjs, test/e2e/**", out)
        self.assertEqual(invoke(cli, *args, "--head", "both", "--plan", plan), (0, out[:1] + [
            "integration (test/integration/**/*.test.mjs, test/e2e/**): test/e2e/add.test.mjs", "test-layers on 2 layers against main: pass"]))
        code, out = invoke(cli, *args, "--head", "both", "--plan", plan_file("---\ntests:\n  - path: test/unit/add.test.mjs\n---\n"))
        self.assertEqual((code, "no layers list" in out[0]), (2, True))
        self.assertEqual(invoke(cli, *args, "--head", "both", "--plan", repo.dir / "missing.md")[0], 2)
        self.assertEqual(invoke(cli, *args)[0], 2)
        self.assertEqual(invoke(cli, *args[:3], "--base", "no-such-ref", "--plan", plan)[0], 2)
