# developer second-opinion: sends a diff, its plan and a target's review prompts to a non-Anthropic model and
# prints its findings as JSON. Exit 0 ran, 1 the provider failed, 2 a usage error, 3 no key file, 4 inputs blocked.
import json
import os
import re
import sys
import time
from pathlib import Path

import click

LIMITS = {"diff": 200_000, "plan": 40_000, "prompts": 120_000}
SEVERITIES = ["must-fix", "should-fix", "note"]
TIMEOUT = 180
PROMPT_EXTENSIONS = (".md", ".txt", ".yaml", ".yml")
# what never leaves the machine: tokens, private keys, session links, this account's home path
BLOCKED = re.compile("|".join([r"(?<!\w)gh[pousr]_[A-Za-z0-9]{36,}", r"(?<!\w)github_pat_\w{22,}", r"(?<!\w)npm_[A-Za-z0-9]{36}",
                               r"(?<![A-Z0-9])AKIA[0-9A-Z]{16}", r"(?<!\w)xox[abprs]-[A-Za-z0-9-]{10,}", r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----",
                               r"claude\.ai/code/session", re.escape(str(Path.home()) + "/")]))
FINDING = {"severity": {"type": "string", "enum": SEVERITIES}, "file": {"type": "string"},
           "line": {"type": "integer", "description": "Line on the new side of the diff; 0 when none applies."},
           "claim": {"type": "string"}, "evidence": {"type": "string"}}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["findings"], "properties": {"findings": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": list(FINDING), "properties": FINDING}}}}
SYSTEM = " ".join([
    "You are an independent code reviewer from a different model family than the author and the first reviewers.",
    "Review the diff against the plan and the review criteria given. Report only defects you can point to in the diff:",
    "wrong behaviour, a missed failure mode, a test that does not prove what it claims, or a breach of the criteria.",
    "Each finding names the file and the line on the new side of the diff (0 when none applies), states the claim in one",
    "sentence, and gives evidence: the quoted line or the reasoning that shows it. Use must-fix for a defect that blocks",
    "merging, should-fix for one a maintainer would ask for, and note for the rest. Return an empty list when there is nothing."])


def gemini_text(body: dict) -> str:
    parts = ((body.get("candidates") or [{}])[0].get("content") or {}).get("parts")
    if not isinstance(parts, list):
        blocked = (body.get("promptFeedback") or {}).get("blockReason")
        raise ValueError(f"prompt blocked: {blocked}" if blocked else "no candidates[0].content.parts")
    return "".join(p.get("text") or "" for p in parts)


def openai_text(body: dict) -> str:
    content = [c for item in body.get("output") or [] if item.get("type") == "message" for c in item.get("content") or []]
    if refusal := next((c for c in content if c.get("type") == "refusal"), None):
        raise ValueError(f"model refused: {refusal.get('refusal')}")
    if not (texts := [c["text"] for c in content if c.get("type") == "output_text"]):
        raise ValueError(f"no output_text in output (status {body.get('status') or 'unknown'})")
    return "".join(texts)


PROVIDERS = {
    "gemini": {"key": "GEMINI_API_KEY", "model": "gemini-3.8-flash", "base": "https://generativelanguage.googleapis.com", "text": gemini_text,
               "request": lambda base, model, key, user: (f"{base}/v1beta/models/{model}:generateContent", {"x-goog-api-key": key}, {
                   "systemInstruction": {"parts": [{"text": SYSTEM}]}, "contents": [{"role": "user", "parts": [{"text": user}]}],
                   "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": SCHEMA}})},
    "openai": {"key": "OPENAI_API_KEY", "model": "gpt-6-astra", "base": "https://api.openai.com", "text": openai_text,
               "request": lambda base, model, key, user: (f"{base}/v1/responses", {"authorization": f"Bearer {key}"}, {
                   "model": model, "input": [{"role": "developer", "content": SYSTEM}, {"role": "user", "content": user}],
                   "text": {"format": {"type": "json_schema", "name": "review_findings", "schema": SCHEMA, "strict": True}}})},
}


class Exit(Exception):
    def __init__(self, code: int, reason: str, provider=None, model=None):
        super().__init__(reason)
        self.code, self.result = code, {"provider": provider, "model": model, "ran": False, "reason": reason, "findings": []}


def key_path(provider: str) -> Path:
    return Path.home() / ".config/developercrew" / PROVIDERS[provider]["key"]


def choose_provider(asked: str | None) -> str | None:
    """The provider asked for, or the first whose key file exists, gemini before openai."""
    return asked or next((p for p in PROVIDERS if key_path(p).is_file()), None)


def prompt_files(path: Path, root: Path | None = None) -> list[tuple[Path, str]]:
    """Prompt files under `path`, each named relative to the root given, so no local path is sent."""
    root = root or path
    if not path.is_dir():
        return [(path, path.name if path == root else str(path.relative_to(root)))]
    entries = sorted((e for e in path.iterdir() if not e.name.startswith(".")), key=lambda e: e.name)
    return [f for e in entries for f in (prompt_files(e, root) if e.is_dir() else [(e, str(e.relative_to(root)))] if e.name.endswith(PROMPT_EXTENSIONS) else [])]


def bound(text: str, limit: int, label: str, notes: list[str]) -> str:
    """Cut `text` to `limit` characters at a line break and say so, in the text and in `notes`."""
    if len(text) <= limit:
        return text
    cut = text.rfind("\n", 0, limit + 1)
    kept = text[:cut if cut > 0 else limit]
    notes.append(note := f"{label} truncated to {len(kept)} of {len(text)} characters")
    return f"{kept}\n[{note}; review only what is shown]\n"


def build_prompt(diff: str, plan: str, prompts: list[tuple[str, str]], notes: list[str]) -> str:
    """Review criteria, plan, then diff, each bounded."""
    joined = "\n\n".join(f"--- {n} ---\n{t}" for n, t in prompts)
    out = [f"# Review criteria\n\n{bound(joined, LIMITS['prompts'], 'review criteria', notes)}"] if prompts else []
    out += [f"# Plan\n\n{bound(plan, LIMITS['plan'], 'plan', notes)}"] if plan else []
    return "\n\n".join(out + [f"# Diff\n\n```diff\n{bound(diff, LIMITS['diff'], 'diff', notes)}\n```"])


def parse_findings(text: str) -> list[dict]:
    """The model's JSON text as findings, or ValueError naming what was wrong."""
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("response text is not JSON") from None
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        raise ValueError("response JSON has no findings array")
    out = []
    for i, f in enumerate(data["findings"]):
        f = f if isinstance(f, dict) else {}
        line, claim = f.get("line"), f.get("claim")
        whole = type(line) is int or type(line) is float and line.is_integer()
        if not (f.get("severity") in SEVERITIES and isinstance(f.get("file"), str) and whole and line >= 0
                and isinstance(claim, str) and claim.strip() and isinstance(f.get("evidence"), str)):
            raise ValueError(f"finding {i} does not match the schema")
        out.append({"severity": f["severity"], "file": f["file"], "line": int(line) or None, "claim": claim, "evidence": f["evidence"]})
    return out


def post(url: str, headers: dict, body: dict, timeout: float):
    """One retry on 429 or 5xx, after Retry-After seconds (at most 30), else 2."""
    import httpx

    for attempt in range(2):
        r = httpx.post(url, headers=headers, json=body, timeout=timeout)
        if r.status_code != 429 and r.status_code < 500 or attempt:
            return r
        try:
            delay = float(r.headers.get("retry-after", "-1"))
        except ValueError:
            delay = -1
        time.sleep(min(delay, 30) if delay >= 0 else 2)


def review(provider: str, model: str, key: str, user: str, base: str | None = None, timeout: float = TIMEOUT) -> list[dict]:
    """Call the provider once, with one retry, and return parsed findings."""
    import httpx

    spec = PROVIDERS[provider]
    fail = lambda reason: Exit(1, str(reason).replace(key, "[redacted]"), provider, model)
    try:
        r = post(*spec["request"](base or spec["base"], model, key, user), timeout)
    except httpx.TimeoutException:
        raise fail(f"timed out after {timeout:g} s") from None
    except httpx.HTTPError as e:
        raise fail(f"request failed: {e}") from None
    try:
        body = r.json()
    except ValueError:
        body = None
    if not r.is_success:
        err = body.get("error") if isinstance(body, dict) and isinstance(body.get("error"), dict) else {}
        raise fail(f"HTTP {r.status_code}: {err.get('message') or err.get('status') or r.text[:300]}")
    try:
        return parse_findings(spec["text"](body if isinstance(body, dict) else {}))
    except (ValueError, AttributeError, TypeError, KeyError, IndexError) as e:
        raise fail(f"malformed response: {e}") from None


def read_key(provider: str, model: str) -> str:
    """The key, read at the point of use, with a warning when others can read its file."""
    path = key_path(provider)
    try:
        mode = path.stat().st_mode
    except OSError:
        raise Exit(3, f"no key file for {provider}", provider, model) from None
    if mode & 0o077:
        click.echo(f"second-opinion: warning: {path} has mode {mode & 0o777:o}; expected 600", err=True)
    if not (key := path.read_text().strip()):
        raise Exit(3, f"key file for {provider} is empty", provider, model)
    return key


def run(diff_name: str, plan_name, prompt_roots, provider, model) -> dict:
    if not (provider := choose_provider(provider)):
        raise Exit(3, "no key file for gemini or openai")
    model = model or PROVIDERS[provider]["model"]
    stop = lambda code, reason: Exit(code, reason, provider, model)
    if not key_path(provider).is_file():
        raise stop(3, f"no key file for {provider}")
    try:
        read = lambda p: (sys.stdin.buffer.read() if p == "-" else Path(p).read_bytes()).decode(errors="replace")
        diff, plan = read(diff_name), read(plan_name) if plan_name else ""
        prompts = [(n, read(p)) for root in prompt_roots for p, n in prompt_files(Path(root))]
    except (OSError, ValueError) as e:
        raise stop(2, f"cannot read input: {e}") from None
    if blocked := sorted({name for name, text in [("diff", diff), ("plan", plan), *prompts] if BLOCKED.search(text)}):
        raise stop(4, f"{', '.join(blocked)} carry a token, key, session link or home path; nothing was sent")
    key = read_key(provider, model)
    notes = []
    user = build_prompt(diff, plan, prompts, notes)
    for note in notes:
        click.echo(f"second-opinion: {note}", err=True)
    return {"provider": provider, "model": model, "ran": True, "findings": review(provider, model, key, user, os.environ.get("CREW_SECOND_OPINION_BASE_URL"))}


def emit(result: dict, out: str | None = None):
    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if out:
        Path(out).write_text(text)
    sys.stdout.write(text)


class JsonUsage(click.Command):
    """A usage error is printed as the result JSON with exit 2, like every other outcome."""

    def parse_args(self, ctx, args):
        try:
            return super().parse_args(ctx, args)
        except click.UsageError as e:
            emit(Exit(2, f"usage: {e.format_message()}").result)
            ctx.exit(2)


@click.command(cls=JsonUsage)
@click.option("--diff", help="The diff, a file or - for stdin.")
@click.option("--plan", help="The plan the diff carries out.")
@click.option("--prompts", multiple=True, help="A review prompt file or folder; repeatable.")
@click.option("--provider", help="gemini or openai; default the first whose key file exists.")
@click.option("--model", help="A model id; default the provider's.")
@click.option("--out", help="Also write the result JSON here.")
def cli(diff, plan, prompts, provider, model, out):
    """Review a diff on a second model provider and print its findings as JSON."""
    try:
        if not diff:
            raise Exit(2, "usage: --diff <file|-> is required")
        if provider and provider not in PROVIDERS:
            raise Exit(2, f"usage: --provider is gemini or openai, not {provider}")
        if model and not re.fullmatch(r"[A-Za-z0-9._-]+", model):
            raise Exit(2, "usage: --model takes a model id of letters, digits, dots, dashes and underscores")
        result, code = run(diff, plan, prompts, provider, model), 0
    except Exit as e:
        result, code, out = e.result, e.code, None if e.result["reason"].startswith("usage:") else out
    emit(result, out)
    raise SystemExit(code)
