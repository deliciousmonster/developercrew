"""developer stopall: which processes it selects, from injected tables, and a real stop of processes the test spawns."""

import contextlib
import io
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
import uuid
from pathlib import Path

from developercrew.render.agents import load, roles_file
from developercrew.tools import guard, procs, stopall
from developercrew.tools.procs import Config, Proc, Service

ME, S, OTHER = 501, "sess-a", "sess-b"
SNAP = "/bin/zsh -c source /h/.claude/shell-snapshots/snapshot-zsh-1-x.sh 2>/dev/null || true && eval 'x' && pwd -P >| /tmp/claude-ab12-cwd"


UNSET = object()


def p(pid, ppid, command, marker=S, uid=ME, env=UNSET, claude=100):
    env = env if env is not UNSET else ({procs.MARKER: marker, procs.ROOT_VAR: str(claude)} if marker else {})
    return Proc(pid, ppid, uid, command, tuple(command.split()), env)


TABLE = [
    p(1, 0, "/sbin/launchd", marker=None, uid=0),
    p(50, 1, "-zsh", marker=None),
    p(100, 50, "claude --resume", marker=None),
    p(200, 100, SNAP),  # the Lead's shell running stopall
    p(201, 200, "uv run developer stopall"),
    p(202, 201, "python developer stopall"),
    p(203, 202, "ps -A -o pid="),
    p(300, 100, "node /opt/mcp/server.js"),  # an MCP server
    p(301, 300, "node /opt/mcp/worker.js"),
    p(310, 100, "bash -c npx some-lsp --stdio"),  # a shell that is not the Bash tool's
    p(400, 100, SNAP, env=None),  # a background Bash-tool shell; macOS hides /bin/zsh's env
    p(401, 400, "/bin/sleep 600", env=None),
    p(402, 400, "cargo build --release"),
    p(403, 400, "node nested-session-server.js", marker=OTHER),  # another session's id under one of our shells
    p(500, 1, "node /w/node_modules/.bin/vite preview"),  # orphaned, still marked
    p(600, 1, "node /w/vite preview", marker=OTHER),
    p(700, 1, "/r/bin/mynode start --root /r", marker=None),
    p(701, 1, "/r/bin/mynode start --root /r2", marker=OTHER),
    p(702, 1, "/r/bin/mynode start --root /r3", env={}),
    p(703, 1, "/r/bin/mynode start --root /r4", env=None),
    p(510, 1, "/bin/sleep 900", env=None),  # orphaned, env unreadable: unknown
    p(800, 1, "python -m http.server 9999"),
    p(850, 1, "/opt/homebrew/bin/sccache"),
    p(900, 1, "myserver --listen 127.0.0.1:3000", uid=777),
]
MYNODE = Service(name="mynode", match=r"/mynode start\b")


def verdicts(cfg, table=TABLE):
    return {r.pid: (r.source, r.verdict) for r in procs.select(table, cfg)}


def cfg(**kw):
    base = {"session": S, "self_pid": 202, "claude_pid": 100, "uid": ME, "services": (MYNODE,), "keep": (r"http\.server",)}
    return Config(**(base | kw))


class Selection(unittest.TestCase):
    def setUp(self):
        self.got = verdicts(cfg())

    def test_own_ancestors_descendants_and_claude_excluded(self):
        for pid in (1, 50, 100, 200, 201, 202, 203):
            self.assertNotIn(pid, self.got, pid)

    def test_mcp_and_other_non_bash_children_of_claude_kept(self):
        for pid in (300, 301, 310):
            self.assertNotIn(pid, self.got, pid)

    def test_bash_tool_shell_and_its_descendants_selected_by_the_tree(self):
        for pid in (400, 401, 402):
            self.assertEqual(self.got[pid], ("session", "target"), pid)

    def test_orphan_with_marker_selected(self):
        self.assertEqual(self.got[500], ("session", "target"))

    def test_orphan_with_unreadable_env_left_alone(self):
        self.assertNotIn(510, self.got)

    def test_other_session_never_selected(self):
        self.assertNotIn(600, self.got)
        self.assertNotIn(403, self.got)

    def test_service_without_marker_selected(self):
        self.assertEqual(self.got[700], ("service:mynode", "target"))
        self.assertEqual(self.got[702], ("service:mynode", "target"))

    def test_service_of_another_session_reported_not_stopped(self):
        self.assertEqual(self.got[701], ("service:mynode", "another session's"))
        self.assertEqual(verdicts(cfg(all_sessions=True))[701], ("service:mynode", "target"))

    def test_unreadable_env_never_authorizes_a_signal(self):
        self.assertEqual(self.got[703], ("service:mynode", "env unreadable"))

    def test_keep_wins_even_when_marked(self):
        self.assertEqual(self.got[800], ("session", "keep"))
        self.assertEqual(self.got[850], ("session", "keep"))
        self.assertEqual(verdicts(cfg(keep=(r"/mynode start",)))[700], ("service:mynode", "keep"))

    def test_other_users_untouched(self):
        self.assertNotIn(900, self.got)

    def test_claude_root_learned_from_the_marker_when_claude_pid_unset(self):
        got = verdicts(cfg(claude_pid=None))
        self.assertNotIn(300, got)
        self.assertNotIn(100, got)
        self.assertEqual(got[400], ("session", "target"))

    def test_a_named_root_counts_only_for_its_own_descendants(self):
        stray = p(520, 1, "python -c sleep", marker="t-only")  # carries CLAUDE_PID=100 by inheritance
        got = verdicts(cfg(session="t-only", claude_pid=None, services=()), [*TABLE, stray])
        self.assertEqual(got, {520: ("session", "target")})

    def test_bash_tool_shell_test(self):
        self.assertTrue(procs.is_bash_tool_shell(TABLE[3]))
        self.assertTrue(procs.is_bash_tool_shell(p(1, 1, "/bin/sh -c eval 'x' < /dev/null && pwd -P >| /tmp/claude-9f-cwd")))
        self.assertFalse(procs.is_bash_tool_shell(p(1, 1, "bash -c npx mcp-server")))
        self.assertFalse(procs.is_bash_tool_shell(p(1, 1, "node /h/.claude/shell-snapshots/snapshot-x.js")))


class DockerRun(unittest.TestCase):
    def test_cidfile_and_name(self):
        argv = ["/usr/local/bin/docker", "run", "--rm", "-it", "--cidfile", "/t/c.cid", "--name=cell-1", "-e", "A=B",
                "img:1", "app", "--name", "not-this"]
        self.assertEqual(procs.docker_run(argv), {"cidfile": "/t/c.cid", "name": "cell-1"})
        self.assertEqual(procs.docker_run(["docker", "container", "run", "--sig-proxy=false", "--name", "n", "img"]),
                         {"name": "n"})

    def test_not_a_run(self):
        self.assertIsNone(procs.docker_run(["docker", "ps"]))
        self.assertIsNone(procs.docker_run(["spin", "up"]))
        self.assertEqual(procs.docker_run(["docker", "run", "img", "--name", "x"]), {})

    def test_container_found_from_the_client_cidfile(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "c.cid").write_text("abc123\n")
            client = p(410, 400, f"docker run --rm --cidfile {d}/c.cid img")
            table = [*TABLE, client]
            c = cfg(services=())
            plan = stopall.Plan(c, procs.select(table, c), {x.pid: x for x in table})
            stopall.find_containers(plan)
        self.assertEqual(plan.containers, {"abc123": "session"})


class Settings(unittest.TestCase):
    def ws(self, text: str) -> str:
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        (Path(d) / "agents/state").mkdir(parents=True)
        (Path(d) / "agents/state/workspace.yaml").write_text(text)
        return d

    def test_services_and_keep_read_from_the_workspace(self):
        d = self.ws("services:\n  - {name: web, match: 'vite preview', stop: [npm, stop], containers: [label=x]}\n"
                    "keep: ['postgres']\n")
        data = stopall.settings(d)
        self.assertEqual(stopall.services_of(data), (Service("web", "vite preview", ("npm", "stop"), "", ("label=x",)),))
        self.assertEqual(data["keep"], ["postgres"])

    def test_malformed_services_refused_with_2(self):
        d = self.ws("services:\n  - {name: web}\n")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(stopall.cli(["--session", "x", "--workspace", d, "--dry-run"]), 2)

    def test_no_session_refused_with_2(self):
        env = {k: v for k, v in os.environ.items() if k != procs.MARKER}
        with unittest.mock.patch.dict(os.environ, env, clear=True), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(stopall.cli([]), 2)


class Guard(unittest.TestCase):
    POLICY = json.loads(roles_file(load()))

    def call(self, command, cwd, agent_id=None):
        event = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd}
        return guard.pre(event | ({"agent_type": "general-purpose", "agent_id": agent_id} if agent_id else {}),
                         self.POLICY)

    def test_only_the_lead_runs_stopall(self):
        wt = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, wt)
        (Path(wt) / "agents/state").mkdir(parents=True)
        (Path(wt) / "agents/state/workspace.yaml").write_text("account:\n  github: someone\n")
        for typed in ("developer stopall", "uv run --project /crew developer stopall --dry-run",
                      "cd /w && uv run developer stopall --grace 5", "python -m developercrew.main stopall",
                      "uv run python -m developercrew.tools.stopall --json"):
            for cwd in (wt, "/nowhere"):
                self.assertIn("subagent never-list", self.call(typed, cwd, "a1") or "", (typed, cwd))
            self.assertIsNone(self.call(typed, wt), "the Lead, the main session, runs it")
        self.assertIsNone(self.call("uv run developer gates all --profile python --dir src", wt, "a1"))


def spawn(marker: str) -> int:
    """An orphaned sleep carrying marker, in a session of its own: the shape a reparented dev server has.
    It sleeps in Python, since macOS hides the env of /bin/sleep and every platform binary."""
    env = os.environ | {procs.MARKER: marker}
    sleeper = f"{shlex.quote(sys.executable)} -c 'import time; time.sleep(300)'"
    out = subprocess.run(["/bin/sh", "-c", f"{sleeper} >/dev/null 2>&1 & echo $!"], env=env, capture_output=True,
                         text=True, check=True, start_new_session=True).stdout
    return int(out.strip())


def running(pid: int) -> bool:
    return pid in stopall.alive([pid])


class RealStop(unittest.TestCase):
    def setUp(self):
        self.spawned = []
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.reap)

    def reap(self):
        for pid in self.spawned:  # only what this test spawned
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)

    def stop(self, marker: str, expect: list) -> int:
        c = Config(session=marker, self_pid=os.getpid())
        self.assertEqual(sorted(r.pid for r in stopall.plan_for(c).targets), sorted(expect))
        with contextlib.redirect_stdout(io.StringIO()):
            return stopall.cli(["--session", marker, "--workspace", self.tmp.name, "--grace", "5"])

    def test_marked_sleep_is_stopped(self):
        marker = f"stopall-test-{uuid.uuid4()}"
        pid = spawn(marker)
        self.spawned.append(pid)
        self.assertTrue(running(pid))
        self.assertEqual(self.stop(marker, [pid]), 0)
        self.assertFalse(running(pid))

    def test_another_markers_sleep_survives(self):
        mine, theirs = f"stopall-test-{uuid.uuid4()}", f"stopall-test-{uuid.uuid4()}"
        pid, other = spawn(mine), spawn(theirs)
        self.spawned += [pid, other]
        self.assertEqual(self.stop(mine, [pid]), 0)
        time.sleep(0.2)
        self.assertFalse(running(pid))
        self.assertTrue(running(other))


if __name__ == "__main__":
    unittest.main()
