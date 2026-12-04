# developer second-opinion against a local stand-in for each provider: what is sent, what is parsed, the retry,
# the exit codes and the key kept out of every output.
import json
import secrets
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from click.testing import CliRunner

from developercrew.tools.second_opinion import LIMITS, cli

KEY = f"test-key-{secrets.token_hex(6)}-do-not-print"
FINDING = {"severity": "must-fix", "file": "lib/a.js", "line": 12, "claim": "The lock is taken from a live owner.", "evidence": "if (age > 2000) unlink(lock)"}
FINDINGS = json.dumps({"findings": [FINDING, {**FINDING, "severity": "note", "line": 0}]})
REPLIES = {"gemini": lambda t: {"candidates": [{"content": {"role": "model", "parts": [{"text": t}]}}]},
           "openai": lambda t: {"status": "completed", "output": [{"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": t}]}]}}
gemini = lambda t=FINDINGS: lambda *_: (200, REPLIES["gemini"](t), {})


class Provider(BaseHTTPRequestHandler):
    seen, reply = [], None

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        Provider.seen.append({"url": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
        status, reply, headers = Provider.reply(self, len(Provider.seen))
        data = (reply if isinstance(reply, str) else json.dumps(reply)).encode()
        self.send_response(status)
        for k, v in {"content-type": "application/json", "content-length": str(len(data)), **headers}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


class SecondOpinion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def home(self, keys=None, mode=0o600) -> Path:
        h = Path(tempfile.mkdtemp(prefix="crew-second-opinion-"))
        (h / ".config/developercrew").mkdir(parents=True)
        for name, value in ({"GEMINI_API_KEY": KEY} if keys is None else keys).items():
            (h / ".config/developercrew" / name).write_text(f"{value}\n")
            (h / ".config/developercrew" / name).chmod(mode)
        (h / "prompts/layers").mkdir(parents=True)
        for rel, text in [("change.diff", "diff --git a/lib/a.js b/lib/a.js\n+if (age > 2000) unlink(lock)\n"), ("prompts/layers/locks.md", "Never break a lock by age.\n"),
                          ("prompts/skip.bin", "not a prompt\n"), ("plan.md", "Plan: keep the lock while its owner lives.\n")]:
            (h / rel).write_text(text)
        return h

    def run_(self, h: Path, *args, reply=gemini(), out=True):
        Provider.seen.clear()
        Provider.reply = staticmethod(reply)
        env = {"HOME": str(h), "CREW_SECOND_OPINION_BASE_URL": f"http://127.0.0.1:{self.server.server_port}"}
        r = CliRunner().invoke(cli, ["--diff", str(h / "change.diff"), *args, *(["--out", str(h / "out.json")] if out else [])], env=env)
        r.result = json.loads(r.stdout)
        for text in [r.stdout, r.stderr, (h / "out.json").read_text() if out else ""]:
            self.assertNotIn(KEY, text)
        if out:
            self.assertEqual(json.loads((h / "out.json").read_text()), r.result)
        return r

    def test_with_no_key_file_it_exits_3_and_sends_nothing(self):
        r = self.run_(self.home({}), "--provider", "gemini")
        self.assertEqual((r.exit_code, r.result["ran"], r.result["reason"], Provider.seen), (3, False, "no key file for gemini", []))

    def test_a_diff_carrying_a_token_exits_4_and_sends_nothing(self):
        h = self.home()
        (h / "change.diff").write_text("+token = " + "ghp_" + "a1" * 18 + "\n")
        r = self.run_(h)
        self.assertEqual((r.exit_code, r.result["ran"], Provider.seen), (4, False, []))
        self.assertTrue(r.result["reason"].startswith("diff carry a token"))

    def test_inputs_are_sent_and_gemini_findings_parsed_with_the_key_only_in_its_header(self):
        h = self.home()
        r = self.run_(h, "--plan", str(h / "plan.md"), "--prompts", str(h / "prompts"))
        self.assertEqual((r.exit_code, r.stderr), (0, ""))
        self.assertEqual(r.result, {"provider": "gemini", "model": "gemini-3.8-flash", "ran": True, "findings": [FINDING, {**FINDING, "severity": "note", "line": None}]})
        seen = Provider.seen[0]
        self.assertEqual((seen["url"], seen["headers"]["x-goog-api-key"]), ("/v1beta/models/gemini-3.8-flash:generateContent", KEY))
        self.assertEqual(seen["body"]["generationConfig"]["responseMimeType"], "application/json")
        sent = seen["body"]["contents"][0]["parts"][0]["text"]
        for part in ["unlink(lock)", "--- layers/locks.md ---\nNever break a lock by age", "keep the lock while its owner lives"]:
            self.assertIn(part, sent)
        self.assertNotIn("not a prompt", sent)

    def test_openai_findings_are_parsed_when_only_its_key_file_exists(self):
        r = self.run_(self.home({"OPENAI_API_KEY": KEY}), "--model", "gpt-test", reply=lambda *_: (200, REPLIES["openai"](FINDINGS), {}))
        self.assertEqual((r.exit_code, r.result["provider"], r.result["model"], len(r.result["findings"])), (0, "openai", "gpt-test", 2))
        seen = Provider.seen[0]
        self.assertEqual((seen["url"], seen["headers"]["authorization"], seen["body"]["text"]["format"]["type"]), ("/v1/responses", f"Bearer {KEY}", "json_schema"))

    def test_a_malformed_response_is_ran_false_exit_1(self):
        r = self.run_(self.home(), reply=gemini('{"findings": [{"severity": "fatal"}]}'))
        self.assertEqual((r.exit_code, r.result["ran"]), (1, False))
        self.assertRegex(r.result["reason"], r"^malformed response: finding 0 does not match the schema")
        self.assertRegex(self.run_(self.home(), reply=lambda *_: (200, "not json", {})).result["reason"], r"^malformed response: no candidates")

    def test_it_retries_once_on_429_and_a_second_5xx_reports_the_status_redacted(self):
        slow = lambda _, n: (429, {"error": {"code": 429, "message": "slow down"}}, {"retry-after": "0"}) if n == 1 else gemini()()
        r = self.run_(self.home(), reply=slow)
        self.assertEqual((r.exit_code, len(Provider.seen)), (0, 2))
        down = lambda *_: (503, {"error": {"code": 503, "message": f"overloaded for key {KEY}", "status": "UNAVAILABLE"}}, {"retry-after": "0"})
        r = self.run_(self.home(), reply=down)
        self.assertEqual((r.exit_code, len(Provider.seen), r.result["reason"]), (1, 2, "HTTP 503: overloaded for key [redacted]"))
        self.assertNotRegex(r.stdout.lower(), "x-goog-api-key|authorization")

    def test_it_warns_on_a_key_file_others_can_read_and_truncates_a_long_diff(self):
        h = self.home(mode=0o644)
        (h / "change.diff").write_text("+line\n" * (LIMITS["diff"] // 6 + 100))
        r = self.run_(h, reply=gemini('{"findings": []}'), out=False)
        self.assertEqual(r.exit_code, 0, r.stderr)
        self.assertRegex(r.stderr, r"has mode 644; expected 600")
        self.assertRegex(r.stderr, r"diff truncated to \d+ of \d+ characters")
        self.assertRegex(Provider.seen[0]["body"]["contents"][0]["parts"][0]["text"], r"\[diff truncated to \d+ of \d+ characters; review only what is shown\]")

    def test_a_usage_error_is_the_result_json_with_exit_2(self):
        r = CliRunner().invoke(cli, ["--bogus"])
        self.assertEqual((r.exit_code, json.loads(r.stdout)["ran"]), (2, False))
        self.assertRegex(json.loads(r.stdout)["reason"], "^usage: ")
        self.assertEqual(json.loads(CliRunner().invoke(cli, ["--diff", "x", "--provider", "claude"]).stdout)["reason"], "usage: --provider is gemini or openai, not claude")
