# Read-only HTTP to the two hosts the crew reads without credentials. A path is joined to a fixed
# host, no Authorization header is sent, and a redirect to any other host is refused.
import re
import urllib.error
import urllib.parse
import urllib.request

from crewai.tools import BaseTool

from developercrew.tools.files import within
from developercrew.tools.local import no_secrets
from developercrew.tools.run import Refused, guarded, run

LIMIT = 60000
NPM_FLAGS = re.compile(r"^--?(registry|userconfig|globalconfig|_auth|.*token)", re.I)


class SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).hostname != urllib.parse.urlsplit(req.full_url).hostname:
            raise Refused(f"redirect to another host: {urllib.parse.urlsplit(newurl).hostname}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get(host: str, path: str, accept: str) -> str:
    if not path.startswith("/") or path.startswith("//") or "@" in path or re.search(r"\s", path):
        raise Refused("path must start with a single / and hold no credentials or spaces")
    req = urllib.request.Request(f"https://{host}{path}", headers={"Accept": accept, "User-Agent": "developercrew"})
    try:
        with urllib.request.build_opener(SameHost).open(req, timeout=60) as resp:
            status, body = resp.status, resp.read(LIMIT + 1)
    except urllib.error.HTTPError as err:
        status, body = err.code, err.read(LIMIT + 1)
    except urllib.error.URLError as err:
        return f"not fetched: {err.reason}"
    text = body[:LIMIT].decode("utf-8", "replace")
    return f"HTTP {status}\n{text}" + ("\n[truncated]" if len(body) > LIMIT else "")


class GitHubReadTool(BaseTool):
    name: str = "github_read"
    description: str = (
        "GET from the public GitHub REST API without credentials. Argument: path, e.g. "
        "/repos/<owner>/<repo>/issues/12 or /repos/<owner>/<repo>/actions/runs?branch=main. Unauthenticated "
        "calls are rate-limited to 60 an hour; a 403 with a rate-limit header means wait, not retry.")

    def _run(self, path: str) -> str:
        return guarded(lambda: get("api.github.com", path, "application/vnd.github+json"))


class NpmRegistryReadTool(BaseTool):
    name: str = "npm_registry_read"
    description: str = (
        "Read npm without publishing. Arguments: action, and path or args. action get: GET a path on "
        "registry.npmjs.org, e.g. /<package>/latest. action view: npm view with args. action outdated: "
        "npm outdated --json in directory. action pack: npm pack --dry-run --ignore-scripts --json in "
        "directory, to list what a publish would send.")

    def _run(self, action: str, path: str = "", args: list[str] | None = None, directory: str = "") -> str:
        def call():
            extra = list(args or [])
            no_secrets(extra)
            if any(NPM_FLAGS.match(a) for a in extra):
                raise Refused("registry, config and auth flags are not taken")
            if action == "get":
                return get("registry.npmjs.org", path, "application/json")
            if action == "view":
                return run(["npm", "view", *extra, "--json"])
            if action == "outdated":
                return run(["npm", "outdated", "--json", *extra], cwd=within(directory) if directory else None)
            if action == "pack":
                return run(["npm", "pack", "--dry-run", "--ignore-scripts", "--json", *extra], cwd=within(directory) if directory else None)
            raise Refused("action is get, view, outdated or pack")
        return guarded(call)
