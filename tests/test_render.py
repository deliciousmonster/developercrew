from pathlib import Path
# The rendered agents and settings, and the crew config they come from.
import json
import re
import unittest

from crewkit.hooks.guard import held

from developercrew.render.agents import ROOT, differences, frontmatter, load, render

crew = load()
files = render(crew)
role_of = lambda task: task.get("agent") or crew.crew["manager"]  # noqa: E731
kebab = lambda name: name.replace("_", "-")  # noqa: E731
text_of = lambda task: f"{task.get('description') or ''}\n{task.get('expected_output') or ''}"  # noqa: E731
caps = crew.tools["capabilities"]
skill_dir = ROOT / "skills/developer"


class Render(unittest.TestCase):
    def test_renders_the_same_bytes_twice_and_disk_is_current(self):
        self.assertEqual(render(load()), files)
        self.assertEqual(differences(files), ([], []))

    def test_each_agent_points_at_its_role_prompt_with_name_description_and_tier_model(self):
        provider = crew.models["runtimes"]["claude_code"]["provider"]
        agents = [p for p in files if p.startswith(".claude/agents/")]
        prompts = [p for p in files if p.startswith("skills/developer/roles/")]
        self.assertEqual(len(agents), len(prompts) - 1, "every role but the Lead runs as a subagent")
        self.assertNotIn(".claude/agents/developer-lead.md", files)
        for path in agents:
            data, body = frontmatter(files[path])
            self.assertEqual(f".claude/agents/{data['name']}.md", path)
            self.assertNotIn("tools", data, "the guard holds a role to its tools, read fresh on every call")
            name = data["name"].removeprefix("developer-")
            self.assertIn(f"`{{crew_path}}/skills/developer/roles/{name}.md`", body)
            self.assertIn(f"skills/developer/roles/{name}.md", files)
            role = next(r for r in crew.agents if name == kebab(r) or name.startswith(f"{kebab(r)}-"))
            self.assertTrue(len(data["description"]) > 40, path)
            self.assertEqual(data["model"], crew.models["providers"][provider][crew.agents[role]["tier"]], path)

    def test_role_prompts_and_task_briefs_resolve_crew_from_the_environment_not_a_clone_path(self):
        from developercrew.render import brief

        texts = {p: t for p, t in files.items() if p.startswith("skills/developer/roles/")} | {"brief": brief(crew, "build_change")}
        for path, text in texts.items():
            self.assertNotIn("~/Developer/", text, path)
            if "`<crew>`" in text:
                self.assertIn("`$DEVELOPERCREW_HOME`", text, path)

    def test_every_subagent_prompt_names_its_record_slice_and_its_place_under_the_lead(self):
        for path in (p for p in files if p.startswith("skills/developer/roles/")):
            name, text = path.rsplit("/", 1)[1].removesuffix(".md"), files[path]
            if name == "lead":
                self.assertNotIn("## Context and the Lead", text)
                continue
            base = next(kebab(r) for r in crew.agents if name == kebab(r) or name.startswith(f"{kebab(r)}-"))
            for phrase in (f"`<record>/knowledge/roles/{base}.md`", "`<record>/knowledge/INDEX.md`", "ten lines or fewer",
                           "Put no question to the owner", "Spawn nothing"):
                self.assertIn(phrase, text, path)

    def test_the_tester_runs_and_reads_and_the_clerk_writes_only_the_board_and_pr_text(self):
        policy = json.loads(files[".claude/roles.json"])["agents"]
        tester, clerk = policy["developer-tester"], policy["developer-clerk"]
        self.assertEqual((crew.agents["tester"]["tier"], crew.agents["clerk"]["tier"]), ("standard", "chore"))
        self.assertFalse(tester["gated"] or {"Edit", "Write"} & set(tester["tools"]), "the Tester edits nothing")
        self.assertNotIn("Bash(gh pr edit *)", clerk["deny"])
        reads = ("ListIssues", "ListIssueLabels", "ListTeams", "SearchEntities", "RetrieveEntities")
        writes = ("CreateIssue", "UpdateIssue", "BulkUpdateIssue", "PostComment", "EditComment")
        for name in reads + writes:  # the Linear connector's names, as the guard matches them
            self.assertEqual(held(f"mcp__linear__{name}", tester["tools"]), name in reads, name)
            self.assertTrue(held(f"mcp__linear__{name}", clerk["tools"]), name)
        self.assertEqual(set(clerk["tools"]) & {"Edit", "Write"}, set())
        for role in ("tester", "clerk"):
            self.assertTrue([n for n, task in crew.tasks.items() if task.get("agent") == role], role)

    def test_outbound_capabilities_belong_to_the_lead_with_named_exceptions(self):
        others = {"gmail-draft": ["correspondent"], "remote-host": [crew.crew["manager"], "deployment_engineer", "devops"],
                  "board-write": [crew.crew["manager"], "clerk"], "pr-text": [crew.crew["manager"], "clerk"]}
        for name, cap in caps.items():
            if cap.get("outbound"):
                self.assertEqual(cap["roles"], others.get(name, [crew.crew["manager"]]), name)
                if name != "gmail-draft":
                    self.assertEqual(cap["crewai"], [], f"{name} binds no CrewAI tool, since the manager holds none")

    def test_tasks_name_known_agents_never_the_manager_and_take_earlier_context(self):
        names = list(crew.tasks)
        for i, (name, task) in enumerate(crew.tasks.items()):
            if "agent" in task:
                self.assertIn(task["agent"], crew.agents, name)
                self.assertNotEqual(task["agent"], crew.crew["manager"], name)
            for earlier in task.get("context") or []:
                self.assertLess(names.index(earlier), i, f"{name}: {earlier}")
            self.assertRegex(task["expected_output"], r"\S", name)

    def test_framing_and_parity_reviews_gate_by_the_maintainer(self):
        t = crew.tasks
        self.assertEqual((t["framing_review"]["agent"], t["parity_review"]["agent"]), ("maintainer", "maintainer"))
        for task, earlier in (("build_change", "framing_review"), ("parity_review", "release_gates"),
                              ("prepare_outbound_act", "parity_review"), ("design", "context_brief")):
            self.assertIn(earlier, t[task]["context"], task)

    def test_every_task_names_a_track_and_runs_under_a_role_that_serves_it(self):
        tracks, both = list(crew.crew["tracks"]), ["issues", "products"]
        self.assertEqual(tracks, ["issues", "products", "deployments"])
        for role, config in crew.crew["roles"].items():
            self.assertTrue(config.get("tracks"), role)
            self.assertLessEqual(set(config["tracks"]), set(tracks), role)
        for name, task in crew.tasks.items():
            self.assertIn(task.get("track"), [*tracks, "both"], name)
            served = crew.crew["roles"][role_of(task)]["tracks"]
            self.assertLessEqual(set(both if task["track"] == "both" else [task["track"]]), set(served), name)
        for roles, want in ((["engineer", "reviewer", "maintainer", "soak_operator", "release_manager", "advocate"], ["products"]),
                            (["scout", "cartographer", "correspondent"], both), (["lead", "editor"], tracks),
                            (["deployment_engineer", "customer_engineer", "security_reviewer"], ["deployments"])):
            for role in roles:
                self.assertEqual(crew.crew["roles"][role]["tracks"], want, role)

    def test_deployments_track_runs_intake_to_handover_with_signoff_first(self):
        agents = {"customer_intake": "customer_engineer", "deployment_threat_model": "security_reviewer",
                  "runbook_draft": "deployment_engineer", "staging_rehearsal": "deployment_engineer",
                  "security_review": "security_reviewer", "change_plan": "deployment_engineer", "customer_signoff": None,
                  "deploy_change": "deployment_engineer", "post_deploy_verify": "deployment_engineer",
                  "handover": "customer_engineer"}
        self.assertEqual({n: t.get("agent") for n, t in crew.tasks.items() if t["track"] == "deployments"}, agents)
        self.assertEqual([n for n, t in crew.tasks.items() if t["track"] == "deployments"], list(agents))
        t = crew.tasks
        self.assertIn("security_review", t["change_plan"]["context"])
        self.assertRegex(t["change_plan"]["description"], "Verdict: clear")
        self.assertEqual(t["deploy_change"]["context"], ["customer_signoff"])
        self.assertRegex(t["staging_rehearsal"]["description"], "authorization")
        self.assertRegex(t["post_deploy_verify"]["description"], "You did not run this change")
        for role in ("deployment_engineer", "customer_engineer", "security_reviewer"):
            self.assertEqual(crew.agents[role]["tier"], "deep", role)
            self.assertLessEqual({"deployments", "target-harness"}, set(crew.crew["roles"][role]["knowledge"]), role)
            self.assertIn(f"skills/developer/roles/{kebab(role)}.md", files)
        self.assertRegex(crew.agents["customer_engineer"]["goal"], "Draft only")
        self.assertIn("| `deploy_change` | deployments | Deployment engineer | deep | `developer-deployment-engineer` |",
                      files["skills/developer/roles/lead.md"])

    def test_remote_host_needs_authorization_and_secrets_are_never_printed(self):
        remote, secrets = caps["remote-host"], caps["secrets-store"]
        self.assertIs(remote["outbound"], True)
        self.assertRegex(remote["authorization"], "owner, per act and per host")
        self.assertLessEqual({"Bash(ssh *)", "Bash(scp *)", "Bash(rsync *)"}, set(remote["claude_code"]["ask"]))
        self.assertNotIn("allow", remote["claude_code"], "nothing allows a remote act without asking")
        self.assertIs(secrets["outbound"], False)
        self.assertEqual(secrets["roles"], [crew.crew["manager"], "deployment_engineer", "devops"])
        self.assertRegex(secrets["summary"], "Never printed")
        for role in ("customer_engineer", "security_reviewer"):
            for name, cap in caps.items():
                self.assertFalse(role in cap["roles"] and cap["outbound"], f"{role}: {name}")
        self.assertIn("Bash(ssh *)", json.loads(files[".claude/settings.json"])["permissions"]["ask"])
        for heading in ("Whose name the work carries", "Remote acts", "The runbook comes first", "Secrets"):
            self.assertIn(f"## {heading}", crew.knowledge["deployments"])

    def test_on_a_target_with_its_own_harness_the_crew_adds_only_missing_roles(self):
        text = crew.knowledge["target-harness"]
        self.assertRegex(text, "follows that harness and adds only the roles it lacks")
        self.assertRegex(text, "never-list binds every role")
        for role in ("lead", "release_manager", "soak_operator", "deployment_engineer", "customer_engineer", "security_reviewer"):
            self.assertIn("target-harness", crew.crew["roles"][role]["knowledge"], role)
        self.assertTrue(any(re.search("own agent harness", rule) for rule in crew.crew["parallelism"]))
        for heading in ("A multi-node mesh with chaos", "A shared box"):
            self.assertIn(f"## {heading}", crew.knowledge["procedure-soak"])
        self.assertRegex(crew.knowledge["products"], "## A target's own promotion chain")

    def test_issue_track_keeps_no_upstream_fix_branch_task(self):
        for name, task in crew.tasks.items():
            if task["track"] == "issues":
                self.assertNotRegex(f"{task['description']} {task['expected_output']}",
                                    r"(?i)\brebase (onto|the branch)|push the branch|open the pull request", name)
        self.assertEqual(crew.tasks["issue_quality"]["agent"], "editor")
        self.assertRegex(crew.tasks["issue_quality"]["description"], r"issue-body\.md")
        self.assertEqual(crew.tasks["product_intake"]["track"], "products")

    def test_release_gates_and_second_opinion_are_registered(self):
        self.assertEqual(caps["gate-fails-on-base"]["roles"], ["reviewer"])
        self.assertEqual(caps["gate-test-layers"]["roles"], ["reviewer"])
        self.assertEqual(caps["second-opinion"]["roles"], ["reviewer", "maintainer"])
        self.assertEqual(caps["second-opinion"]["command"], "developer second-opinion")
        for name in ("gate-fails-on-base", "gate-test-layers", "second-opinion"):
            self.assertIs(caps[name]["outbound"], False, name)
        gates = crew.tasks["release_gates"]
        self.assertEqual(gates["agent"], "reviewer")
        for command in ("developer gates fails-on-base", "developer gates test-layers", "developer second-opinion"):
            self.assertIn(command, gates["description"])
        self.assertIn("release_gates", crew.tasks["release_package"]["context"])

    def test_the_advocate_drafts_and_posts_nothing(self):
        self.assertEqual(crew.agents["advocate"]["tier"], "standard")
        for name, cap in caps.items():
            self.assertFalse("advocate" in cap["roles"] and cap["outbound"], name)
        self.assertRegex(crew.agents["advocate"]["goal"], "Never post")

    def test_tiers_resolve_placeholders_are_inputs_and_every_role_has_settings(self):
        tiers = list(crew.models["tiers"])
        for runtime in crew.models["runtimes"].values():
            for tier in tiers:
                self.assertTrue(crew.models["providers"][runtime["provider"]][tier], tier)
        for key in re.findall(r"\{(\w*)\}", json.dumps([crew.agents, crew.tasks])):
            self.assertIn(key, crew.crew["inputs"], f"undeclared {{{key}}}")
        for role, agent in crew.agents.items():
            self.assertIn(agent["tier"], tiers, role)
            for name in crew.crew["roles"][role]["knowledge"]:
                self.assertIn(name, crew.knowledge, f"{role}: {name}")
        for task in crew.tasks.values():
            self.assertIn(task.get("tier", tiers[0]), tiers)
        for cap in caps.values():
            self.assertLessEqual(set(cap["roles"]), set(crew.agents))

    def test_the_developer_skill_names_only_tasks_and_crew_paths_that_exist(self):
        modes = sorted(p.name for p in (skill_dir / "flows").glob("*.md"))
        skill = "\n".join((skill_dir / n).read_text() for n in ["SKILL.md", *(f"flows/{m}" for m in modes)])
        for path in re.findall(r"`(flows/[\w.-]+)`", skill):
            self.assertTrue((skill_dir / path).exists(), f"no {path}")
        for name in modes:
            self.assertIn(f"`flows/{name}`", skill)
        named = re.findall(r"`([a-z]+(?:_[a-z]+)+)`", skill)
        self.assertGreater(len(named), 10)
        for name in named:
            self.assertIn(name, crew.tasks)
        for path in re.findall(r"<crew>/([\w./-]+[\w/])", skill):
            self.assertTrue((ROOT / path).exists(), f"no {path}")

    def test_operator_experience_lens_follows_quality_and_feeds_the_skeptic(self):
        names, lens = list(crew.tasks), crew.tasks["operator_experience_lens"]
        self.assertEqual((lens["agent"], lens["track"]), ("reviewer", "products"))
        self.assertIn("quality_lens", lens["context"])
        self.assertLess(names.index("quality_lens"), names.index("operator_experience_lens"))
        self.assertLess(names.index("operator_experience_lens"), names.index("reproduce_must_fix"))
        self.assertIn("operator_experience_lens", crew.tasks["reproduce_must_fix"]["context"])
        self.assertRegex(lens["description"], r"knowledge/operator-experience\.md")
        for role in ("reviewer", "engineer"):
            self.assertIn("operator-experience", crew.crew["roles"][role]["knowledge"])
        for heading in ("Configuration surface", "First run", "Error messages", "Status output", "Logs",
                        "Upgrade and removal", "Docs parity"):
            self.assertIn(f"## {heading}", crew.knowledge["operator-experience"])
        reviewer = files["skills/developer/roles/reviewer.md"]
        self.assertIn("| `operator_experience_lens` |", reviewer)
        self.assertIn("`<crew>/knowledge/operator-experience.md`, Operator experience:", reviewer)
        self.assert_order("quality_lens", "operator_experience_lens", "reproduce_must_fix")

    def test_docs_parity_checks_the_advocate_drafts_before_release(self):
        names, task = list(crew.tasks), crew.tasks["docs_parity"]
        self.assertEqual((task["agent"], task["track"], task["context"]), ("reviewer", "products", ["write_product_docs"]))
        self.assertRegex(task["description"], r"operator-experience\.md")
        self.assertRegex(task["description"], "back to write_product_docs")
        self.assertTrue(names.index("write_product_docs") < names.index("docs_parity") < names.index("release_package"))
        self.assertIn("docs_parity", crew.tasks["release_package"]["context"])
        self.assert_order("write_product_docs", "docs_parity", "release_package")

    def assert_order(self, *tasks):
        product = (skill_dir / "flows/build-product.md").read_text()
        at = [product.index(f"`{t}`") for t in tasks]
        self.assertEqual(at, sorted(at), tasks)

    def test_an_engineer_renders_for_every_language_profile(self):
        for language, (data, _) in crew.languages.items():
            self.assertIn(f"### Language profile: {data['name']}", files[f"skills/developer/roles/engineer-{language}.md"])
        for language, sections in (("frontend", ["Accessibility", "Browser tests", "Visual checks", "Performance budget",
                                                  "No secret in the client"]),
                                   ("wasm-components", ["WIT and semver", "Epoch deadlines and blocking", "Schema first"]),
                                   ("rust", ["Runtime hosts"])):
            for section in sections:
                self.assertIn(f"#### {section}", files[f"skills/developer/roles/engineer-{language}.md"], section)
        self.assertRegex(files["skills/developer/roles/lead.md"], r"`frontend` \(Browser frontends")

    def test_an_agent_file_lists_its_tasks_by_name_and_leaves_bodies_to_the_brief(self):
        for name, task in crew.tasks.items():
            role = role_of(task)
            path = f"skills/developer/roles/{kebab(role)}{'-rust' if crew.crew['roles'][role].get('languages') else ''}.md"
            self.assertIn(f"| `{name}` |", files[path], path)
            self.assertNotIn(f"### {name}\n", files[path], path)


class Background(unittest.TestCase):
    """crewkit's background and wake rules, 2026-11-30: every role carries agents.BACKGROUND, the Lead
    agents.LEAD_WAKE, and the skill's waits are bounded by `timeout`."""

    def test_every_role_carries_the_background_rule_and_the_lead_the_wake(self):
        from crewkit.crew.agents import BACKGROUND, LEAD_WAKE

        roles = [p for p in files if p.startswith("skills/developer/roles/")]
        self.assertEqual([p for p in roles if BACKGROUND not in files[p]], [])
        self.assertIn(LEAD_WAKE, files["skills/developer/roles/lead.md"])
        for name in ("rules", "procedure-subagents"):  # rendered from crewkit, never copied into the crew's knowledge
            text = (ROOT / f"knowledge/{name}.md").read_text()
            self.assertNotIn(BACKGROUND.splitlines()[0], text)
            self.assertNotIn(LEAD_WAKE.splitlines()[0], text)

    def test_the_skill_waits_under_timeout_and_resumes_by_the_wake_check(self):
        skill = " ".join((skill_dir / "SKILL.md").read_text().split())
        loops = re.findall(r"`([^`]*\b(?:until|while)\b[^`]*\bdone\b[^`]*)`", skill)
        self.assertTrue(loops, "the skill names its wait loop")
        self.assertEqual([x for x in loops if not x.startswith("timeout ")], [])
        self.assertIn("developer wake check --session", skill)
        self.assertNotIn("re-arm each standing loop", skill)

    def test_the_soak_operator_bounds_its_runs_and_stops_its_container(self):
        soak = " ".join(files["skills/developer/roles/soak-operator.md"].split())
        self.assertIn("every one it backgrounds is bounded by `timeout`", soak)
        procedure = " ".join((ROOT / "knowledge/procedure-soak.md").read_text().split())
        self.assertRegex(procedure, r"`timeout -k 60s .*; timeout 90s docker stop <run>; timeout 30s docker ps -a --filter name=\^<run>\$`")


class Commands(unittest.TestCase):
    def test_the_skill_and_knowledge_never_alias_a_command(self):
        from crewkit.crew.lint import check_skills

        root = Path(__file__).resolve().parents[1]
        self.assertEqual(check_skills(root / "skills") + check_skills(root / "knowledge"), [])
