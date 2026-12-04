# Hooks holding the roles to .claude/roles.json and the workspace's `roles:` in any permission mode: `pre`
# (PreToolUse) and `stop` (SubagentStop). Runs on every Bash call, so yaml is imported only for a `roles:`.
import json
import re
import shlex
import sys
from pathlib import Path

from crewkit.guard import denial, deny, in_workspace, rule_matches

ROLES = Path(__file__).resolve().parents[3] / ".claude" / "roles.json"
GATE = "uv run --project <crew> developer gates all --profile <language> --dir <worktree> --base <base>"
# A word that runs the rest of its command, with the short options that take a value; and the shell's keywords.
WRAPPERS = {"env": "uCP", "nohup": "", "time": "", "timeout": "sk", "command": "", "xargs": "IPnLdEsaJ"}
KEYWORDS = {"!", "{", "if", "then", "elif", "else", "do", "while", "until"}
GIT_VALUED = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
HEREDOC = re.compile(r"<<(-?)[ \t]*(?:'([^'\n]*)'|\"([^\"\n]*)\"|\\?([^\s;&|<>()'\"]+))")


def flatten(text: str, i: int = 0, close: str = "") -> tuple:
    """(flat, bodies, end): text from i to the unquoted `close`, with comments and heredoc bodies dropped and each
    command substitution, $(...) or `...`, replaced by `$_` and its own flattened body added to bodies."""
    out, bodies, quote, heredocs, depth = [], [], "", [], 0
    while i < len(text):
        c = text[i]
        if c == "\\" and quote != "'":
            out.append(text[i:i + 2])
            i += 2
            continue
        if quote != "'" and (c == "`" or text.startswith("$(", i)):
            inner, more, end = substitution(text, i)
            bodies += [inner, *more]
            out.append("$_")
            i = end + 1
            continue
        if c in "'\"" and quote in ("", c):
            quote = "" if quote else c
        elif quote:
            pass
        elif close and c in "()":
            if c == ")" and not depth:
                return "".join(out), bodies, i
            depth += 1 if c == "(" else -1
        elif c == "#" and (not out or out[-1][-1] in " \t\n;&|()"):
            i = text.find("\n", i) if "\n" in text[i:] else len(text)
            continue
        elif (m := HEREDOC.match(text, i)) and not text.startswith("<<<", i):
            heredocs.append((next(w for w in m.groups()[1:] if w is not None), m[1] == "-"))
            out.append(text[i:m.end()])
            i = m.end()
            continue
        elif c == "\n" and heredocs:
            i, heredocs = past_bodies(text, i, heredocs), []
        out.append(c)
        i += 1
    return "".join(out), bodies, i


def substitution(text: str, i: int) -> tuple:
    """(body, nested bodies, end) of the $(...) or `...` that opens at i."""
    if text[i] == "`":
        end = next((j for j in range(i + 1, len(text)) if text[j] == "`" and text[j - 1] != "\\"), len(text))
        return (*flatten(text[i + 1:end])[:2], end)
    return flatten(text, i + 2, ")")


def past_bodies(text: str, i: int, heredocs: list) -> int:
    """From the newline at i, the index past the heredoc bodies opened on its line: each runs to its word alone
    on a line, or to the end."""
    for word, tabs in heredocs:
        while i < len(text):
            j = text.find("\n", i + 1) % (len(text) + 1)
            line, i = text[i + 1:j], j
            if (line.lstrip("\t") if tabs else line) == word:
                break
    return i


def commands(text: str, depth: int = 0) -> list:
    """Each simple command in a Bash line as the shell runs it: split on its operators outside quotes, comments
    and heredoc bodies left out, command substitutions run as their own commands, wrappers, `sh -c` and git's
    global options peeled off, and each output redirect as its own `> <target>`. A line it can't read is
    returned whole, as crewkit would split it."""
    try:
        flat, bodies, _ = flatten(text)
        lex = shlex.shlex(flat.replace("\\\n", " "), posix=True, punctuation_chars="();<>|&\n")
        lex.whitespace, lex.whitespace_split, lex.commenters = " \t\r", True, ""
        tokens = list(lex)
    except (ValueError, RecursionError):
        return [text]
    out = [c for body in bodies for c in commands(body, depth + 1)] if depth < 8 else []
    words, target = [], False
    for t in tokens + [";"]:
        op = t != "" and set(t) <= set("();<>|&\n")
        if target and not op:
            out += [f"> {t}"] if target == ">" else []
            target = False
        elif op and ("<" in t or ">" in t) and "(" not in t:
            words = words[:-1] if words and words[-1].isdigit() else words
            target = ">" if ">" in t else "<"
        elif op:
            out += simple(words, depth) if words else []
            words, target = [], False
        else:
            words.append(t)
    return out


def simple(words: list, depth: int) -> list:
    """One simple command as matching text, or the commands it runs; a word's spaces and operators become \0."""
    words = [f for w in words for f in (["-" + c for c in w[1:]] if re.fullmatch(r"-[A-Za-z]{2,}", w) else [w])]
    while words:
        while words and re.match(r"[A-Za-z_]\w*=", words[0]):
            words = words[1:]
        if not words:
            return []
        m = re.fullmatch(r"\$\{?([A-Za-z]\w*)_BIN\}?", words[0])
        name, rest = m[1].lower() if m else words[0].rsplit("/", 1)[-1], words[1:]
        if name in ("sh", "bash", "zsh") and "-c" in rest:
            script = rest[rest.index("-c") + 1:]
            return commands(script[0], depth + 1) if script and depth < 8 else []
        if name == "doppler" and rest[:1] == ["run"]:
            if "--" not in rest:
                break
            rest = rest[rest.index("--") + 1:]
        elif name == "git":
            while rest and rest[0].startswith("-") and rest[0] != "--":
                rest = rest[2:] if rest[0] in GIT_VALUED else rest[1:]
            words = ["git", *rest]
            break
        elif name in WRAPPERS and not (name == "command" and rest[:1] in (["-v"], ["-V"])):
            while rest and rest[0].startswith("-") and rest[0] != "-":
                rest = rest[2:] if len(rest[0]) == 2 and rest[0][1] in WRAPPERS[name] else rest[1:]
            rest = rest[1:] if name == "timeout" else rest
        elif name not in KEYWORDS:
            break
        words = rest
    return [" ".join([name, *(re.sub(r"[\s;&|()<>`]", "\0", w) for w in words[1:])])] if words else []


def records(cwd: str, policy: dict) -> list:
    """(marker, settings) for each record at or above cwd, nearest first. A record is a folder holding one of
    roles.json's `layouts` (layout.yaml's, current first): agents/state/workspace.yaml or state.md, else
    agents/developer/workspace.yaml or state.md, so the guard binds a checkout in either until every one has moved.
    The marker is whichever of the two is there."""
    found = []
    for d in [Path(cwd or "."), *Path(cwd or ".").parents]:
        for lay in policy["layouts"]:
            if held := next((lay[k] for k in ("settings", "state") if (d / lay[k]).is_file()), None):
                found.append((held, d / lay["settings"]))
                break
    return found


def overrides(cwd: str, policy: dict) -> dict:
    """The `roles:` section of the nearest workspace.yaml above cwd, or {}, with `never` and `subagents.never`
    joined from every workspace above it, so a checkout's rules also bind a worktree that carries a record."""
    found = []
    for _, settings in records(cwd, policy):
        text, roles = settings.read_text() if settings.is_file() else "", {}
        if re.search(r"^roles:", text, re.M):
            import yaml

            try:
                roles = (yaml.safe_load(text) or {}).get("roles") or {}
            except yaml.YAMLError:  # a half-edited file fails open, as the backstop does
                pass
        found.append(roles)
    if not found:
        return {}
    sub = [r for f in found for r in (f.get("subagents") or {}).get("never") or []]
    return found[0] | {"never": [r for f in found for r in f.get("never") or []], "subagents": {"never": sub}}


def adjusted(policy: dict, roles: dict) -> dict:
    """The policy with a workspace's grants, revokes and extra never-rules applied: a grant lifts the capability's
    rules from the role's deny map and adds its tools, and a revoke the reverse. A role key is a role as tools.yaml
    names it (engineer covers every engineer-<language>), or "*" for every role."""
    def named(key, agent):
        return [c for k in (agent["role"], "*") for c in ((roles.get(key) or {}).get(k) or [])]

    caps, agents = policy["capabilities"], {}
    for name, agent in policy["agents"].items():
        granted, revoked = set(named("grant", agent)), set(named("revoke", agent))
        deny = {r: c for r, c in agent["deny"].items() if c not in granted}
        deny |= {r: c for c in revoked for r in caps.get(c, {}).get("rules", [])}
        held = [c for c, cap in caps.items() if (agent["role"] in cap["roles"] or c in granted) and c not in revoked]
        agents[name] = agent | {"deny": deny, "tools": list(dict.fromkeys(t for c in held for t in caps[c]["tools"]))}
    return policy | {"agents": agents, "never": policy["never"] + list(roles.get("never") or [])}


def allowed(roles: dict, policy: dict) -> set:
    """The guarded acts a workspace's `roles: allow:` lifts: the `acts` of each entry that records the owner's
    `words` and a `date`. An entry without both lifts nothing."""
    entries = roles.get("allow") if isinstance(roles.get("allow"), list) else []
    return {a for e in entries if isinstance(e, dict) and e.get("words") and e.get("date")
            for a in e.get("acts") or [] if a in policy.get("guarded", {})}


def guarded(event: dict, policy: dict, lifted: set, bound: bool) -> str | None:
    """The reason to deny a guarded act, or None: it binds where the never-list does, and a lift reaches only the
    Lead, the main session, never a subagent."""
    tool, command = event.get("tool_name", ""), (event.get("tool_input") or {}).get("command", "")
    lead = not event.get("agent_id") and event.get("agent_type") not in policy["agents"]
    for act, spec in (policy.get("guarded") or {}).items():
        rule = next((r for r in spec["rules"] if rule_matches(r, tool, command)), None)
        if not rule or not bound or (lead and act in lifted):
            continue
        if not lead:
            return (f"`{rule}` is the guarded act `{act}` (tools.yaml): {spec['description']} Only the Lead does it, "
                    f"where the workspace allows it; report what you would do.")
        return (f"`{rule}` is the guarded act `{act}` (tools.yaml): {spec['description']} This workspace does not "
                f"allow it. On the owner's word, add to `roles:` in state/workspace.yaml: "
                f"`allow: [{{acts: [{act}], words: \"<the owner's words>\", date: <YYYY-MM-DD>}}]`.")
    return None


def pre(event: dict, policy: dict) -> str | None:
    """The reason to deny this call, or None. `subagents.never` binds only a call made inside a subagent."""
    raw = event  # crewkit's background check reads the call as written: Monitor, `timeout` and `nohup` intact
    if event.get("tool_name") == "Monitor":  # its command runs in the Bash shell
        event = event | {"tool_name": "Bash"}
    lifted = set()
    if roles := overrides(event.get("cwd", ""), policy):
        policy, lifted = adjusted(policy, roles), allowed(roles, policy)
        if event.get("agent_id"):
            policy = policy | {"never": policy["never"] + roles["subagents"]["never"]}
    tool = event.get("tool_name", "")
    if tool == "Bash":
        command = "\n".join(commands((event.get("tool_input") or {}).get("command") or ""))
        event = event | {"tool_input": {"command": command}}
    else:  # a bare `mcp__<server>` rule names every tool of that server, as settings.json reads it
        policy = policy | {"never": policy["never"] + [tool for r in policy["never"] if tool.startswith(f"{r}__")]}
    if event.get("agent_id") and tool == "Bash":
        command = event["tool_input"]["command"]
        if rule := next((r for r in policy.get("subagents_never") or [] if rule_matches(r, tool, command)), None):
            return f"`{rule}` is on the crew's subagent never-list (tools.yaml); only the Lead does it, on the owner's word."
    marker = next(iter(records(event.get("cwd", ""), policy)), (policy["layouts"][0]["state"],))[0]
    bound = event.get("agent_type") in policy["agents"] or in_workspace(event.get("cwd", ""), marker)
    if reason := guarded(event, policy, lifted, bound):
        return reason
    return denial(event, policy, marker, "tools.yaml, or the workspace's roles:", raw=raw)


def tool_calls(transcript: str) -> tuple:
    """(name, input, is_error) for each tool call in a subagent's transcript, in order, and its last text."""
    uses, errors, text = [], {}, ""
    for line in Path(transcript).read_text().splitlines():
        entry = json.loads(line)
        if entry.get("type") not in ("assistant", "user"):
            continue
        content = (entry.get("message") or {}).get("content")
        for part in content if isinstance(content, list) else []:
            if part.get("type") == "text" and entry["type"] == "assistant":
                text = part.get("text") or ""
            elif part.get("type") == "tool_use":
                uses.append((part.get("id"), part.get("name"), part.get("input") or {}))
            elif part.get("type") == "tool_result":
                errors[part.get("tool_use_id")] = bool(part.get("is_error"))
    return [(name, given, errors.get(i)) for i, name, given in uses], text


def in_record(path: str, policy: dict) -> bool:
    """Whether a path is inside a workspace, in either layout: under a folder named for it whose working directory
    holds that layout's state file, so a project's own agents/ code is not taken for the record."""
    return any(str(d).endswith(f"/{lay['workspace']}") and (Path(str(d)[: -len(lay["workspace"])]) / lay["state"]).is_file()
               for lay in policy["layouts"] for d in Path(path).parents)


def edits_code(name: str, given: dict, policy: dict) -> bool:
    path = str(given.get("file_path") or given.get("notebook_path") or "")
    return name in ("Edit", "Write", "NotebookEdit") and not path.endswith(".md") and not in_record(path, policy)


def stop(event: dict, policy: dict) -> str | None:
    """The reason to send the subagent back, or None."""
    agent = policy["agents"].get(event.get("agent_type") or "")
    if not agent or not agent["gated"] or event.get("stop_hook_active") or not event.get("agent_transcript_path"):
        return None
    gate = overrides(event.get("cwd", ""), policy).get("gate") or {}
    command, hold = gate.get("command") or "developer gates", gate.get("hold")
    calls, text = tool_calls(event["agent_transcript_path"])
    if hold and hold in text:
        return None
    last_edit = last_pass = -1
    for n, (name, given, failed) in enumerate(calls):
        if edits_code(name, given, policy):
            last_edit = n
        elif name == "Bash" and command in given.get("command", "") and failed is False:
            last_pass = n
    if last_edit > last_pass:
        run = f"`{command}`" if gate.get("command") else f"`{GATE}` on your worktree"
        held = f" If this workspace holds the gate for now, end your report with `{hold}`." if hold else ""
        return (f"You edited code after the last passing gate run. Run {run}, fix what it finds, and report its "
                f"result; a change is not done until it passes.{held}")
    return None


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        event, policy = json.load(sys.stdin), json.loads(ROLES.read_text())
    except (OSError, ValueError):
        return 0  # a backstop fails open; the rules in knowledge/ still bind
    if argv[:1] == ["pre"]:
        reason = pre(event, policy)
        if reason:
            print(deny(reason))
    elif argv[:1] == ["stop"]:
        reason = stop(event, policy)
        if reason:
            print(json.dumps({"decision": "block", "reason": reason}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
