import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from developercrew.render.agents import load, roles_file
from developercrew.tools import guard

POLICY = json.loads(roles_file(load()))


def pre(agent, command, cwd="/nowhere", tool="Bash"):
    return guard.pre({"agent_type": agent, "tool_name": tool, "tool_input": {"command": command}, "cwd": cwd}, POLICY)


class Pre(unittest.TestCase):
    def test_a_role_cannot_run_a_capability_it_does_not_hold(self):
        self.assertIn("github-write", pre("developer-engineer-rust", "gh issue create -t x"))
        self.assertIn("lane-push", pre("developer-engineer-rust", "git push origin lane"))
        self.assertIn("lane-push", pre("developer-reviewer", "cd /x && gh pr create --fill"))
        self.assertIn("pr-text", pre("developer-engineer-rust", "gh pr edit 3 --body x"))
        self.assertIn("remote-host", pre("developer-janitor", "GIT_SSH=1 ssh box uptime"))
        self.assertIsNone(pre("developer-devops", "ssh box uptime"))
        self.assertIn("holds no capability that binds", pre("developer-engineer-go", "", tool="mcp__claude_ai_Gmail__create_draft"))
        self.assertIn("does not run in parallel", pre("developer-reviewer", "", tool="Agent"))
        self.assertIsNone(pre("developer-correspondent", "", tool="mcp__claude_ai_Gmail__create_draft"))

    def test_gh_api_reads_pass_and_its_writes_need_github_write(self):
        self.assertIsNone(pre("developer-reviewer", "gh api repos/o/r/commits/dev"))
        self.assertIsNone(pre("developer-reviewer", "gh api repos/o/r/pulls/3/files --paginate"))
        self.assertIn("github-write", pre("developer-reviewer", "gh api -X POST repos/o/r/issues"))
        self.assertIn("github-write", pre("developer-engineer-rust", "gh api repos/o/r/issues -f title=x"))

    def test_reads_and_builds_pass(self):
        for command in ("git status", "gh pr view 12", "cargo test -p core", "git -C /x log --oneline"):
            self.assertIsNone(pre("developer-engineer-rust", command), command)

    def test_the_never_list_binds_every_agent_in_a_workspace_and_no_one_outside(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "agents/state").mkdir(parents=True)
            (Path(tmp) / "agents/state/workspace.yaml").write_text("vcs: {kind: none}\n")
            inside = str(Path(tmp) / "src")
            self.assertIn("never-list", pre("general-purpose", "git stash", cwd=inside))
            self.assertIn("never-list", pre(None, "git add -A", cwd=inside))
            self.assertIsNone(pre("general-purpose", "git stash", cwd="/nowhere"))
        self.assertIn("never-list", pre("developer-engineer-rust", "git add ."))

    def test_a_workspace_grants_revokes_and_adds_never_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "agents/state"
            ws.mkdir(parents=True)
            (ws / "state.md").write_text("# state\n")
            inside = str(Path(tmp) / "src")
            self.assertIn("lane-push", pre("developer-engineer-rust", "git push origin lane", cwd=inside))
            (ws / "workspace.yaml").write_text('roles:\n  grant: {engineer: [lane-push]}\n'
                                               '  revoke: {"*": [remote-host]}\n  never: ["Bash(ssh *)"]\n')
            self.assertIsNone(pre("developer-engineer-rust", "git push origin lane", cwd=inside))
            self.assertIn("lane-push", pre("developer-reviewer", "git push origin lane", cwd=inside))
            self.assertIn("never-list", pre("general-purpose", "ssh box uptime", cwd=inside))
            self.assertIn("remote-host", pre("developer-devops", "scp f box:", cwd=inside))
            self.assertIsNone(pre("developer-devops", "scp f box:"))
            self.assertIsNone(pre("general-purpose", "ssh box uptime"))
            self.assertIsNone(pre("developer-devops", "ls", cwd=inside), "a revoke keeps tools other capabilities bind")

    def test_a_grant_adds_its_capability_tools_and_a_revoke_drops_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            inside = record(Path(tmp), 'roles:\n  grant: {engineer: [gmail-draft]}\n  revoke: {reviewer: [web-read]}\n')
            draft = "mcp__claude_ai_Gmail__create_draft"
            self.assertIn("holds no capability", pre("developer-engineer-go", "", tool=draft))
            self.assertIsNone(pre("developer-engineer-go", "", cwd=inside, tool=draft))
            self.assertIsNone(pre("developer-reviewer", "", tool="WebSearch"))
            self.assertIn("holds no capability", pre("developer-reviewer", "", cwd=inside, tool="WebSearch"))

    def test_a_record_binds_the_never_list_and_its_roles(self):
        """A record at agents/, found by its workspace.yaml or its state.md, binds the crew's never-list and a never
        form only its roles: holds."""
        roles = 'roles:\n  never: ["Bash(acme start *)"]\n'
        state, settings = "agents/state/state.md", "agents/state/workspace.yaml"
        for files in ({settings: roles}, {state: "# state\n", settings: roles}):
            with self.subTest(files=sorted(files)), tempfile.TemporaryDirectory() as tmp:
                d = Path(tmp).resolve()
                for rel, text in files.items():
                    (d / rel).parent.mkdir(parents=True, exist_ok=True)
                    (d / rel).write_text(text)
                for cwd in (d, d / "src", d / Path(settings).parent, d / "agents"):
                    self.assertIn("`Bash(git stash)` is on the crew's never-list", pre(None, "git stash", cwd=str(cwd)) or "")
                    self.assertIn("`Bash(acme start *)` is on the crew's never-list",
                                  pre(None, "acme start --dir x", cwd=str(cwd)) or "", "a never form only roles: holds")
                self.assertIsNone(pre(None, "acme start --dir x", cwd="/nowhere"))
                self.assertIsNone(pre(None, "git stash", cwd="/nowhere"))

    def test_the_rendered_policy_names_every_rendered_agent(self):
        agents = {p.stem for p in (guard.ROLES.parent / "agents").glob("*.md")}
        self.assertEqual(set(POLICY["agents"]), agents)


CHROME = "mcp__claude-in-chrome__"


class Browser(unittest.TestCase):
    """The guard refused tabs_context_mcp to the Tester on 2026-12-10, so a live-site check fell back to the Lead."""

    def workspace(self, browser):
        cwd = Path(self.enterContext(tempfile.TemporaryDirectory()))
        state = cwd / "agents" / "state"
        state.mkdir(parents=True)
        (state / "workspace.yaml").write_text(f"browser:\n  agent: {browser}\n" if browser else "vcs:\n  kind: none\n")
        return str(cwd)

    def test_the_tester_reads_a_page_and_cannot_fill_a_form(self):
        cwd = self.workspace("claude-in-chrome")
        for tool in ("tabs_context_mcp", "navigate", "get_page_text", "computer", "tabs_close_mcp"):
            self.assertIsNone(pre("developer-tester", "", cwd=cwd, tool=CHROME + tool), tool)
        for tool in ("form_input", "file_upload", "upload_image"):
            self.assertIn("holds no capability that binds", pre("developer-tester", "", cwd=cwd, tool=CHROME + tool) or "", tool)
        self.assertIn("holds no capability that binds", pre("developer-engineer-go", "", cwd=cwd, tool=CHROME + "navigate") or "")

    def test_browser_tools_need_the_workspaces_browser_record(self):
        for browser in (None, "none"):
            reason = pre("developer-tester", "", cwd=self.workspace(browser), tool=CHROME + "navigate") or ""
            self.assertIn("needs `browser: agent: claude-in-chrome`", reason, browser)

    def test_tools_yaml_carries_the_specs_browser_capabilities(self):
        import yaml

        root = Path(__file__).resolve().parents[1]
        spec = yaml.safe_load((root / "crew.spec.yaml").read_text())["config"]["tools"]["capabilities"]
        made = yaml.safe_load((root / "src/developercrew/config/tools.yaml").read_text())["capabilities"]
        for name in ("browser-read", "browser-act"):
            self.assertIn(name, spec)
            self.assertEqual(made.get(name), spec[name], name)
        self.assertIn("tester", spec["browser-read"]["roles"])
        self.assertNotIn("tester", spec["browser-act"]["roles"])
        self.assertFalse(spec["browser-read"]["outbound"])
        self.assertTrue(spec["browser-act"]["outbound"])


def record(d: Path, text: str = "") -> str:
    (d / "agents/state").mkdir(parents=True, exist_ok=True)
    (d / "agents/state/state.md").write_text("# state\n")
    (d / "agents/state/workspace.yaml").write_text(text)
    return str(d)


def sub(cwd, command="", tool="Bash", agent="general-purpose"):
    """A call made inside a subagent."""
    return guard.pre({"agent_type": agent, "agent_id": "a1", "tool_name": tool, "tool_input": {"command": command},
                      "cwd": cwd}, POLICY)


# One form each never rule of tools.yaml exists to deny, as an agent would type it.
NEVER_FORMS = {
    "Bash(git add -A *)": "git add -A", "Bash(git add --all *)": "git add --all -v", "Bash(git add .)": "git add .",
    "Bash(git add . *)": "git add . x", "Bash(git commit -a *)": "git commit -a -m x",
    "Bash(git add * -A *)": "git add src -A",
    "Bash(git add * --all *)": "git add -v --all", "Bash(git add -- .)": "git add -- .",
    "Bash(git commit * -a *)": "git commit -m x -a", "Bash(git commit --all *)": "git commit --all -m x",
    "Bash(git commit * --all *)": "git commit -q --all", "Bash(git stash)": "git stash",
    "Bash(git stash -*)": "git stash -u", "Bash(git stash push *)": "git stash push -m x",
    "Bash(git stash save *)": "git stash save x", "Bash(git stash pop *)": "git stash pop",
    "Bash(git stash apply *)": "git stash apply stash@{0}", "Bash(git stash drop *)": "git stash drop",
    "Bash(git stash clear *)": "git stash clear", "Bash(git stash branch *)": "git stash branch b",
    "Bash(git stash store *)": "git stash store -m x abc", "Bash(git checkout * -- *)": "git checkout origin/dev -- Cargo.lock",
    "Bash(git checkout -- .)": "git checkout -- .", "Bash(git checkout .)": "git checkout .",
    "Bash(git push upstream *)": "git push upstream HEAD:main",
}

# One form each guarded act of tools.yaml exists to deny, by its id.
GUARDED_FORMS = {
    "repo-create": "gh repo create o/r --public", "repo-fork": "gh repo fork o/r", "image-push": "docker push img",
    "registry-login": "docker login -u x", "pr-review": "gh pr review 3 --approve",
}


# The eight rules for forms the guard peels (`git -C <dir>`, `-am`), each as typed with the rule that denies it in a
# workspace. Claude Code peels neither, so the deny list in .claude/settings.json carries all eight (Settings below).
PEELED_FORMS = {
    "Bash(git commit -am *)": ("git commit -am x", "Bash(git commit -a *)"),
    "Bash(git -C * add -A *)": ("git -C /w add -A", "Bash(git add -A *)"),
    "Bash(git -C * add --all *)": ("git -C /w add --all", "Bash(git add --all *)"),
    "Bash(git -C * add .)": ("git -C /w add .", "Bash(git add .)"),
    "Bash(git -C * commit -a *)": ("git -C /w commit -a", "Bash(git commit -a *)"),
    "Bash(git -C * stash *)": ("git -C /w stash push x", "Bash(git stash push *)"),
    "Bash(git -C * checkout * -- *)": ("git -C /w checkout HEAD -- a.rs", "Bash(git checkout * -- *)"),
    "Bash(git -C * push upstream *)": ("git -C /w push upstream x", "Bash(git push upstream *)"),
}


SETTINGS = json.loads((Path(__file__).resolve().parents[1] / ".claude/settings.json").read_text())


class Settings(unittest.TestCase):
    """A session opened in the crew's own clone has no workspace, so the guard does not bind the Lead or a general-purpose
    subagent there and the deny list in the clone's .claude/settings.json is the only barrier. Claude Code matches a
    rule against the command as typed: it does not peel `-C <dir>` and does not split `-am`."""

    TYPED = {
        "git commit -am x": "Bash(git commit -am *)",
        "git -C D add --all .": "Bash(git -C * add --all *)",
        "git -C D add -A .": "Bash(git -C * add -A *)",
        "git -C D add .": "Bash(git -C * add .)",
        "git -C D commit -a -m x": "Bash(git -C * commit -a *)",
        "git -C D stash push -m x": "Bash(git -C * stash *)",
        "git -C D checkout HEAD -- f.txt": "Bash(git -C * checkout * -- *)",
        "git -C D push upstream x": "Bash(git -C * push upstream *)",
    }

    @staticmethod
    def matches(rule, command):
        inner = rule[len("Bash("):-1]
        return re.fullmatch(".*".join(map(re.escape, inner.split("*"))), command) is not None

    def test_the_rendered_deny_list_carries_each_peeled_form(self):
        deny = SETTINGS["permissions"]["deny"]
        for rule in PEELED_FORMS:
            self.assertIn(rule, deny)
        self.assertEqual(set(self.TYPED.values()), set(PEELED_FORMS), "a peeled rule without a typed form")

    def test_the_deny_list_matches_each_form_as_typed(self):
        deny = SETTINGS["permissions"]["deny"]
        for command, rule in self.TYPED.items():
            self.assertIn(rule, deny, command)
            self.assertTrue(self.matches(rule, command), command)
            self.assertTrue(any(self.matches(r, command) for r in deny if r.startswith("Bash(")), command)

    def test_the_deny_list_is_the_never_list(self):
        self.assertTrue(set(POLICY["never"]) <= set(SETTINGS["permissions"]["deny"]),
                        set(POLICY["never"]) - set(SETTINGS["permissions"]["deny"]))

    def test_the_deny_list_also_holds_every_guarded_act_since_the_clone_has_no_workspace_to_lift_one(self):
        rules = {r for act in POLICY["guarded"].values() for r in act["rules"]}
        self.assertEqual(rules & set(POLICY["never"]), set(), "a guarded act left on the hard never-list")
        self.assertTrue(rules <= set(SETTINGS["permissions"]["deny"]), rules - set(SETTINGS["permissions"]["deny"]))


class Seatbelt(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "repo"
        self.ws = record(self.root, 'roles:\n  never: ["Bash(git push *:main *)", "Bash(acme start *)", "mcp__acme"]\n'
                                    '  subagents:\n    never: ["Bash(git push *--force*)"]\n')
        self.wt = record(self.root / ".claude/worktrees/lane", "account:\n  github: someone\n")

    def test_every_never_rule_denies_its_form_in_every_wrapper(self):
        bash = {r for r in POLICY["never"] if r.startswith("Bash(")}
        self.assertEqual(set(NEVER_FORMS) | set(PEELED_FORMS), bash, "a never rule without a form, or a stale form")
        for tool in set(POLICY["never"]) - bash:
            self.assertIn("never-list", sub(self.wt, tool=tool), tool)
        for rule, form in NEVER_FORMS.items():
            for typed in (form, f"cd /w && {form} 2>&1 | tail -3", f"bash -c '{form}'", f"env -u X {form}",
                          re.sub(r"^git ", "git -c a=b ", form),
                          f"out=\"$({form})\"", f"for f in a; do {form}; done"):
                self.assertIn("never-list", sub(self.wt, typed) or "", typed)

    def test_the_guard_denies_each_peeled_form_by_the_rule_beside_it(self):
        self.assertEqual(len(PEELED_FORMS), 8)
        for rule, (form, fires) in PEELED_FORMS.items():
            self.assertIn(rule, POLICY["never"])
            self.assertIn(fires, POLICY["never"], rule)
            for typed in (form, f"cd /w && {form} 2>&1 | tail -3", f"bash -c '{form}'", f"env -u X {form}"):
                for denied in (sub(self.wt, typed), pre(None, typed, cwd=self.wt)):
                    self.assertIn(f"`{fires}` is on the crew's never-list", denied or "", typed)

    def test_a_checkout_block_binds_a_worktree_that_carries_its_own_record(self):
        for cwd in (self.ws, self.wt):
            self.assertIn("never-list", pre(None, "git push origin HEAD:main", cwd=cwd))
        self.assertIsNone(pre(None, "git push origin HEAD:main", cwd="/nowhere"))

    def test_subagent_rules_bind_only_inside_a_subagent(self):
        self.assertIsNone(pre(None, "git push --force-with-lease origin lane/x", cwd=self.wt))
        self.assertIn("never-list", sub(self.wt, "git push --force-with-lease origin lane/x"))

    def test_only_the_lead_records_an_sdlc_approval(self):
        approve = "uv run --project /crew developer sdlc approve requirements --words 'yes, build it'"
        for typed in (approve, f"cd /w && {approve}", f"bash -c \"{approve}\"", "crewkit sdlc --ws . approve design --words ok",
                      "python -m crewkit.sdlc approve design --words ok", ".venv/bin/python -I -m crewkit.sdlc --ws . approve G2 --words ok",
                      "uv run python -m crewkit.sdlc approve CR-001 --words ok"):
            for cwd in (self.wt, "/nowhere"):
                self.assertIn("subagent never-list", sub(cwd, typed) or "", (typed, cwd))
                self.assertIn("subagent never-list", sub(cwd, typed, agent="developer-scout") or "", (typed, cwd))
            self.assertIn("sdlc-approve", pre("developer-engineer-rust", typed, cwd=self.wt))
            self.assertIsNone(pre(None, typed, cwd=self.wt), "the Lead, the main session, runs it")
        self.assertIsNone(sub(self.wt, "uv run --project /crew developer sdlc status"))
        self.assertIsNone(sub(self.wt, "python -m crewkit.sdlc status"))
        self.assertEqual(POLICY["subagents_never"][:4], ["Bash(* sdlc approve*)", "Bash(* sdlc * approve*)",
                                                         "Bash(* crewkit.sdlc approve*)", "Bash(* crewkit.sdlc * approve*)"])


    def test_a_bare_mcp_rule_names_its_whole_server(self):
        self.assertIn("never-list", sub(self.ws, tool="mcp__acme__query"))
        self.assertIsNone(sub(self.ws, tool="mcp__acme-docs__read"))

    def test_a_workspace_yaml_that_does_not_parse_fails_open_to_the_crew_rules(self):
        broken = record(Path(self.tmp.name) / "other", "roles:\n  never: [\n")
        self.assertIsNone(sub(broken, "acme start"))
        self.assertIn("never-list", sub(broken, "git stash"))

    def test_monitor_runs_its_command_through_the_bash_rules(self):
        self.assertIn("never-list", sub(self.wt, "git stash", tool="Monitor"))
        self.assertIsNone(sub(self.wt, "tail -f /tmp/x.log | grep --line-buffered ERROR", tool="Monitor"))

    def test_a_heredoc_marker_in_quotes_or_a_comment_hides_no_later_line(self):
        for denied in ('git commit -m "document the <<EOF form"\ngit stash', "echo 'a << b'\ngit stash",
                       "python3 -c 'print(1 << n)'\ngit stash", "# use <<EOF here\ngit stash"):
            self.assertIn("never-list", sub(self.wt, denied), denied)
        for passed in ("cat > notes.md <<'EOF'\ngit stash\nEOF", "cat <<-EOF > n.md\n\tgit add -A\n\tEOF\nls",
                       "git commit -m \"$(cat <<'EOF'\nfix: never git add -A; git stash\nEOF\n)\""):
            self.assertIsNone(sub(self.wt, passed), passed)

    def test_an_unquoted_substitution_keeps_the_rest_of_its_command(self):
        for denied in ("git checkout $(git rev-parse HEAD) -- a.rs", "git push origin $(git rev-parse HEAD):main",
                       "git push origin `git rev-parse HEAD`:main"):
            self.assertIn("never-list", sub(self.ws, denied), denied)
        self.assertIsNone(sub(self.ws, "git push origin $(git rev-parse --abbrev-ref HEAD)"))

    def test_quotes_nested_in_a_quoted_substitution_stay_inside_it(self):
        for passed in ('x="$(echo "a; git stash")"', 'n="$(git stash list | grep -c "a; b")"'):
            self.assertIsNone(sub(self.wt, passed), passed)
        self.assertIn("never-list", sub(self.wt, 'x="$(git stash push -m "a b")"'))

    def test_rules_see_the_command_the_shell_runs_not_the_text_it_quotes(self):
        for denied in ("bash -c 'git push origin HEAD:main'", "/usr/bin/git -C /w -c a=b push origin HEAD:main",
                       "out=\"$(acme start -f 2>&1)\"", "env -i timeout 9 \"$ACME_BIN\" start"):
            self.assertIn("never-list", sub(self.ws, denied), denied)
        for passed in ("git commit -m 'never git stash; git add -A'", "grep -n 'acme start' docs", "git stash list",
                       "git -C /w stash show -p", "git checkout -b lane/x", "git add -p src", "git commit --amend",
                       "gh pr comment 1 --body 'git checkout HEAD -- x'", "command -v acme", "echo $# ${#x} # git stash"):
            self.assertIsNone(sub(self.ws, passed), passed)

    def test_commands_splits_on_operators_outside_quotes_only(self):
        self.assertEqual(guard.commands("a 'b; c' && d | e > f"), ["a b\0\0c", "d", "> f", "e"])
        self.assertEqual(guard.commands("echo 'unbalanced"), ["echo 'unbalanced"])


ALLOW = 'roles:\n  allow:\n    - {acts: [%s], words: "yes, make the public repo", date: 2026-11-21}\n'


class Guarded(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_tools_yaml_gives_each_guarded_act_an_id_a_description_and_its_rules(self):
        self.assertEqual(set(POLICY["guarded"]), set(GUARDED_FORMS))
        for act, spec in POLICY["guarded"].items():
            self.assertTrue(spec["description"].strip(), act)
            self.assertTrue(any(guard.rule_matches(r, "Bash", GUARDED_FORMS[act]) for r in spec["rules"]), act)

    def test_a_guarded_act_is_denied_by_default_naming_its_id_and_how_to_allow_it(self):
        bare = record(self.root / "bare")
        for act, form in GUARDED_FORMS.items():
            for typed in (form, f"cd /w && {form} 2>&1 | tail -3", f"bash -c '{form}'", f"env -u X {form}"):
                denied = pre(None, typed, cwd=bare) or ""
                self.assertIn(f"guarded act `{act}`", denied, typed)
                self.assertIn(f"allow: [{{acts: [{act}]", denied, typed)
                self.assertIn(f"guarded act `{act}`", sub(bare, typed) or "", typed)
                self.assertIn(f"guarded act `{act}`", pre("developer-engineer-rust", typed) or "", typed)
        self.assertIsNone(pre(None, "gh repo create o/r", cwd="/nowhere"), "the Lead outside a workspace, as the never-list")

    def test_an_allow_lifts_its_act_for_the_lead_alone(self):
        ws = record(self.root / "new", ALLOW % "repo-create")
        self.assertIsNone(pre(None, "gh repo create o/r --public --source .", cwd=ws))
        self.assertIsNone(pre(None, "cd /w && gh repo create o/r --private", cwd=ws))
        self.assertIn("guarded act `repo-create`", sub(ws, "gh repo create o/r --public") or "")
        self.assertIn("Only the Lead", sub(ws, "gh repo create o/r", agent="developer-release-manager") or "")
        self.assertIn("guarded act `repo-create`", pre("developer-devops", "gh repo create o/r", cwd=ws) or "")
        self.assertIn("guarded act `repo-fork`", pre(None, "gh repo fork o/r", cwd=ws) or "", "only the act it names")

    def test_an_allow_without_the_owners_words_and_date_lifts_nothing(self):
        for text in ('roles:\n  allow: [repo-create]\n', 'roles:\n  allow:\n    - {acts: [repo-create], date: 2026-11-21}\n',
                     'roles:\n  allow:\n    - {acts: [repo-create], words: "yes"}\n', 'roles:\n  allow: {acts: [repo-create]}\n'):
            ws = record(Path(tempfile.mkdtemp(dir=self.tmp.name)), text)
            self.assertIn("guarded act `repo-create`", pre(None, "gh repo create o/r", cwd=ws) or "", text)

    def test_no_allow_lifts_a_hard_rule(self):
        acts = ", ".join([*GUARDED_FORMS, "stash", "add-all", "push-upstream", "gmail-send", "sdlc-approve"])
        ws = record(self.root / "all", ALLOW % acts)
        for rule, form in NEVER_FORMS.items():
            self.assertIn(f"`{rule}` is on the crew's never-list", pre(None, form, cwd=ws) or "", form)
        for tool in [r for r in POLICY["never"] if not r.startswith("Bash(")]:
            self.assertIn("never-list", pre(None, "", cwd=ws, tool=tool) or "", tool)
        self.assertIn("subagent never-list", sub(ws, "uv run developer sdlc approve G1 --words ok") or "")
        self.assertIsNone(pre(None, "docker push img", cwd=ws), "the guarded acts it names are lifted")


class Stop(unittest.TestCase):
    def transcript(self, calls, text=""):
        lines = []
        for n, (name, given, failed) in enumerate(calls):
            lines.append({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"t{n}", "name": name, "input": given}]}})
            lines.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{n}", "is_error": failed}]}})
        lines.append({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}})
        f = Path(self.tmp.name) / "agent.jsonl"
        f.write_text("\n".join(json.dumps(l) for l in lines) + "\n")
        return str(f)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def stop(self, agent, calls, active=False, cwd="/nowhere", text=""):
        return guard.stop({"agent_type": agent, "agent_transcript_path": self.transcript(calls, text),
                           "stop_hook_active": active, "cwd": cwd}, POLICY)

    def test_an_edit_after_the_last_passing_gate_is_sent_back(self):
        edit = ("Edit", {"file_path": "/w/src/lib.rs"}, False)
        gate = ("Bash", {"command": "uv run --project /c developer gates all --profile rust --dir /w"}, False)
        failed = (gate[0], gate[1], True)
        self.assertIn("developer gates", self.stop("developer-engineer-rust", [edit]))
        self.assertIn("developer gates", self.stop("developer-engineer-rust", [edit, failed]))
        self.assertIsNone(self.stop("developer-engineer-rust", [edit, gate]))
        self.assertIn("developer gates", self.stop("developer-engineer-rust", [gate, edit]))

    def test_a_workspace_names_its_own_gate_and_a_hold(self):
        ws = Path(self.tmp.name) / "agents/state"
        ws.mkdir(parents=True)
        (ws / "state.md").write_text("# state\n")
        (ws / "workspace.yaml").write_text('roles:\n  gate: {command: "audit verify merge", hold: "HELD FOR GO"}\n')
        edit = ("Edit", {"file_path": "/w/src/lib.rs"}, False)
        audit = ("Bash", {"command": "cd /w && audit verify merge"}, False)
        cwd = str(Path(self.tmp.name) / "src")
        self.assertIn("audit verify merge", self.stop("developer-engineer-rust", [edit], cwd=cwd))
        self.assertIsNone(self.stop("developer-engineer-rust", [edit, audit], cwd=cwd))
        self.assertIsNone(self.stop("developer-engineer-rust", [edit], cwd=cwd, text="Edits done. HELD FOR GO"))
        self.assertIn("developer gates", self.stop("developer-engineer-rust", [edit], text="HELD FOR GO"))

    def test_a_record_edit_is_no_code_edit_and_a_project_agents_folder_is(self):
        ws = Path(self.tmp.name) / "agents/state"
        ws.mkdir(parents=True)
        (ws / "workspace.yaml").write_text("vcs: {kind: none}\n")
        tool = ("Write", {"file_path": f"{self.tmp.name}/agents/tools/status.py"}, False)
        code = ("Edit", {"file_path": f"{self.tmp.name}/src/agents/run.py"}, False)
        self.assertIsNone(self.stop("developer-engineer-rust", [tool]))
        self.assertIn("developer gates", self.stop("developer-engineer-rust", [code]))

    def test_notes_ungated_roles_and_a_second_stop_pass(self):
        note = ("Write", {"file_path": "/w/agents/state/findings.md"}, False)
        edit = ("Edit", {"file_path": "/w/src/lib.rs"}, False)
        self.assertIsNone(self.stop("developer-engineer-rust", [note]))
        self.assertIsNone(self.stop("developer-janitor", [edit]))
        self.assertIsNone(self.stop("general-purpose", [edit]))
        self.assertIsNone(self.stop("developer-engineer-rust", [edit], active=True))


class Background(unittest.TestCase):
    """crewkit's background rule reads the call as the agent wrote it (pre() passes raw=), since commands() peels
    `nohup` and `timeout`, drops `while` and splits `&`, and the rewritten input loses run_in_background."""

    INCIDENT = ("( while true; do echo $(date) >> mem-run2.txt; sleep 20; done ) & echo $! > memloop2.pid; "
                "nohup docker run --rm img sh /src/run2.sh > run2.log 2>&1 &")
    BOUNDED = ("timeout 45m sh -c 'docker run --rm --name r img > run.log 2>&1 & W=$!; "
               "while kill -0 $W; do docker stats --no-stream r; sleep 20; done; wait $W'")

    def call(self, agent, command, tool="Bash", background=True):
        given = {"command": command, "run_in_background": background}
        return guard.pre({"agent_type": agent, "tool_name": tool, "tool_input": given, "cwd": "/nowhere"}, POLICY)

    def test_the_incident_line_is_refused_and_its_bounded_rewrite_passes(self):
        self.assertIn("Refused", self.call("developer-soak-operator", self.INCIDENT) or "")
        self.assertIn("Refused", self.call("developer-soak-operator", "nohup docker run img &", background=False) or "")
        self.assertIn("timeout <duration>", self.call("developer-soak-operator", "cargo test -p core") or "")
        self.assertIsNone(self.call("developer-soak-operator", self.BOUNDED))
        self.assertIsNone(self.call(None, "timeout 2h sh -c 'until [ -e done ] || ! kill -0 41; do sleep 60; done'"))

    def test_the_soak_procedures_call_with_its_docker_stop_passes(self):
        text = (Path(__file__).resolve().parents[1] / "knowledge/procedure-soak.md").read_text()
        shape = re.search(r"`(timeout -k 60s [^`]*timeout 30s docker ps -a --filter name=\^<run>\$)`", text.replace("\n  ", " "))
        self.assertIsNotNone(shape, "procedure-soak.md names the bounded call ending in docker stop")
        command = shape[1].replace("<declared length + 15m>", "135m").replace("<run>", "soak1").replace("...", "img")
        self.assertIn("docker stop soak1", command)
        self.assertIsNone(self.call("developer-soak-operator", command))

    def test_a_monitor_wait_passes_and_taskstop_is_the_leads(self):
        self.assertIsNone(self.call("developer-engineer-rust", "until [ -f done ]; do sleep 5; done", tool="Monitor"))
        self.assertIn("binds `TaskStop`", self.call("developer-engineer-rust", "", tool="TaskStop") or "")
        self.assertIsNone(self.call(None, "", tool="TaskStop"))


class Main(unittest.TestCase):
    def test_it_prints_the_hook_decision_and_fails_open(self):
        event = {"agent_type": "developer-engineer-go", "tool_name": "Bash", "tool_input": {"command": "gh pr edit 3"}}
        with mock.patch("sys.stdin", io.StringIO(json.dumps(event))), mock.patch("sys.stdout", new=io.StringIO()) as out:
            self.assertEqual(guard.main(["pre"]), 0)
        self.assertEqual(json.loads(out.getvalue())["hookSpecificOutput"]["permissionDecision"], "deny")
        with mock.patch("sys.stdin", io.StringIO("not json")), mock.patch("sys.stdout", new=io.StringIO()) as out:
            self.assertEqual(guard.main(["pre"]), 0)
        self.assertEqual(out.getvalue(), "")
