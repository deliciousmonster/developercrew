# Where a /developer run works and what it acts as: the working directory, its workspace agents/, the target (the
# folder itself, or a GitHub repository cloned beside it) with its record, and the account it acts as.
import json
import os
import re
import subprocess
from pathlib import Path

import click
import yaml
from crewkit import workspace

from developercrew.tools import layout

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "templates/workspace"
DIR, PATHS, MAP = layout.ROOT, layout.PATHS, layout.MAP
GITHUB = [r"@?([\w.-]+)/([\w.-]+?)(?:\.git)?/?", r"https?://(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?", r"git@github\.com:([\w.-]+)/([\w.-]+?)(?:\.git)?"]
PLACEHOLDER = "DO-NOT-PUSH-upstream-is-read-only"
CLONE_ROOT_ENV, CLONE_ROOT_DEFAULT = "DEVELOPERCREW_CLONE_ROOT", "~/src"


class NotATarget(Exception):
    pass


def skeleton(vcs: str = "git") -> dict[str, str]:
    return workspace.skeleton(TEMPLATE, vcs)


def parse(word: str, cwd: Path) -> tuple[str, object]:
    """('path', dir) or ('github', (org, repo))."""
    if re.match(r"(~|/|\.{1,2}(/|$))", word):
        d = (cwd / Path(word).expanduser()).resolve()
        if not d.is_dir():
            raise NotATarget(f"{word} is not a directory")
        return "path", d
    for pattern in GITHUB:
        if m := re.fullmatch(pattern, word):
            return "github", m.groups()
    raise NotATarget(f"{word} is neither a path (start it with ~, / or ./) nor a GitHub repository")


def _existing(parent: Path, name: str) -> str:
    """A folder already there under another case, so org/ is reused for Org."""
    return next((e.name for e in parent.iterdir() if e.name.lower() == name.lower()), name) if parent.is_dir() else name


def _git(d: Path | None, *args: str) -> tuple[bool, str]:
    done = subprocess.run(["git", *(["-C", str(d)] if d else []), *args], capture_output=True, text=True)
    return done.returncode == 0, (done.stdout + done.stderr).strip()


def pull(d: Path) -> dict:
    """`git pull --ff-only` when the folder has a github.com remote, and nothing else."""
    if not _git(d, "rev-parse", "--is-inside-work-tree")[0]:
        return {"ran": False, "note": "not a git repository"}
    if not re.search(r"github\.com[:/]", _git(d, "config", "--get-regexp", r"^remote\..*\.url$")[1]):
        return {"ran": False, "note": "no github.com remote"}
    ok, out = _git(d, "pull", "--ff-only")
    last = (out.splitlines() or [""])[-1]
    return {"ran": True, "ok": ok, "note": last if ok else f"not pulled, tree left as it was: {last}"}


def clone_root(ws: Path | None = None, home: Path | None = None) -> Path:
    """Where a named repository is cloned: clone_root in the workspace's settings, then $DEVELOPERCREW_CLONE_ROOT,
    then ~/src. A leading ~ is the given home."""
    settings = ws / PATHS["settings"] if ws else None
    data = yaml.safe_load(settings.read_text(encoding="utf-8")) if settings and settings.is_file() else None
    value = (data or {}).get("clone_root") if isinstance(data, dict) else None
    raw = str(value or os.environ.get(CLONE_ROOT_ENV) or CLONE_ROOT_DEFAULT)
    home = home or Path.home()
    return home / raw[2:] if raw == "~" or raw.startswith("~/") else Path(raw).expanduser()


def clone(org: str, repo: str, root: Path, dry: bool) -> dict:
    d = root / _existing(root, org) / _existing(root / _existing(root, org), repo)
    if d.exists() or dry:
        return {"kind": "github", "dir": d, "folder": d.name.lower(), "pull": {"ran": False, "note": "dry run"} if dry else pull(d)}
    url = f"https://github.com/{org}/{repo}.git"
    ok, out = _git(None, "clone", "--origin", "upstream", url, str(d))
    if not ok:
        raise NotATarget(f"clone of {url} failed: {out.splitlines()[-1]}")
    _git(d, "remote", "set-url", "--push", "upstream", PLACEHOLDER)
    return {"kind": "github", "dir": d, "folder": d.name.lower(), "pull": {"ran": False, "note": "just cloned"}}


def account(d: Path) -> dict:
    """What the folder acts as now: the GitHub login gh is authenticated as, or None, and the git author."""
    try:
        token = subprocess.run(["gh", "auth", "token"], cwd=d, capture_output=True, text=True, timeout=10).returncode == 0
        gh = subprocess.run(["gh", "api", "user", "--jq", ".login"], cwd=d, capture_output=True, text=True, timeout=20) if token else None
    except (OSError, subprocess.TimeoutExpired):
        gh = None
    name, email = (out if ok else "" for ok, out in (_git(d, "config", k) for k in ("user.name", "user.email")))
    login = gh.stdout.strip() if gh and gh.returncode == 0 else ""
    return {"github": login or None, "git_author": f"{name} <{email}>" if name or email else None}


def inside(path: Path) -> bool:
    """Whether a path is a workspace or in one: an agents/ that holds its settings file, so code named agents/ is not."""
    p = Path(path).expanduser().resolve()
    return any(str(d).endswith(f"/{DIR}") and (d / PATHS["settings"]).is_file() for d in [p, *p.parents])


def resolve(words: list[str], cwd: Path | None = None, home: Path | None = None, dry: bool = False, init: bool = False) -> dict:
    cwd, home = cwd or Path.cwd(), home or Path.home()
    workdir, repo = cwd, None
    for word in words:
        kind, value = parse(word, cwd)
        if repo or (kind == "path" and workdir != cwd):
            raise NotATarget(f"{word}: a call names at most one path, then at most one repository")
        workdir, repo = (value, None) if kind == "path" else (workdir, value)
    workdir = workspace.workdir_of(workdir, [DIR], str(PATHS["settings"]))
    ws = workdir / DIR
    exists = (ws / PATHS["settings"]).is_file()
    created = workspace.init(workdir, ws, TEMPLATE, sdlc=True) if init and not exists else None
    if created:
        from crewkit import rebuild
        rebuild.apply(ws, spec())
    root = clone_root(ws, home)
    target = clone(*repo, root, dry) if repo else {"kind": "workdir", "dir": workdir, "folder": None, "pull": {"ran": False, "note": "dry run"} if dry else pull(workdir)}
    target["record"] = ws / PATHS["targets"] / target["folder"] if repo else ws
    from crewkit import browser, knowledge

    found = {"workdir": workdir, "ws": ws, "clone_root": root, "exists": exists or bool(created), "created": created,
             "found": [] if exists or created else workspace.find_records(workdir, DIR),
             "vcs": workspace.policy(workdir, ws / PATHS["settings"].parent), "account": account(workdir), "target": target}
    if (known := knowledge.summary(ws, ws / PATHS["knowledge"])) is not None:
        found["knowledge"] = known  # {sources, stale, behind}: the Lead offers `knowledge sync` or the ingest flow
    found["browser"] = browser.summary(ws / PATHS["settings"], "developer")  # {agent, check}: every session
    return found


def _dump(value):
    click.echo(json.dumps(value, indent=2, default=str))


@click.group()
def cli():
    """The working directory's workspace, agents/."""


@cli.command("resolve")
@click.option("--dry", is_flag=True, help="Clone and pull nothing.")
@click.option("--init", is_flag=True, help="Copy the template in when the workspace is missing.")
@click.argument("words", nargs=-1)
def resolve_cmd(dry, init, words):
    """Print where a call with [<path>] [<repo>] works, as JSON; exit 2 when a word is no target."""
    try:
        _dump(resolve(list(words), dry=dry, init=init))
    except (NotATarget, NotADirectoryError) as e:
        raise click.ClickException(str(e)) from None  # click exits 1; the skill treats any failure as "ask"


def acting(ctx, field: str):
    """The onboarding interview's default for the acting account: what the folder's gh and git act as now."""
    return account(Path(ctx.folder).parents[1]).get(field)


def clone_default(ctx) -> str:
    """The onboarding interview's default clone root: the record's own setting, else the environment's, else ~/src."""
    settings = Path(ctx.folder) / "workspace.yaml"
    saved = (yaml.safe_load(settings.read_text()) or {}).get("clone_root") if settings.is_file() else None
    return str(saved or os.environ.get(CLONE_ROOT_ENV) or CLONE_ROOT_DEFAULT)


def spec():
    from crewkit.rebuild import Spec
    return Spec(layout.LAYOUT_FILE, TEMPLATE, "developercrew")


def _word(name: str):
    """One of this crew's own words on crewkit's `workspace` (layout `workspace.commands`): `function(argv, ws_of)`."""
    def run(argv: list[str], ws_of=None) -> int:
        return cli.main(args=[name, *argv], prog_name="developer workspace", standalone_mode=True) or 0
    run.__name__ = f"{name}_command"
    return run


resolve_command = _word("resolve")
