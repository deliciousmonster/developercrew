# Hooks holding the roles to .claude/roles.json and the workspace's `roles:` in any permission mode: `pre`
# (PreToolUse) and `stop` (SubagentStop). crewkit.hook holds the guard every crew shares (the shell reader, the
# workspace's grants and guarded acts, the never-lists); this crew adds the gate it holds an Engineer to.
import sys
from pathlib import Path

from crewkit import hook
from crewkit.guard import rule_matches  # noqa: F401  (the tests match rules through this module)
from crewkit.shell import commands  # noqa: F401
from crewkit.hook import pre  # noqa: F401

ROLES = Path(__file__).resolve().parents[3] / ".claude" / "roles.json"
GATE = "uv run --project <crew> developer gates all --profile <language> --dir <worktree> --base <base>"


def in_record(path: str, policy: dict) -> bool:
    """Whether a path is inside a workspace, in either layout: under a folder named for it whose working directory
    holds that layout's state file, so a project's own agents/ code is not taken for the record."""
    return any(str(d).endswith(f"/{lay['workspace']}") and (Path(str(d)[: -len(lay["workspace"])]) / lay["state"]).is_file()
               for lay in policy["layouts"] for d in Path(path).parents)


def edits_code(name: str, given: dict, policy: dict) -> bool:
    path = str(given.get("file_path") or given.get("notebook_path") or "")
    return name in ("Edit", "Write", "NotebookEdit") and not path.endswith(".md") and not in_record(path, policy)


def stop(event: dict, policy: dict) -> str | None:
    """The reason to send the subagent back, or None: it edited code after its last passing `developer gates`."""
    return hook.gate_stop(event, policy, edits_code, "developer gates", hint=f"`{GATE}` on your worktree")


def main(argv=None) -> int:
    return hook.main(ROLES, argv, stop=stop)


if __name__ == "__main__":
    sys.exit(main())
