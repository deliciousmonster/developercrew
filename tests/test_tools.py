# The crew's CrewAI tools: every class tools.yaml binds is registered or named as unbuilt, and each
# tool refuses what tools.yaml says it refuses before anything runs.
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from developercrew.tools.custom_tool import TOOLS
from developercrew.tools.local import git_refusal, profile_allows
from developercrew.tools.run import ROOT, clip, run

BUILT_IN = {"ScrapeWebsiteTool", "MCPServerAdapter"}
UNBUILT = {"DockerLocalTool", "BoardReadTool", "BoxCleanupTool", "SecretsStoreTool"}


class Registry(unittest.TestCase):
    def test_every_bound_class_is_registered_built_in_or_named_unbuilt(self):
        caps = yaml.safe_load((ROOT / "src/developercrew/config/tools.yaml").read_text())["capabilities"]
        bound = {b["class"] for c in caps.values() for b in c.get("crewai") or []}
        self.assertEqual(bound - BUILT_IN - UNBUILT, set(TOOLS))
        for cls in TOOLS.values():
            cls()


class Git(unittest.TestCase):
    def test_refuses_outbound_and_broad_adds(self):
        for args in (["push"], ["add", "-A"], ["add", "--all"], ["add", "."], ["commit", "-am", "x"],
                     ["commit", "--all"], ["config", "alias.x", "!rm"], ["-c", "core.pager=x", "log"], [],
                     ["-c", "user.name=x", "-c", "core.sshCommand=y", "commit", "-m", "x"], ["-c", "user.name=x", "push"]):
            self.assertIsNotNone(git_refusal(args), args)

    def test_allows_reads_and_named_adds(self):
        for args in (["status"], ["add", "src/a.rs"], ["commit", "-m", "x"], ["config", "--get", "user.name"]):
            self.assertIsNone(git_refusal(args), args)

    @staticmethod
    def staged(d: str):
        subprocess.run(["git", "init", "-q", d], check=True)
        Path(d, "f").write_text("x")
        git = TOOLS["GitLocalTool"]()
        git._run(d, ["add", "f"])
        return git

    def test_a_commit_may_carry_its_author_per_command(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"DEVELOPER_ROOTS": d}):
            git = self.staged(d)
            out = git._run(d, ["-c", "user.name=Crew", "-c", "user.email=crew@example.com", "-c", "commit.gpgsign=false",
                               "commit", "-q", "-m", "x"])
            self.assertTrue(out.startswith("exit 0"), out)
            self.assertEqual(git._run(d, ["log", "-1", "--format=%cn <%ce> %ai"]).split("\n")[1][:24], "Crew <crew@example.com> ")
            self.assertTrue(git._run(d, ["log", "-1", "--format=%ai"]).endswith("+0000"))

    def test_commit_runs_in_utc(self):
        ident = {f"GIT_{who}_{what}": val for who in ("AUTHOR", "COMMITTER") for what, val in (("NAME", "t"), ("EMAIL", "t@t"))}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {**ident, "TZ": "America/Chicago", "DEVELOPER_ROOTS": d}):
            git = self.staged(d)
            self.assertTrue(git._run(d, ["commit", "-q", "-m", "x"]).startswith("exit 0"))
            self.assertIn("+0000", git._run(d, ["log", "-1", "--format=%ai"]))


class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(os.path.realpath(self.tmp.name))
        self.env = mock.patch.dict(os.environ, {"DEVELOPER_ROOTS": str(self.dir)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_paths_outside_the_roots_or_relative_are_refused(self):
        with tempfile.TemporaryDirectory() as other:
            Path(other, "f").write_text("x")
            for tool, args in ((TOOLS["ReadFileTool"](), (f"{other}/f",)), (TOOLS["ListDirectoryTool"](), (other,)),
                               (TOOLS["WriteFileTool"](), (f"{other}/g", "x")), (TOOLS["ReadFileTool"](), ("f",)),
                               (TOOLS["GitLocalTool"](), (other, ["status"]))):
                self.assertTrue(tool._run(*args).startswith("refused"), args)

    def test_listing_skips_heavy_directories_and_stops_at_its_cap(self):
        (self.dir / "node_modules/x").mkdir(parents=True)
        (self.dir / "src").mkdir()
        for i in range(450):
            (self.dir / "src" / f"f{i}.txt").write_text("")
        out = TOOLS["ListDirectoryTool"]()._run(str(self.dir), depth=1)
        self.assertEqual(out, "src/\n[not listed: node_modules]")
        out = TOOLS["ListDirectoryTool"]()._run(str(self.dir))
        self.assertIn("[stopped at 400 entries", out)
        self.assertNotIn("node_modules/x", out)

    def test_read_takes_a_line_range_and_refuses_secrets_and_binaries(self):
        (self.dir / "a.txt").write_text("\n".join(f"l{i}" for i in range(1, 11)))
        read = TOOLS["ReadFileTool"]()
        self.assertEqual(read._run(str(self.dir / "a.txt"), 3, 2), "l3\nl4\n[6 more lines; read from line 5]")
        (self.dir / ".env").write_text("K=v")
        (self.dir / "b.bin").write_bytes(b"\0\1")
        for name in (".env", "b.bin"):
            self.assertTrue(read._run(str(self.dir / name)).startswith("refused"), name)

    def test_write_creates_directories_and_refuses_git_internals(self):
        write = TOOLS["WriteFileTool"]()
        self.assertTrue(write._run(str(self.dir / "n/e/w.md"), "hi").startswith("wrote"))
        self.assertEqual((self.dir / "n/e/w.md").read_text(), "hi")
        self.assertTrue(write._run(str(self.dir / ".git/hooks/pre-commit"), "x").startswith("refused"))


class Profile(unittest.TestCase):
    def test_profile_commands_run_and_others_do_not(self):
        self.assertTrue(profile_allows("rust", ["cargo", "nextest", "run", "--workspace"]))
        self.assertTrue(profile_allows("rust", ["cargo", "+nightly", "miri", "test"]))
        self.assertTrue(profile_allows("go", ["go", "test", "-count=1", "./..."]))
        self.assertFalse(profile_allows("rust", ["cargo", "publish"]))
        self.assertFalse(profile_allows("rust", ["curl", "https://example.com"]))
        self.assertFalse(profile_allows("rust", ["bash", "-c", "cargo build"]))
        self.assertFalse(profile_allows("go", ["cargo", "build"]))
        self.assertTrue(profile_allows("typescript-node", ["node", "--test"]))
        self.assertTrue(profile_allows("typescript-node", ["npx", "--no", "--", "eslint", "."]))
        self.assertFalse(profile_allows("typescript-node", ["npx", "eslint", "."]))
        self.assertTrue(profile_allows("jvm", ["./mvnw", "-B", "-ntp", "test"]))
        self.assertTrue(profile_allows("go", ["go", "version"]))
        self.assertTrue(profile_allows("go", ["gofmt", "-l", "."]))
        self.assertFalse(profile_allows("go", ["python3", "--version"]))
        self.assertTrue(profile_allows("go", ["go", "env", "GOOS", "GOARCH"]))
        self.assertTrue(profile_allows("go", ["staticcheck", "./..."]))
        self.assertTrue(profile_allows("jvm", ["./gradlew", "testClasses"]))
        self.assertFalse(profile_allows("jvm", ["./gradlew", "publishToMavenLocal"]))
        self.assertTrue(profile_allows("go", ["gofmt", "-d", "uuid.go"]))
        for argv in (["npm", "publish"], ["./gradlew", ":app:publish"], ["./mvnw", "-B", "org.x:y:deploy"], ["node", "evil.js"]):
            self.assertFalse(profile_allows("jvm" if argv[0].startswith("./") else "typescript-node", argv), argv)

    def test_box_checks_run_under_any_profile(self):
        for argv in (["df", "-h"], ["du", "-sh", "/tmp"], ["ps", "-ax"], ["lsof", "-iTCP:3000"], ["uname", "-srm"], ["sw_vers"], ["date", "-u"]):
            self.assertTrue(profile_allows("", argv), argv)
        self.assertFalse(profile_allows("", ["du", "-a", "/"]))
        self.assertFalse(profile_allows("", ["date", "0101000026"]))
        for argv in (["uname", "-a"], ["uname", "-n"], ["uname", "-sn"]):
            self.assertFalse(profile_allows("", argv), argv)

    def test_a_tool_that_cannot_execute_is_reported_not_raised(self):
        self.assertTrue(run(["/etc/hosts"]).startswith("not run: /etc/hosts"))

    def test_long_output_keeps_the_result_lines_the_tail_would_cut(self):
        # go test -v over many packages: each package's ok line sits among its tests, far from the end.
        lines = []
        for p in range(40):
            lines += [f"=== RUN   TestCase{p}_{i}\n--- PASS: TestCase{p}_{i} (0.00s)" for i in range(30)]
            lines.append(f"ok  \texample.com/pkg{p}\t0.0{p % 10}s")
        lines[5] = "--- FAIL: TestCase0_2 (0.01s)"
        out = clip("\n".join(lines))
        self.assertLess(len(out), 20000)
        self.assertIn("ok  \texample.com/pkg0\t", out)
        self.assertIn("--- FAIL: TestCase0_2", out)
        self.assertIn("--- PASS: 1199", out)

    def test_long_json_output_keeps_package_results_and_test_counts(self):
        lines = []
        for p in range(40):
            for i in range(30):
                lines.append(f'{{"Action":"output","Package":"x/p{p}","Test":"T{i}","Output":"=== RUN   T{i}\\n"}}')
                lines.append(f'{{"Action":"pass","Package":"x/p{p}","Test":"T{i}","Elapsed":0}}')
            lines.append(f'{{"Action":"pass","Package":"x/p{p}","Elapsed":0.01}}')
        out = clip("\n".join(lines))
        self.assertIn('"Action":"pass","Package":"x/p0","Elapsed"', out)
        self.assertIn("--- PASS: 1200", out)

    def test_secret_in_argv_is_refused(self):
        out = TOOLS["ProfileCommandTool"]()._run("rust", ".", ["cargo", "build", "TOKEN=abc"])
        self.assertTrue(out.startswith("refused"))


class Web(unittest.TestCase):
    def test_paths_cannot_leave_the_host(self):
        gh = TOOLS["GitHubReadTool"]()
        for path in ("https://evil.example/x", "//evil.example/x", "/x@evil", "/a b"):
            self.assertTrue(gh._run(path).startswith("refused"), path)

    def test_npm_refuses_registry_and_auth_flags(self):
        npm = TOOLS["NpmRegistryReadTool"]()
        self.assertTrue(npm._run("view", args=["x", "--registry=https://evil"]).startswith("refused"))
        self.assertTrue(npm._run("publish").startswith("refused"))


if __name__ == "__main__":
    unittest.main()
