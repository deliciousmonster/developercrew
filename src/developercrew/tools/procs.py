"""The process table `developer stopall` reads, and which of its rows a stop may signal.

Selection is a pure function of the table, so tests inject one. A process is this session's when its
environment carries CLAUDE_CODE_SESSION_ID equal to the session's id; Claude Code sets it in every
shell its Bash tool starts, and a process keeps it after its parent dies.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import re
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

MARKER = "CLAUDE_CODE_SESSION_ID"
ROOT_VAR = "CLAUDE_PID"
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
# The Bash tool runs `<shell> -c 'source <home>/.claude/shell-snapshots/snapshot-...; eval ...; pwd -P >| <tmp>/claude-<id>-cwd'`.
BASH_TOOL = re.compile(r"/shell-snapshots/snapshot-|\bpwd -P >\| \S*claude-[\w-]+-cwd\b")
# A shared compiler cache server serves every session's builds; stopping it fails a peer's compile mid-flight.
DEFAULT_KEEP = (r"^\S*/sccache$",)


@dataclass(frozen=True)
class Proc:
    pid: int
    ppid: int
    uid: int
    command: str
    argv: tuple = ()
    env: dict | None = None  # None when unreadable: unknown, so never a reason to signal
    zombie: bool = False
    pgid: int | None = None
    started: float | None = None  # epoch seconds, to the second ps reports

    @property
    def marker(self) -> str | None:
        return None if self.env is None else self.env.get(MARKER)


@dataclass(frozen=True)
class Service:
    name: str
    match: str
    stop: tuple = ()
    cidfiles: str = ""
    containers: tuple = ()


@dataclass(frozen=True)
class Config:
    session: str
    self_pid: int
    claude_pid: int | None = None
    self_pgid: int | None = None  # stopall's process group: the pipeline it runs in, e.g. `stopall | tail`
    uid: int = field(default_factory=os.getuid)
    services: tuple = ()
    keep: tuple = ()
    all_sessions: bool = False


@dataclass(frozen=True)
class Row:
    pid: int
    what: str
    source: str  # session, service:<name>
    verdict: str  # target, another session's, env unreadable, keep


def is_bash_tool_shell(proc: Proc) -> bool:
    """A shell Claude Code's Bash tool started: a known shell run with -c over the tool's snapshot or cwd file."""
    argv = proc.argv or tuple(proc.command.split(" ", 2))
    return (len(argv) >= 3 and os.path.basename(argv[0]).lstrip("-") in SHELLS and "-c" in argv[1:-1]
            and bool(BASH_TOOL.search(proc.command)))


def chain(table: dict, pid: int) -> list[int]:
    """pid, its parent, and so on up to the first pid the table lacks or pid 1."""
    out, seen = [], set()
    while pid in table and pid not in seen and pid > 1:
        out.append(pid)
        seen.add(pid)
        pid = table[pid].ppid
    return out


def protected(table: dict, cfg: Config, roots: set) -> set:
    """pid 0 and 1, every Claude root and its ancestors, stopall and its ancestors, descendants and process group,
    and everything under the Bash-tool shell running it (`timeout stopall | tail` puts the reader in another group)."""
    own = chain(table, cfg.self_pid)
    keep = {0, 1, *own}
    if cfg.self_pgid and cfg.self_pgid > 1:
        keep.update(pid for pid, p in table.items() if p.pgid == cfg.self_pgid)
    shell = next((pid for pid in own if is_bash_tool_shell(table[pid])), None)
    if shell is not None:
        keep.update(p for p in table if shell in chain(table, p))
    for root in roots:
        keep.update([root, *chain(table, root)])
    keep.update(p for p in table if cfg.self_pid in chain(table, p))
    return keep


def owner(table: dict, proc: Proc, roots: set, session: str) -> str | None:
    """Under a Claude root the tree decides: "ours" through a Bash-tool shell, "infra" through any other child (an
    MCP server, an LSP). An orphan is "ours" only when its readable env carries the marker; else None."""
    if proc.marker not in (None, session):
        return None  # another session's, even when it runs under one of ours
    up = chain(table, proc.pid)
    for i, pid in enumerate(up[1:], 1):
        if pid in roots:
            return "ours" if is_bash_tool_shell(table[up[i - 1]]) else "infra"
    return "ours" if proc.marker == session else None


def _service(proc: Proc, services) -> Service | None:
    return next((s for s in services if re.search(s.match, proc.command)), None)


def classify(proc: Proc, cfg: Config, table: dict, roots: set) -> Row | None:
    """The row for one process not already protected, or None when stopall has no business with it."""
    own, service = owner(table, proc, roots, cfg.session), _service(proc, cfg.services)
    if own == "infra" or not (own or service):
        return None
    if not service:
        return Row(proc.pid, proc.command, "session", "target")
    source = f"service:{service.name}"
    if own == "ours":
        return Row(proc.pid, proc.command, source, "target")
    if proc.env is None:
        return Row(proc.pid, proc.command, source, "env unreadable")
    if proc.marker is not None and not cfg.all_sessions:
        return Row(proc.pid, proc.command, source, "another session's")
    return Row(proc.pid, proc.command, source, "target")


def roots_of(table: dict, cfg: Config) -> set:
    """The session's Claude Code processes: cfg.claude_pid, and each CLAUDE_PID a marked process names and descends from."""
    roots = {cfg.claude_pid} if cfg.claude_pid else set()
    for p in table.values():
        named = (p.env or {}).get(ROOT_VAR, "") if p.marker == cfg.session else ""
        if named.isdigit() and int(named) in chain(table, p.pid)[1:]:
            roots.add(int(named))
    return roots


def select(procs, cfg: Config) -> list[Row]:
    """Every row of the table stopall acts on or reports, in table order."""
    table = {p.pid: p for p in procs if not p.zombie}
    roots = roots_of(table, cfg)
    guard = protected(table, cfg, roots)
    keep = [re.compile(k) for k in (*DEFAULT_KEEP, *cfg.keep)]
    kept = {pid for pid, p in table.items() if any(k.search(p.command) for k in keep)}
    rows = []
    for proc in table.values():
        if proc.uid != cfg.uid or proc.pid in guard:
            continue
        row = classify(proc, cfg, table, roots)
        if row and kept.intersection(chain(table, proc.pid)):  # a kept process's workers are kept with it
            row = Row(row.pid, row.what, row.source, "keep")
        if row:
            rows.append(row)
    return rows


DOCKER_FLAGS = {"-d", "--detach", "-i", "--interactive", "-t", "--tty", "--rm", "--init", "--privileged",
                "-P", "--publish-all", "--read-only", "-q", "--quiet", "--no-healthcheck", "--oom-kill-disable",
                "--help"}


def docker_run(argv) -> dict | None:
    """The --cidfile and --name of a `docker run` client's argv, or None when it is not one."""
    argv = list(argv)
    if not argv or os.path.basename(argv[0]) != "docker":
        return None
    rest = argv[1:]
    rest = rest[1:] if rest[:1] == ["container"] else rest
    if rest[:1] != ["run"]:
        return None
    found, it = {}, iter(rest[1:])
    for tok in it:
        if not tok.startswith("-") or tok == "--":
            break  # the image: what follows is the container's own command
        flag, eq, value = tok.partition("=")
        bool_cluster = re.fullmatch(r"-[ditPq]+", tok)
        if not eq and tok not in DOCKER_FLAGS and not bool_cluster:
            value = next(it, "")
        if flag in ("--cidfile", "--name"):
            found[flag[2:]] = value
    return found


def _darwin_procargs(pid: int):
    """argv and env from sysctl KERN_PROCARGS2, or (None, None) when the kernel refuses."""
    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    mib = (ctypes.c_int * 3)(1, 49, pid)  # CTL_KERN, KERN_PROCARGS2
    size = ctypes.c_size_t(1 << 18)
    buf = ctypes.create_string_buffer(size.value)
    if libc.sysctl(mib, 3, buf, ctypes.byref(size), None, 0) != 0:
        return None, None
    raw = buf.raw[: size.value]
    argc = int.from_bytes(raw[:4], sys.byteorder)
    parts = raw[4:].split(b"\0")
    i = 1
    while i < len(parts) and parts[i] == b"":
        i += 1  # padding after the exec path
    words = [p.decode(errors="replace") for p in parts[i:]]
    argv, env_words = words[:argc], words[argc:]
    env_words = env_words[: env_words.index("")] if "" in env_words else env_words
    env = dict(w.split("=", 1) for w in env_words if "=" in w)
    return tuple(argv), env or None  # macOS hides the env of its own platform binaries (/bin/zsh, /bin/sleep)


def _linux_procargs(pid: int):
    try:
        argv = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
        env = Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
    except OSError:
        return None, None
    words = [w.decode(errors="replace") for w in env if b"=" in w]
    return tuple(a.decode(errors="replace") for a in argv if a), dict(w.split("=", 1) for w in words)


def procargs(pid: int):
    """(argv, env) of one process, or (None, None) when they cannot be read."""
    return _darwin_procargs(pid) if sys.platform == "darwin" else _linux_procargs(pid)


def elapsed(etime: str) -> int | None:
    """Seconds from ps's etime, [[dd-]hh:]mm:ss, or None when ps printed none."""
    days, _, clock = etime.rpartition("-")
    parts = clock.split(":")
    if not all(x.isdigit() for x in parts) or not days.isdigit() and days:
        return None
    secs = 0
    for x in parts:
        secs = secs * 60 + int(x)
    return secs + int(days or 0) * 86400


def scan() -> list[Proc]:
    """Every process: ps for the table, the kernel for argv and env of the caller's own."""
    out = subprocess.run(["ps", "-A", "-ww", "-o", "pid=,ppid=,pgid=,uid=,stat=,etime=,command="],
                         capture_output=True, text=True, check=True).stdout
    me, now, procs = os.getuid(), time.time(), []
    for line in out.splitlines():
        bits = line.split(None, 6)
        if len(bits) < 6:
            continue
        pid, ppid, pgid, uid, stat = int(bits[0]), int(bits[1]), int(bits[2]), int(bits[3]), bits[4]
        age, command = elapsed(bits[5]), bits[6] if len(bits) > 6 else ""
        argv, env = procargs(pid) if uid == me else (None, None)
        procs.append(Proc(pid, ppid, uid, command, argv or tuple(_split(command)), env, stat.startswith("Z"), pgid,
                          None if age is None else now - age))
    return procs


def _split(command: str) -> list[str]:
    try:
        return shlex.split(command)
    except ValueError:
        return command.split()
