# Tools that run on this machine and reach nothing outside it: git, the profile's commands, the
# crew's scripts, each bounded as its config/tools.yaml binding says.
import re
import shlex
import sys
from functools import lru_cache
from pathlib import Path

from crewai.tools import BaseTool

from developercrew.tools.files import within
from developercrew.tools.run import ROOT, Refused, guarded, run

DEVELOPER = [str(Path(sys.executable).with_name("developer"))]  # the venv's own console script
GATES = ["all", "comments", "lengths", "duplication", "deps", "placement", "fails-on-base", "test-layers"]
SECRET = re.compile(r"(token|secret|passw|api[_-]?key)\w*=|^(sk-|ghp_|github_pat_|npm_)", re.I)
BOX = [("df",), ("du", "-sh"), ("ps",), ("lsof", "-iTCP"), ("uname",), ("sw_vers",), ("date", "-u")]
SHELLS = {"sh", "bash", "zsh", "env", "eval", "exec", "xargs", "sudo", "if", "for", "while", "test", "["}
VERSION = {"version", "--version", "-version", "-V", "-vV"}
SUBCOMMAND = re.compile(r"[a-z][a-zA-Z0-9:-]*")  # gradle tasks are camelCase: testClasses
# A program keyed on itself alone (staticcheck ./...) is allowed with path arguments, except one that runs a script.
INTERPRETERS = {"node", "python", "python3", "ruby", "perl", "deno", "bun", "java", "php"}
# Outbound or account acts, refused wherever they appear in argv; the Lead performs them once asked.
OUTBOUND = {"publish", "unpublish", "deploy", "login", "logout", "adduser", "push", "upload", "yank", "owner", "dist-tag"}


def no_secrets(argv: list[str]) -> None:
    if any(SECRET.search(a) for a in argv):
        raise Refused("an argument looks like a secret; secrets are read from their file where used, never passed")


# The one kind of option taken before the subcommand: the author a command carries, as
# knowledge/target-harness.md says to pass it where worktrees share a config.
AUTHOR = re.compile(r"(user\.name|user\.email|commit\.gpgsign|tag\.gpgsign)=[^\n]*")


def without_author(args: list[str]) -> list[str]:
    while len(args) >= 2 and args[0] == "-c" and AUTHOR.fullmatch(args[1]):
        args = args[2:]
    return args


def git_refusal(args: list[str]) -> str | None:
    args = without_author(args)
    if not args or args[0].startswith("-"):
        return ("start with the subcommand; the directory is the tool's own argument, and the only options taken "
                "before it are -c user.name=, user.email=, commit.gpgsign= and tag.gpgsign=")
    sub, rest = args[0], args[1:]
    if sub in ("push", "send-email", "request-pull"):
        return f"git {sub} is an outbound act; the Lead performs it once the owner asks"
    if sub == "add" and any(a in ("-A", "--all", ".") for a in rest):
        return "git add takes named paths, not -A, --all or ."
    if sub == "commit" and any(a == "--all" or re.fullmatch(r"-[a-zA-Z]*a[a-zA-Z]*", a) for a in rest):
        return "git commit -a is refused; add the named paths first"
    if sub == "config" and not any(a in ("--get", "--get-all", "--list", "-l") for a in rest):
        return "git config is read-only here (--get, --get-all or --list)"
    return None


class GitLocalTool(BaseTool):
    name: str = "git_local"
    description: str = (
        "Run git in a directory from an argument list, never a shell string. Arguments: directory, args "
        "(e.g. [\"status\", \"--short\"]); only -c user.name=, user.email=, commit.gpgsign= or tag.gpgsign= may "
        "come before the subcommand. Refuses push, add -A/--all/., commit -a and git config writes; "
        "commit, rebase and tag run with TZ=UTC.")

    def _run(self, directory: str, args: list[str]) -> str:
        def call():
            why = git_refusal(args)
            if why:
                raise Refused(why)
            no_secrets(args)
            env = {"TZ": "UTC"} if without_author(args)[0] in ("commit", "rebase", "tag") else None
            return run(["git", "-C", str(within(directory)), *args], env=env)
        return guarded(call)


def prefix(tokens: list[str]) -> tuple:
    """A command's key: its program, a +toolchain as +*, and its subcommand, the first word shaped
    like one, or the first flag when none is: `./mvnw -B -ntp verify` keys as (./mvnw, verify)."""
    while tokens and re.fullmatch(r"[A-Z_][A-Z0-9_]*=.*", tokens[0]):
        tokens = tokens[1:]
    if not tokens:
        return ()
    rest = tokens[1:]
    chain = ("+*",) if rest and rest[0].startswith("+") else ()
    rest = rest[len(chain):]
    word = next((t for t in rest if SUBCOMMAND.fullmatch(t)), None)
    flag = next((t for t in rest if t.startswith("-") and t != "--"), None)
    return (tokens[0], *chain, *([word] if word else [flag] if flag else []))


@lru_cache
def profile_commands(profile: str) -> frozenset:
    if not re.fullmatch(r"[a-z][a-z-]*", profile):
        raise Refused(f"{profile} is not a profile name")
    path = ROOT / "knowledge/languages" / f"{profile}.md"
    if not path.is_file():
        raise Refused(f"no language profile {profile}")
    text = path.read_text()
    section = re.search(r"^## Commands\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    keys = set()
    for block in re.findall(r"```(?:sh|bash|shell)?\n(.*?)```", section.group(1) if section else "", re.S):
        for line in block.splitlines():
            line = re.sub(r"\s+#\s.*$", "", line).strip()
            if not line or line.startswith("#"):
                continue
            keys.add(command_key(line))
            keys.update(command_key(inner) for inner in re.findall(r"\$\(([^$()]+)", line))
    for cmd in re.findall(r"^\s+(?:outdated|audit): (.+)$", text.split("\n---", 1)[0], re.M):
        keys.add(command_key(cmd))
    return frozenset(k for k in keys if k and k[0] not in SHELLS and (len(k) > 1 or k[0] not in INTERPRETERS))


def command_key(line: str) -> tuple:
    try:
        return prefix(shlex.split(line))
    except ValueError:
        return ()


def profile_allows(profile: str, argv: list[str]) -> bool:
    if argv[0] == "uname" and any(a.startswith("-") and set(a) & set("an") for a in argv[1:]):
        return False  # -a and -n print the hostname, which can carry the owner's name into a record
    if any(tuple(argv[:len(b)]) == b or (b[0] == "lsof" and argv[:1] == ["lsof"] and argv[1:2] and argv[1].startswith("-iTCP")) for b in BOX):
        return True
    if not profile or argv[0] in SHELLS or OUTBOUND & {part for a in argv for part in a.split(":")}:
        return False
    if argv[0] == "npx" and argv[1:3] != ["--no", "--"]:
        return False  # plain npx fetches a missing binary from the registry
    known = profile_commands(profile)
    if len(argv) == 2 and argv[1] in VERSION and any(k[0] == argv[0] for k in known):
        return True
    return prefix(argv) in known


class ProfileCommandTool(BaseTool):
    name: str = "profile_command"
    description: str = (
        "Run one command the language profile names, from an argument list in a directory. Arguments: "
        "profile (rust, go, python, typescript-node, jvm, frontend or wasm-components; empty for the box "
        "checks), directory, argv (e.g. [\"cargo\", \"nextest\", \"run\", \"--workspace\"]). The program and its "
        "subcommand must appear in the profile's Commands section; df, du -sh, ps, lsof -iTCP, uname, sw_vers and date -u run under "
        "any profile. No environment overrides and no secret in argv. Returns the exit code and the output's tail.")

    def _run(self, profile: str, directory: str, argv: list[str]) -> str:
        def call():
            if not argv:
                raise Refused("argv is empty")
            no_secrets(argv)
            if not profile_allows(profile, argv):
                raise Refused(f"{' '.join(prefix(argv))} is not a command the {profile or 'box-check'} profile names")
            return run(argv, cwd=within(directory))
        return guarded(call)


class QualityGatesTool(BaseTool):
    name: str = "quality_gates"
    description: str = (
        "Run developer gates. Arguments: gate (all, comments, lengths, duplication, deps, "
        "placement, fails-on-base or test-layers), args (the rest, e.g. [\"--profile\", \"rust\", \"--dir\", "
        "\"<checkout>\", \"--base\", \"origin/main\"]). Returns its findings and exit code.")

    def _run(self, gate: str, args: list[str]) -> str:
        def call():
            if gate not in GATES:
                raise Refused(f"{gate} is not a gate; one of {', '.join(GATES)}")
            return run([*DEVELOPER, "gates", gate, *args])
        return guarded(call)


class SecondOpinionTool(BaseTool):
    name: str = "second_opinion"
    description: str = (
        "Review a design or branch on a second model provider with developer second-opinion. "
        "Arguments: args (its flags). Exit 0 ran, 1 the provider failed, 2 usage, 3 no key file (it did "
        "not run), 4 inputs blocked. The key is read from its file by the script, never passed here.")

    def _run(self, args: list[str]) -> str:
        def call():
            no_secrets(args)
            return run([*DEVELOPER, "second-opinion", *args])
        return guarded(call)


class CodeCatalogTool(BaseTool):
    name: str = "code_catalog"
    description: str = (
        "Build or search the catalog of files, symbols and clone clusters with developer catalog. "
        "Arguments: action (build or find), args (build: --profile, --dir, "
        "--base, --out; find: --catalog <catalog.json> and the terms).")

    def _run(self, action: str, args: list[str]) -> str:
        def call():
            if action not in ("build", "find"):
                raise Refused("action is build or find")
            return run([*DEVELOPER, "catalog", action, *args])
        return guarded(call)
