# Read, list and write files under the crew's roots, in place of crewai_tools' file tools, which are
# confined to the process's working directory and list a tree with no depth or size limit.
import os
from pathlib import Path

from crewai.tools import BaseTool

from developercrew.tools.run import ROOT, Refused, guarded
from developercrew.tools.workspace import clone_root

SKIP = {".git", "node_modules", ".venv", "target", "dist", "build", "__pycache__", ".next", ".gradle"}
SECRET_NAMES = (".env", ".npmrc", ".netrc", "id_rsa", "id_ed25519")
ENTRIES = 400
LINES = 2000


def roots() -> list[Path]:
    """The clone root from $DEVELOPERCREW_CLONE_ROOT or ~/src, the crew repository, and each path in DEVELOPER_ROOTS
    (separated by the platform's path separator), where main.py puts the working directory and its clone root."""
    extra = [p for p in os.environ.get("DEVELOPER_ROOTS", "").split(os.pathsep) if p]
    found = [clone_root(), ROOT, *map(Path, extra)]
    return [Path(os.path.realpath(p)) for p in found]


def within(path: str, must_exist: bool = True) -> Path:
    if not path or not os.path.isabs(os.path.expanduser(path)):
        raise Refused("give an absolute path")
    real = Path(os.path.realpath(os.path.expanduser(path)))
    if not any(real == r or r in real.parents for r in roots()):
        raise Refused(f"{path} is outside the crew's roots: {', '.join(map(str, roots()))}")
    if must_exist and not real.exists():
        raise Refused(f"{path} does not exist")
    return real


def secret(path: Path) -> bool:
    return path.name.startswith(SECRET_NAMES) or path.suffix in (".pem", ".key") or "TOKEN" in path.name


class ListDirectoryTool(BaseTool):
    name: str = "list_directory"
    description: str = (
        "List a directory under the crew's roots. Arguments: directory (absolute), depth (1 to 4, "
        f"default 2). Skips {', '.join(sorted(SKIP))} and stops at {ENTRIES} entries.")

    def _run(self, directory: str, depth: int = 2) -> str:
        def call():
            base = within(directory)
            if not base.is_dir():
                raise Refused(f"{directory} is not a directory")
            lines, skipped = [], set()
            for here, dirs, files in os.walk(base):
                level = len(Path(here).relative_to(base).parts)
                skipped.update(d for d in dirs if d in SKIP)
                kept = sorted(d for d in dirs if d not in SKIP)
                dirs[:] = kept if level + 1 < max(1, min(depth, 4)) else []
                rel = Path(here).relative_to(base)
                lines += [f"{rel / d}/" for d in kept] + [str(rel / f) for f in sorted(files)]
                if len(lines) >= ENTRIES:
                    return "\n".join(lines[:ENTRIES]) + f"\n[stopped at {ENTRIES} entries; list a subdirectory]"
            note = f"\n[not listed: {', '.join(sorted(skipped))}]" if skipped else ""
            return "\n".join(lines) + note
        return guarded(call)


class ReadFileTool(BaseTool):
    name: str = "read_file"
    description: str = (
        "Read a text file under the crew's roots. Arguments: path (absolute), start_line (default 1), "
        f"line_count (default 400, at most {LINES}). Refuses binary files and secret files.")

    def _run(self, path: str, start_line: int = 1, line_count: int = 400) -> str:
        def call():
            file = within(path)
            if not file.is_file() or secret(file):
                raise Refused(f"{path} is not a readable text file here")
            with open(file, "rb") as f:
                if b"\0" in f.read(8192):
                    raise Refused(f"{path} is binary")
            text = file.read_text(errors="replace").splitlines()
            first = max(1, start_line)
            shown = text[first - 1:first - 1 + max(1, min(line_count, LINES))]
            more = len(text) - (first - 1 + len(shown))
            return "\n".join(shown) + (f"\n[{more} more lines; read from line {first + len(shown)}]" if more > 0 else "")
        return guarded(call)


class WriteFileTool(BaseTool):
    name: str = "write_file"
    description: str = (
        "Write a text file under the crew's roots, creating its directory. Arguments: path (absolute), "
        "content. Refuses anything inside a .git directory and secret files.")

    def _run(self, path: str, content: str) -> str:
        def call():
            file = within(path, must_exist=False)
            if ".git" in file.parts or secret(file):
                raise Refused(f"{path} is not written by this tool")
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(content)
            return f"wrote {file} ({len(content.encode())} bytes)"
        return guarded(call)
