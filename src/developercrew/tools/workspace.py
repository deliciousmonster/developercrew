# Where a /developer run works and what it acts as: the working directory, its workspace agents/, the target (the
# folder itself, or a GitHub repository cloned beside it) with its record, and the account it acts as.
import json
import os
import re
import subprocess
from dataclasses import replace
from pathlib import Path

import click
import yaml
from crewkit import migrate, workspace
from crewkit.migrate import Layout

from developercrew.tools import layout

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "templates/workspace"
DIR, PATHS, MAP, LEGACY = layout.ROOT, layout.PATHS, layout.MAP, layout.LEGACY
# An agents/developer/ record (the older layout) is lifted into agents/ by `migrate`; any other is gathered there.
# With state/state.md in place and no agents/developer/ left, a rerun stops: the record is already lifted.
LAYOUT = Layout(DIR, LEGACY["root"], TEMPLATE, moves=LEGACY["moves"], history=LEGACY["history"], archive=str(PATHS["archive"]),
                marker=str(PATHS["state"]), sdlc=True, sdlc_sources=layout.SDLC["sources"])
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
    """Whether a path is a workspace or in one: an agents/ that holds its state file, so code named agents/ is not."""
    p = Path(path).expanduser().resolve()
    return any(str(d).endswith(f"/{DIR}") and (d / PATHS["state"]).is_file() for d in [p, *p.parents])


def resolve(words: list[str], cwd: Path | None = None, home: Path | None = None, dry: bool = False, init: bool = False) -> dict:
    cwd, home = cwd or Path.cwd(), home or Path.home()
    workdir, repo = cwd, None
    for word in words:
        kind, value = parse(word, cwd)
        if repo or (kind == "path" and workdir != cwd):
            raise NotATarget(f"{word}: a call names at most one path, then at most one repository")
        workdir, repo = (value, None) if kind == "path" else (workdir, value)
    workdir = workspace.workdir_of(workspace.workdir_of(workdir, [DIR], str(PATHS["state"])), [LEGACY["root"]], "state.md")
    ws = workdir / DIR
    legacy = workdir / LEGACY["root"] if (workdir / LEGACY["root"] / "state.md").is_file() else None
    exists = (ws / PATHS["state"]).is_file()
    created = workspace.init(workdir, ws, TEMPLATE, sdlc=True) if init and not exists and not legacy else None
    if created:
        from crewkit import rebuild
        rebuild.apply(ws, spec())
    root = clone_root(ws, home)
    target = clone(*repo, root, dry) if repo else {"kind": "workdir", "dir": workdir, "folder": None, "pull": {"ran": False, "note": "dry run"} if dry else pull(workdir)}
    target["record"] = ws / PATHS["targets"] / target["folder"] if repo else ws
    return {"workdir": workdir, "ws": ws, "clone_root": root, "exists": exists or bool(created), "legacy": legacy, "created": created,
            "found": [] if exists or created else workspace.find_records(workdir, DIR),
            "vcs": workspace.policy(workdir, ws / PATHS["settings"].parent), "account": account(workdir), "target": target}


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


@cli.command("init")
@click.argument("folder", type=click.Path(exists=True, file_okay=False, path_type=Path), default=".")
def init_cmd(folder):
    """Copy templates/workspace/ and the SDLC deliverables into a new <folder>/agents/; an existing one is left as
    it is but for its AGENTS.md map, and gets the deliverables only from `migrate --sdlc`."""
    top = _git(folder, "rev-parse", "--show-toplevel")
    if top[0] and Path(top[1]).resolve() != folder.resolve():
        raise click.ClickException(f"{folder} is not the top of its checkout ({top[1]} is)")
    ws = folder.resolve() / DIR
    if (ws / PATHS["state"]).is_file():
        refreshed = layout.write_map(ws)
        click.echo(f"init: {ws}: already in place; " + ("map refreshed" if refreshed else "nothing changed")
                   + "; `developer workspace migrate --sdlc` adopts the SDLC")
        return
    written = workspace.init(folder.resolve(), ws, TEMPLATE, sdlc=True)
    from crewkit import rebuild
    rebuild.apply(ws, spec())  # the map and state/build.yaml, as a rebuild makes them
    click.echo(f"init: {ws}: wrote {len(written)} files; nothing committed")


def project_of(folder: Path) -> Path:
    """The project folder migrate works on: folder itself, or the one above it when folder is its workspace."""
    d = folder.resolve()
    found = layout.record(d)
    top = found[0] if found else d.parent if d.name == DIR and (d / PATHS["map"]).is_file() else d
    if d in (top, top / DIR):
        return top
    if top / DIR in d.parents:
        raise click.UsageError(f"{folder} is neither a project nor its workspace: it is inside {top / DIR}; "
                               f"pass {top} or {top / DIR}")  # click exits 2
    return d  # below a project but outside its workspace: a project of its own


@cli.command("migrate")
@click.argument("folder", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("--from", "sources", multiple=True, help="<dir>[=<into>], a record kept elsewhere; repeatable.")
@click.option("--apply", "do", is_flag=True, help="Carry the plan out; without it, only print it.")
@click.option("--sdlc", "sdlc", is_flag=True, help="Also scaffold the SDLC deliverables the workspace lacks.")
def migrate_cmd(folder, sources, do, sdlc):
    """Gather a folder's agent files into its workspace, or lift an agents/developer/ record into agents/ (git mv
    for what is tracked; refused, with each collision listed, before anything moves). Commits nothing. With --sdlc,
    also the SDLC deliverables the workspace lacks, and each legacy plan named as a draft source."""
    planned = migrate.plan(project_of(folder), replace(LAYOUT, sdlc=sdlc), list(sources))
    click.echo(migrate.summary(planned))
    if do:
        try:
            done = migrate.apply(planned)
        except migrate.Refused as e:
            raise click.ClickException(str(e)) from None
        layout.write_map(planned["ws"])
        click.echo(f"applied {len(done)} steps; nothing committed")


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


def record_of(where: str | None) -> Path:
    """The record a path names: the folder's agents/, the record itself, or the record holding a path inside it."""
    p = Path(where or ".").expanduser().resolve()
    if (p / DIR).is_dir() and p.name != DIR:
        return p / DIR
    for d in (p, *p.parents):
        if d.name == DIR and (d / PATHS["state"]).is_file():
            return d
    return p


def _rebuild_command(name: str):
    @cli.command(name, context_settings={"ignore_unknown_options": True, "allow_extra_args": True,
                                         "help_option_names": []}, add_help_option=False,
                 help=f"crewkit's `workspace {name}` over this crew's record (`{name} --help` for its options).")
    @click.argument("args", nargs=-1, type=click.UNPROCESSED)
    def run(args):
        from crewkit import rebuild
        raise SystemExit(rebuild.main([name, *args], spec(), record_of))


from crewkit.rebuild import COMMANDS as _REBUILD  # noqa: E402

for _name in _REBUILD:
    if _name not in cli.commands:  # the crew's own resolve and init stay its own; upgrade and the rest are crewkit's
        _rebuild_command(_name)
