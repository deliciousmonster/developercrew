# AGENTS.md, the task briefs, a target with its own harness, and the hygiene of every file here and every rendered
# file.
import json
import os
import re
import unittest
from pathlib import Path

from click.testing import CliRunner

from developercrew.render import brief, cli, named_knowledge, task_block
from developercrew.render.agents import CONFIG, ROOT, index_file
from test_render import crew, files, kebab, role_of, text_of

NOT_TASKS = {"node_modules", "code_sign_clone"}
SESSION_LINK = re.compile(r"claude\.ai/code/session|(?<!\w)session_(?=[A-Za-z0-9]*\d)[A-Za-z0-9]{12,}", re.I)
RULES = [("an em or en dash", re.compile(f"[{chr(0x2013)}{chr(0x2014)}]"), lambda p: True),
         ("a home-directory path", re.compile(r"/(?:Users|home)/[^/\s)]+|[A-Za-z]:\\Users\\"), lambda p: True),
         ("a session link", SESSION_LINK, lambda p: True),
         ("a hyphen welded to a word", re.compile(r"[A-Za-z0-9)]- [A-Za-z(]"), lambda p: re.search(r"\.(?:md|ya?ml)$", p))]


def tracked():
    for top, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in {".git", "node_modules", ".venv", "__pycache__"}]
        for name in (n for n in names if n != ".git"):
            path = os.path.join(top, name)
            yield os.path.relpath(path, ROOT), Path(path).read_text(errors="replace")


def hits(rules):
    every = [*tracked(), *((f"rendered {p}", t) for p, t in files.items())]
    return [f"{path}:{i}: {rule}" for path, text in every for i, line in enumerate(text.split("\n"), 1)
            for rule, pattern, applies in rules if applies(path) and pattern.search(line)]


class Index(unittest.TestCase):
    def test_every_knowledge_file_says_what_it_holds_and_when_to_load_it(self):
        for name in crew.knowledge:
            self.assertTrue(crew.meta[name]["summary"] and crew.meta[name]["load_when"], name)
            self.assertLess(len(str(crew.meta[name]["summary"])), 200, f"{name}: a summary is one line")

    def test_index_has_one_line_per_file(self):
        index = files["AGENTS.md"]
        self.assertEqual(index, index_file(crew))
        lines = [line for line in index.split("\n") if line.startswith("- `")]
        paths = [re.match(r"- `([^`]+)`", line)[1] for line in lines]
        self.assertEqual(len(set(paths)), len(paths), "no path twice")
        want = [f"knowledge/{n}" for n in os.listdir(ROOT / "knowledge") if n.endswith(".md")]
        want += [f"knowledge/languages/{n}" for n in os.listdir(ROOT / "knowledge/languages")]
        want += [f"<ws>/{d}" for d in ("state/state.md", "state/workspace.yaml", "state/decisions.md", "targets/<target>/AGENTS.md",
                                       "targets/<target>/INTAKE.md")]
        self.assertLessEqual(set(want), set(paths))
        for name in os.listdir(ROOT / CONFIG):
            self.assertTrue({f"{CONFIG}/{name}", f"{CONFIG}/{name}/"} & set(paths), name)
        for line in lines:
            self.assertRegex(line, r": .+ Load: .+\.$")

    def test_an_agent_inlines_rules_voice_and_its_profile_and_lists_the_rest(self):
        inline = crew.crew["inline_knowledge"]
        self.assertEqual(inline, ["rules", "voice-and-claims"])
        for path, text in files.items():
            if not path.startswith("skills/developer/roles/"):
                continue
            knowledge = text[text.index("## Knowledge"):]
            role = next(r for r in crew.crew["roles"] if path.endswith(f"/{kebab(r)}.md") or f"/{kebab(r)}-" in path)
            for name in crew.crew["roles"][role]["knowledge"]:
                title = re.search(r"(?m)^# (.*)", crew.knowledge[name])[1]
                if name in inline:
                    self.assertIn(f"### {title}", knowledge, f"{path}: {name} inlined")
                else:
                    self.assertIn(f"`<crew>/knowledge/{name}.md`, {title}:", knowledge, f"{path}: {name} listed")
                    self.assertNotIn(f"### {title}\n", knowledge, f"{path}: {name} not inlined")
            self.assertEqual("/engineer-" in path, "### Language profile: " in knowledge, path)

    def test_reviewer_confirm_reproduction_and_watchers_run_standard(self):
        self.assertEqual(crew.agents["reviewer"]["tier"], "standard")
        for name in ("confirm_reproduction", "drift_check", "monitor_mail"):
            task = crew.tasks[name]
            self.assertEqual(task.get("tier") or crew.agents[task["agent"]]["tier"], "standard", name)
        self.assertEqual(crew.models["runtimes"]["claude_code"]["aliases"]["standard"], "sonnet")

    def test_a_role_with_inline_sections_carries_only_those(self):
        for role in ("soak_operator", "devops", "janitor"):
            self.assertIn("#### Every piece of prose", files[f"skills/developer/roles/{kebab(role)}.md"], role)
            self.assertNotIn("#### Filed and published text", files[f"skills/developer/roles/{kebab(role)}.md"], role)
        self.assertIn("#### Filed and published text", files["skills/developer/roles/advocate.md"])


class Brief(unittest.TestCase):
    def test_prints_one_task_as_tasks_yaml_writes_it_with_named_knowledge(self):
        text = (ROOT / CONFIG / "tasks.yaml").read_text()
        block = task_block(text, "issue_quality")
        self.assertTrue(block.startswith("issue_quality:\n") and block in text)
        out = brief(crew, "issue_quality")
        self.assertIn(block, out)
        self.assertIn("`<crew>/knowledge/issue-body.md`", out)
        for other in crew.tasks:
            self.assertTrue(other == "issue_quality" or f"\n{other}:\n" not in out, other)
        cited = named_knowledge("see knowledge/quality.md and `issue-body.md`, not nope.md", crew.knowledge)
        self.assertEqual(cited, ["quality", "issue-body"])

    def test_names_the_alias_off_tier_and_refuses_an_unknown_task(self):
        self.assertIn('pass `model: "opus"`', brief(crew, "benchmark_issue"))
        self.assertTrue(CliRunner().invoke(cli, ["task", "drift_check"]).output.startswith("# drift_check\n"))
        bad = CliRunner().invoke(cli, ["task", "no_such_task"])
        self.assertEqual(bad.exit_code, 2)
        self.assertIn("no task no_such_task", bad.stderr)

    def test_every_brief_carries_its_entry_output_and_role_knowledge(self):
        for name, task in crew.tasks.items():
            text = brief(crew, name)
            self.assertTrue(str(task.get("expected_output") or "").strip(), f"{name}: no expected_output")
            self.assertIn(f"{name}:\n  description:", text)
            for k in crew.crew["roles"][role_of(task)]["knowledge"]:
                self.assertIn(f"<crew>/knowledge/{k}.md", text, f"{name}: {k}")

    def test_a_cited_knowledge_file_exists_and_is_named_before_role_knowledge(self):
        for name, task in crew.tasks.items():
            text = brief(crew, name)
            named = text[text.index("## Knowledge the task names"):text.index("## The rest of")]
            for k in re.findall(r"knowledge/([\w-]+(?:/[\w-]+)?)\.md", text_of(task)):
                self.assertIn(k, crew.knowledge, f"{name} cites knowledge/{k}.md, which does not exist")
                self.assertIn(f"<crew>/knowledge/{k}.md", named, name)

    def test_a_snake_case_name_in_a_task_is_a_task_or_a_role(self):
        for name, task in crew.tasks.items():
            for word in re.findall(r"(?<![\w./{-])([a-z]+(?:_[a-z]+)+)(?![\w}-]|\.\w)", text_of(task)):
                self.assertTrue(word in crew.tasks or word in crew.crew["roles"] or word in NOT_TASKS, f"{name}: {word}")


class TargetHarness(unittest.TestCase):
    def test_a_target_names_its_authors_and_outward_acts_recheck_the_account(self):
        text = crew.knowledge["target-harness"]
        for heading in ("What binds", "The crew's role here", "Author per target", "Using the target's own tooling",
                        "The board", "Promotion chains and acceptance matrices"):
            self.assertIn(f"## {heading}", text)
        for pattern in ("With no role recorded, the crew is an observer", r"-c user\.name="):
            self.assertRegex(text, pattern)
        self.assertRegex(crew.knowledge["rules"], r"re-reads\s+the acting account")
        self.assertRegex(crew.knowledge["procedure-worktrees"], r"nothing\s+writes `user\.\*` to its config")
        deny = json.loads(files[".claude/settings.json"])["permissions"]["deny"]
        self.assertLessEqual({"Bash(git stash push *)", "Bash(git checkout * -- *)"}, set(deny))

    def test_a_board_is_read_by_the_crew_and_written_by_the_lead_and_the_clerk(self):
        caps = crew.tools["capabilities"]
        self.assertEqual((caps["board-read"]["outbound"], caps["board-write"]["outbound"]), (False, True))
        self.assertEqual(caps["board-write"]["roles"], [crew.crew["manager"], "clerk"])
        for name in ("board-read", "board-write"):
            self.assertRegex(caps[name]["binding"], "target's folder names")
        for phrase in ("Definition of done", "not provable here", "Claiming is not a transition", "One change completes one ticket"):
            self.assertRegex(crew.knowledge["target-harness"], phrase)

    def test_builders_carry_shared_box_rules_and_the_lead_reaches_peers(self):
        caps = crew.tools["capabilities"]
        for role in ("lead", "scout", "engineer", "reviewer", "maintainer", "soak_operator", "release_manager",
                     "deployment_engineer", "security_reviewer"):
            self.assertIn("shared-box", crew.crew["roles"][role]["knowledge"], role)
            self.assertIn(role, caps["box-check"]["roles"], role)
        for heading in ("Who else is here", "Build slots", "The disk floor", "Quiet-box holds", "Ports, roots and processes"):
            self.assertIn(f"## {heading}", crew.knowledge["shared-box"])
        self.assertEqual(caps["peer-sessions"]["roles"], [crew.crew["manager"]])
        self.assertRegex(files["skills/developer/roles/lead.md"], r"(?m)^Your tools: .*`ListAgents`, `SendMessage`")
        self.assertRegex(crew.knowledge["procedure-soak"], "## A target's acceptance bar")
        self.assertLessEqual({"Bash(df *)", "Bash(ps *)"}, set(caps["box-check"]["claude_code"]["allow"]))

    def test_rust_and_component_profiles_carry_workspace_and_cache_practice(self):
        rust = files["skills/developer/roles/engineer-rust.md"]
        for phrase in ("#### Workspaces", "cargo tree -i <crate> --workspace --depth 1", "Clippy runs last",
                       "One target directory per worktree", "sccache", "--release --locked -p <crate>"):
            self.assertIn(phrase, rust)
        self.assertIn("#### Host build cache and ABI changes", files["skills/developer/roles/engineer-wasm-components.md"])

    def test_developer_works_a_local_target_through_its_own_harness(self):
        local = (ROOT / "skills/developer/flows/local-target.md").read_text()
        for phrase in ("its lane tool opens worktrees", "observer or worker", "act as an observer", "never ask it to hold",
                       "`board-read` and `board-write`"):
            self.assertRegex(local, phrase)


class Hygiene(unittest.TestCase):
    def test_no_file_carries_a_dash_a_home_path_a_session_link_or_a_welded_hyphen(self):
        self.assertEqual(hits(RULES), [])
