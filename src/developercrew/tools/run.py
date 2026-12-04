# The one way these tools start a process: an argument list, never a shell string, with the output's
# tail and the exit code returned to the agent. A refusal is returned as text, so the agent reads why.
import os
import re
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TAIL = 8000
HEAD = 1500
KEPT = 6000
# Per-package result lines a tail cuts from a long run: go's ok, FAIL, --- FAIL and -json package
# results, cargo's test result, Maven's Tests run and node:test's summary.
RESULT = re.compile(r"^(ok|FAIL)\s|^\s*--- FAIL|\"Action\":\"(pass|fail)\",\"Package\":\"[^\"]*\",\"Elapsed\"|"
                    r"^test result:|Tests run:|^# (tests|pass|fail|skipped) \d|\b(passed|failed)\b.*\d")
PER_TEST = re.compile(r"^\s*--- (PASS|FAIL|SKIP):|\"Action\":\"(pass|fail|skip)\",\"Package\":\"[^\"]*\",\"Test\"")
TIMEOUT = 1800


class Refused(Exception):
    pass


def run(argv: list[str], cwd: str | Path | None = None, env: dict | None = None) -> str:
    if not argv or not all(isinstance(a, str) for a in argv):
        raise Refused("the command must be a non-empty list of strings")
    if cwd is not None and not Path(cwd).is_dir():
        raise Refused(f"{cwd} is not a directory")
    try:
        done = subprocess.run(argv, cwd=cwd, env={**os.environ, **(env or {})}, capture_output=True,
                              text=True, timeout=TIMEOUT, stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        return f"not run: {argv[0]} is not installed here"
    except PermissionError:  # a missing tool behind an unreadable PATH entry lands here, as staticcheck did
        return f"not run: {argv[0]} is not installed here or not executable"
    except subprocess.TimeoutExpired:
        return f"not run to completion: {argv[0]} passed {TIMEOUT}s"
    return f"exit {done.returncode}\n{clip((done.stdout + done.stderr).strip())}"


def clip(out: str) -> str:
    """The output's head and tail, with the result lines from the cut middle and a count of go's
    per-test lines over the whole output, so a long verbose run keeps its counts."""
    if len(out) <= HEAD + TAIL:
        return out
    head, middle, tail = out[:HEAD], out[HEAD:-TAIL], out[-TAIL:]
    kept, size = [], 0
    for line in middle.splitlines():
        if RESULT.search(line) and size + len(line) < KEPT:
            kept.append(line)
            size += len(line) + 1
    counts = Counter((m.group(1) or m.group(2)).upper() for line in out.splitlines() if (m := PER_TEST.search(line)))
    summary = ", ".join(f"--- {k}: {n}" for k, n in sorted(counts.items()))
    return "\n".join([head, f"[... {len(middle)} characters cut; their result lines follow]", *kept,
                      *([f"[per-test lines in the whole output: {summary}]"] if summary else []), "[...]", tail])


def guarded(call) -> str:
    try:
        return call()
    except Refused as why:
        return f"refused: {why}"
