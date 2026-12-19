"""`developer stopall`: stop every process this Claude Code session started, and the workspace's declared services.

It signals only exact pids it found (procs.select), never by name, and only the caller's own. A `docker run`
client's container is stopped with `docker stop`, since killing the client leaves the container running.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from developercrew.tools import layout, procs
from developercrew.tools.procs import Config, Row, Service


@dataclass
class Plan:
    cfg: Config
    rows: list
    table: dict
    containers: dict = field(default_factory=dict)  # docker ref -> source, the containers to stop
    held: dict = field(default_factory=dict)  # docker ref -> (source, verdict), found but not this session's
    notes: list = field(default_factory=list)

    @property
    def targets(self) -> list[Row]:
        return [r for r in self.rows if r.verdict == "target"]


def settings(where: str | None) -> dict:
    """services: and keep: from the workspace's state/workspace.yaml, or empty when there is none."""
    folder = layout.record(where or os.getcwd())
    if not folder:
        return {}
    return yaml.safe_load((folder / layout.PLACE["settings"]).read_text(encoding="utf-8")) or {}


def services_of(data: dict) -> tuple:
    out = []
    for s in data.get("services") or []:
        out.append(Service(name=str(s["name"]), match=str(s["match"]), stop=tuple(s.get("stop") or ()),
                           cidfiles=str(s.get("cidfiles") or ""), containers=tuple(s.get("containers") or ())))
    return tuple(out)


def docker(*args: str, timeout: float = 60) -> tuple[int, str]:
    """docker's exit code and stdout; 127 when docker is not installed."""
    if not shutil.which("docker"):
        return 127, ""
    try:
        done = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return 124, ""
    return done.returncode, done.stdout.strip()


def _cid(path: str) -> str | None:
    try:
        return Path(path).read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def clients(plan: Plan) -> list:
    """(client, the ids and names it ran) for every live `docker run` client of the caller's."""
    out = []
    for proc in plan.table.values():
        run = procs.docker_run(proc.argv) if proc.uid == plan.cfg.uid else None
        if run:
            out.append((proc, {run.get("cidfile") and _cid(run["cidfile"]), run.get("name")} - {None, ""}))
    return out


def claim(plan: Plan, ref: str, names: set, source: str) -> None:
    """Stop a service's container unless the live client that ran it is another session's or unreadable."""
    keys = {ref} | names
    if keys & plan.containers.keys():
        return  # already stopped through this session's own client
    for proc, ran in clients(plan):
        if not ran & keys:
            continue
        if proc.env is None:
            plan.held[ref] = (source, "env unreadable")
            return
        if proc.marker not in (None, plan.cfg.session) and not plan.cfg.all_sessions:
            plan.held[ref] = (source, "another session's")
            return
    plan.containers.setdefault(ref, source)


def find_containers(plan: Plan) -> None:
    """The containers behind this plan's `docker run` targets and the services' cidfiles and filters."""
    for row in plan.targets:
        run = procs.docker_run(plan.table[row.pid].argv)
        if run and (ref := (run.get("cidfile") and _cid(run["cidfile"])) or run.get("name")):
            plan.containers[ref] = row.source
        elif run is not None:
            plan.notes.append(f"pid {row.pid} is a docker run client with no --cidfile or --name to stop")
    for s in plan.cfg.services:
        for path in glob.glob(os.path.expanduser(s.cidfiles)) if s.cidfiles else []:
            if cid := _cid(path):
                claim(plan, cid, set(), f"service:{s.name}")
        for flt in s.containers:
            code, out = docker("ps", "--no-trunc", "--filter", flt, "--format", "{{.ID}} {{.Names}}")
            if code:
                plan.notes.append(f"docker ps --filter {flt} exited {code}; containers of {s.name} not read")
            for line in out.splitlines() if not code else []:
                cid, _, names = line.partition(" ")
                claim(plan, cid, set(names.split(",")) - {""}, f"service:{s.name}")


def running(refs) -> set:
    """The refs docker reports as running; a ref docker no longer knows is not running."""
    return {r for r in refs if docker("inspect", "--format", "{{.State.Running}}", r)[1] == "true"}


def plan_for(cfg: Config) -> Plan:
    table = procs.scan()
    plan = Plan(cfg, procs.select(table, cfg), {p.pid: p for p in table})
    find_containers(plan)
    return plan


def alive(pids) -> set:
    """The pids still running, zombies counted as gone."""
    left = {p.pid for p in procs.scan() if not p.zombie}
    return set(pids) & left


def same(was: procs.Proc, cur: procs.Proc | None, uid: int) -> bool:
    """cur is still the process was recorded: command, owner, marker and start time (to ps's second) unchanged."""
    if not cur or cur.command != was.command or cur.uid != uid or (was.env is not None and cur.marker != was.marker):
        return False
    return was.started is None or cur.started is not None and abs(cur.started - was.started) <= 2


def signal_all(plan: Plan, sig: int, pids) -> None:
    """Send sig to each pid that is still the process selected, deepest first; never pid 1 or a protected pid."""
    now = {p.pid: p for p in procs.scan()}
    depth = {pid: len(procs.chain(plan.table, pid)) for pid in pids}
    for pid in sorted(pids, key=lambda p: -depth[p]):
        if pid <= 1 or not same(plan.table[pid], now.get(pid), plan.cfg.uid):
            continue  # gone, or the pid now names another process
        try:
            os.kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            continue


def wait_gone(pids, grace: float) -> set:
    deadline, left = time.monotonic() + grace, set(pids)
    while left and time.monotonic() < deadline:
        time.sleep(0.2)
        left = alive(left)
    return left


def graceful(plan: Plan, grace: float) -> None:
    """Each declared service's stop command, for the services with something to stop."""
    busy = {r.source for r in plan.targets} | set(plan.containers.values())
    for s in plan.cfg.services:
        if not s.stop or f"service:{s.name}" not in busy:
            continue
        try:
            code = subprocess.run(list(s.stop), capture_output=True, timeout=grace, check=False).returncode
        except (OSError, subprocess.TimeoutExpired) as e:
            code = f"failed: {e}"
        plan.notes.append(f"{s.name}: {' '.join(s.stop)} -> {code}")


def execute(plan: Plan, grace: float) -> dict:
    """Stop the plan's targets and containers; return pid or ref -> outcome."""
    graceful(plan, grace)
    outcome: dict = {}
    if plan.containers:
        code, _ = docker("stop", "-t", str(int(grace)), *plan.containers, timeout=grace + 30)
        if code == 127:
            plan.notes.append("docker is not installed; containers not stopped")
        left = running(plan.containers)
        outcome.update({ref: "left" if ref in left else "stopped" for ref in plan.containers})
    pids = [r.pid for r in plan.targets]
    signal_all(plan, signal.SIGTERM, pids)
    left = wait_gone(pids, grace)
    signal_all(plan, signal.SIGKILL, left)
    killed_left = wait_gone(left, 5)
    for pid in pids:
        outcome[pid] = "left" if pid in killed_left else "killed" if pid in left else "stopped"
    return outcome


def table_rows(plan: Plan, outcome: dict, dry: bool) -> list[dict]:
    rows = []
    for r in plan.rows:
        out = ("would stop" if dry else outcome.get(r.pid, "left")) if r.verdict == "target" else r.verdict
        rows.append({"pid": r.pid, "what": r.what, "source": r.source, "outcome": out})
    for ref, source in plan.containers.items():
        out = "would stop" if dry else outcome.get(ref, "left")
        rows.append({"pid": "-", "what": f"container {ref[:12]}", "source": source, "outcome": out})
    for ref, (source, verdict) in plan.held.items():
        rows.append({"pid": "-", "what": f"container {ref[:12]}", "source": source, "outcome": verdict})
    return rows


def report(rows: list[dict], notes: list, as_json: bool, code: int) -> None:
    stopped = sum(r["outcome"] in ("stopped", "killed") for r in rows)
    other = sum(r["outcome"] == "another session's" for r in rows)
    left = sum(r["outcome"] in ("left", "another session's", "env unreadable") for r in rows)
    last = f"stopall: {stopped} stopped, {left} left ({other} another session's)"
    if as_json:
        print(json.dumps({"rows": rows, "notes": notes, "stopped": stopped, "left": left,
                          "another_session": other, "exit": code, "line": last}, indent=1))
        return
    for r in rows:
        print(f"{r['pid']!s:>7}  {r['outcome']:<18} {r['source']:<20} {r['what'][:90]}")
    for n in notes:
        print(f"note: {n}")
    print(last)


def config_from(args) -> Config:
    data = settings(args.workspace)
    # $CLAUDE_PID is the root only of the session this shell belongs to.
    claude = os.environ.get(procs.ROOT_VAR, "") if args.session == os.environ.get(procs.MARKER) else ""
    return Config(session=args.session, self_pid=os.getpid(), claude_pid=int(claude) if claude.isdigit() else None,
                  self_pgid=os.getpgrp(),
                  services=services_of(data), keep=tuple(data.get("keep") or ()), all_sessions=args.all_sessions)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="developer stopall", description=__doc__.splitlines()[0])
    p.add_argument("--session", default=os.environ.get(procs.MARKER), help="session id (default: $CLAUDE_CODE_SESSION_ID)")
    p.add_argument("--workspace", help="the folder whose agents/state/workspace.yaml declares services (default: cwd)")
    p.add_argument("--grace", type=float, default=20, help="seconds between SIGTERM and SIGKILL (default 20)")
    p.add_argument("--all-sessions", action="store_true", help="stop a declared service even if another session started it")
    p.add_argument("--dry-run", action="store_true", help="list the targets and signal nothing")
    p.add_argument("--json", action="store_true", help="machine output")
    return p


def unfinished(plan: Plan) -> bool:
    """Something of this session or a declared service remains; another session's alone does not count."""
    return bool(plan.targets or any(r.verdict == "env unreadable" for r in plan.rows)
                or any(v == "env unreadable" for _, v in plan.held.values()) or running(plan.containers))


def cli(argv=None) -> int:
    args = parser().parse_args(argv)
    if not args.session:
        print("stopall: no session id; pass --session or run inside Claude Code", file=sys.stderr)
        return 2
    try:
        cfg = config_from(args)
        procs.select([], cfg)  # compiles every keep regex
        [re.compile(s.match) for s in cfg.services]
    except (KeyError, TypeError, AttributeError, re.error, yaml.YAMLError) as e:
        print(f"stopall: services: or keep: in workspace.yaml is malformed: {e!r}", file=sys.stderr)
        return 2
    plan = plan_for(cfg)
    if args.dry_run:
        report(table_rows(plan, {}, True), plan.notes, args.json, 0)
        return 0
    outcome = execute(plan, args.grace)
    after = plan_for(cfg)
    code = 1 if unfinished(after) else 0
    rows = table_rows(plan, outcome, False)
    rows += [{"pid": r.pid, "what": r.what, "source": r.source, "outcome": "left"}
             for r in after.targets if r.pid not in outcome]
    report(rows, plan.notes + after.notes, args.json, code)
    return code

