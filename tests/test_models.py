import copy
import unittest

from developercrew.render import agents


class Models(unittest.TestCase):
    def setUp(self):
        self.c = copy.deepcopy(agents.load())
        self.c.models.setdefault("providers", {})["openai"] = {"deep": "gpt-x", "standard": "gpt-x", "light": "gpt-x"}
        self.role = next(r for r in self.c.crew["roles"] if r != self.c.crew["manager"]
                         and not self.c.crew["roles"][r].get("languages"))

    def test_a_role_on_another_provider_keeps_a_claude_agent_and_hands_drafting_to_its_model(self):
        self.c.agents[self.role]["model"] = "openai:deep"
        self.assertIn("model: claude-", agents.pointer_file(self.c, self.role))
        self.assertIn("crewkit model run openai/gpt-x", agents.role_file(self.c, self.role))

    def test_a_task_on_another_model_says_so_in_its_roles_table(self):
        task = next(n for n, t in self.c.tasks.items() if (t.get("agent") or self.c.crew["manager"]) == self.role)
        self.c.tasks[task]["model"] = "openai:light"
        self.assertIn("on `openai/gpt-x`, through `crewkit model run`", agents.role_file(self.c, self.role))
