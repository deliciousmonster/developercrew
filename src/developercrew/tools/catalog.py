# The Cartographer's catalog: files, symbols and clone clusters across lanes, and a search over it by
# name and purpose. knowledge/catalog.md says who fills the rest and how it is used.
import hashlib
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import click

from developercrew.tools.gates.core import (Guarded, SetupError, branch_changes, checkout, load_profile, profile_files,
                                      read, touches, try_git)
from developercrew.tools.gates.scan import file_code_lines, find_duplicates, spans_of, tokenize

MODEL_FIELDS = ["purpose", "inputs", "outputs", "effects"]
CALLER_CAP = 20
IDENT = re.compile(r"[A-Za-z_$][\w$]*", re.A)
FUNCTION = re.compile(r"function|method|func|member|constructor")


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def parse_ctags(output: str) -> list[dict]:
    """Symbols from Universal Ctags JSON lines, keeping tags with an end line."""
    tags = [json.loads(line) for line in output.split("\n") if line.startswith("{")]
    return [{"path": t["path"], "name": t["name"], "kind": "function" if FUNCTION.fullmatch(t.get("kind", "")) else "class",
             "start": t["line"], "end": t["end"], "signature": t.get("signature")}
            for t in tags if t.get("_type") == "tag" and t.get("end") and t.get("line")]


def universal_ctags() -> bool:
    try:
        return "Universal Ctags" in subprocess.run(["ctags", "--version"], capture_output=True, text=True).stdout
    except OSError:
        return False


def ctags_symbols(root, paths) -> list[dict]:
    done = subprocess.run(["ctags", "--output-format=json", "--fields=+nKSe", "-f", "-", "-L", "-"], cwd=root,
                          input="\n".join(paths), capture_output=True, text=True)
    if done.returncode:
        raise SetupError(f"ctags exited {done.returncode}")
    return parse_ctags(done.stdout)


def read_lane(dir_, profile, base, whole: bool, use_ctags: bool):
    """One lane: its files and their text, and the symbols in them."""
    root = checkout(dir_)
    changes = branch_changes(root, base)
    texts = {p: read(root / p) for p in profile_files(root, profile) if whole or changes and changes.added.get(p)}
    patterns = [(kind, p) for kind, p in (("function", profile["functions"]["start"]),
                                          ("class", profile["classes"]["start"])) if p]
    symbols = ctags_symbols(root, list(texts)) if use_ctags else [
        {"path": path, "kind": kind, **span} for path, text in texts.items()
        for kind, pattern in patterns for span in spans_of(text, profile, pattern)]
    head = (try_git(root, "rev-parse", "HEAD") or "").strip() or None
    return SimpleNamespace(lane=root.name, head=head, changes=changes, texts=texts, symbols=symbols)


def call_index(tokens_by_file: dict) -> dict:
    """Calls by name only, an identifier followed by `(`; a resolved caller needs an LSP."""
    calls = defaultdict(list)
    for file, tokens in tokens_by_file.items():
        for (token, line), after in zip(tokens, tokens[1:]):
            if after[0] == "(" and IDENT.fullmatch(token):
                calls[token].append((file, line))
    return calls


def describe_symbol(lane, raw, profile, calls, names) -> dict:
    lines = lane.texts[raw["path"]].split("\n")
    file, start, end = f"{lane.lane}:{raw['path']}", raw["start"], raw["end"]
    callers = [f"{f}:{n}" for f, n in calls.get(raw["name"], []) if not (f == file and start <= n <= end)]
    tokens = tokenize("\n".join(lines[start - 1:end]), profile)
    called = [t for (t, _), (after, _) in zip(tokens, tokens[1:]) if after == "(" and t in names and t != raw["name"]]
    changed = lane.changes.added.get(raw["path"]) if lane.changes else None
    return {"id": f"{lane.lane}:{raw['path']}:{start}:{raw['name']}", "lane": lane.lane, "path": raw["path"],
            "name": raw["name"], "kind": raw["kind"], "start": start, "end": end,
            "signature": raw.get("signature") or lines[start - 1].strip(),
            "hash": digest(" ".join(t for t, _ in tokens)), "touched": touches(changed, start, end),
            "callers": callers[:CALLER_CAP], "callerCount": len(callers), "callees": list(dict.fromkeys(called)),
            **dict.fromkeys(MODEL_FIELDS)}


def cluster_symbols(symbols, clones, relevant=lambda symbol: True) -> list[dict]:
    """Clusters of symbols sharing a token window or an identical body; with relevant, only those it keeps."""
    parent, evidence = {s["id"]: s["id"] for s in symbols}, defaultdict(dict)

    def find(id_):
        return id_ if parent[id_] == id_ else find(parent[id_])

    def join(a, b, why):
        parent[find(b)] = find(a)
        evidence[a][why] = evidence[b][why] = None

    def innermost(path, start, end):
        inside = [s for s in symbols if f"{s['lane']}:{s['path']}" == path and s["start"] <= end and s["end"] >= start]
        return min(inside, key=lambda s: s["end"] - s["start"], default=None)
    for a, b, tokens in clones:
        if (x := innermost(*a)) and (y := innermost(*b)) and x["id"] != y["id"]:
            join(x["id"], y["id"], f"{tokens} shared tokens")
    by_hash = defaultdict(list)
    for s in symbols:
        if s["end"] - s["start"] >= 2:
            by_hash[s["hash"]].append(s["id"])
    for first, *rest in by_hash.values():
        for other in rest:
            join(first, other, "identical body")
    groups = defaultdict(list)
    for s in symbols:
        if s["id"] in evidence:
            groups[find(s["id"])].append(s)
    kept = [members for members in groups.values() if len(members) > 1 and any(map(relevant, members))]
    return [{"id": f"c{i}", "members": [s["id"] for s in members],
             "evidence": list(dict.fromkeys(why for s in members for why in evidence[s["id"]])),
             "tag": None, "canonical": None} for i, members in enumerate(kept, 1)]


def carry_over(catalog: dict, previous: dict) -> dict:
    """Carries model-written fields and cluster tags from previous where the code is unchanged."""
    def key(s):
        return f"{s['path']}#{s['name']}#{s['hash']}"

    def cluster_key(cluster, symbols):
        by_id = {s["id"]: s for s in symbols}
        return "|".join(sorted(key(by_id.get(i, {"path": i, "name": "", "hash": ""})) for i in cluster["members"]))
    old = {key(s): s for s in previous.get("symbols") or []}
    for symbol in catalog["symbols"]:
        if before := old.get(key(symbol)):
            symbol.update({field: before.get(field) for field in MODEL_FIELDS})
    tags = {cluster_key(c, previous.get("symbols") or []): c for c in previous.get("clusters") or []}
    for cluster in catalog["clusters"]:
        if before := tags.get(cluster_key(cluster, catalog["symbols"])):
            cluster.update(tag=before.get("tag"), canonical=before.get("canonical"))
    return catalog


def build_catalog(dirs, profile, base=None, symbols="auto") -> dict:
    """The catalog for dirs: the first read whole, the others in what their branch brings."""
    use_ctags = symbols == "ctags" or symbols == "auto" and universal_ctags()
    lanes = [read_lane(d, profile, base, i == 0, use_ctags) for i, d in enumerate(dirs)]
    tokens = {f"{lane.lane}:{p}": tokenize(text, profile) for lane in lanes for p, text in lane.texts.items()}
    calls, names = call_index(tokens), {s["name"] for lane in lanes for s in lane.symbols}
    described = [describe_symbol(lane, raw, profile, calls, names) for lane in lanes for raw in lane.symbols]
    kept = [s for s in described if not base or s["lane"] == lanes[0].lane or s["touched"]]
    added = {f"{lane.lane}:{p}": lines for lane in lanes if lane.changes for p, lines in lane.changes.added.items()}
    files = [{"id": f"{lane.lane}:{p}", "lane": lane.lane, "path": p, "lines": file_code_lines(text, profile),
              "hash": digest(text), "touched": bool(lane.changes and lane.changes.added.get(p))}
             for lane in lanes for p, text in lane.texts.items()]
    clones = find_duplicates(list(tokens.items()), profile["duplication"]["min_tokens"], added if base else None)
    generated = {"profile": profile["language"], "base": base, "symbolsFrom": "ctags" if use_ctags else "profile patterns",
                 "clonesFrom": "token windows", "lanes": [{"lane": lane.lane, "head": lane.head} for lane in lanes]}
    clusters = cluster_symbols(kept, clones, (lambda s: s["touched"]) if base else (lambda s: True))
    return {"generated": generated, "files": files, "symbols": kept, "clusters": clusters}


def words(text) -> list[str]:
    split = re.split(r"[^a-z0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(text or "")).lower())
    return [w.removesuffix("s") if len(w) > 3 else w for w in split if len(w) > 1]


def find_symbols(catalog, terms, limit=15) -> list:
    """(score, symbol) ranked by how many of terms the name, signature and purpose carry."""
    wanted = {w for term in terms for w in words(term)}
    scored = [(len(wanted & {*words(s["name"]), *words(s.get("signature")), *words(s.get("purpose"))}), s)
              for s in catalog["symbols"]]
    return sorted([e for e in scored if e[0]], key=lambda e: (-e[0], e[1]["id"]))[:limit]


def serialise(catalog) -> str:
    """JSON with one file, symbol or cluster per line, so a diff between builds reads."""
    def dump(value):
        return json.dumps(value, separators=(",", ":"), ensure_ascii=False)

    def rows(items):
        return "[\n" + ",\n".join(map(dump, items)) + "\n]" if items else "[]"
    return (f'{{"generated": {dump(catalog["generated"])},\n"files": {rows(catalog["files"])},\n'
            f'"symbols": {rows(catalog["symbols"])},\n"clusters": {rows(catalog["clusters"])}}}\n')


@click.group(cls=Guarded)
def cli():
    """The Cartographer's catalog of files, symbols and clone clusters across lanes."""


@cli.command()
@click.option("--profile", required=True)
@click.option("--dir", "dirs", multiple=True, required=True, help="A lane; the first is read whole.")
@click.option("--base", help="Read lanes after the first in what their branch brings against this ref.")
@click.option("--merge", type=click.Path(exists=True, dir_okay=False), help="A previous catalog to carry fields from.")
@click.option("--out", type=click.Path(dir_okay=False))
@click.option("--symbols", type=click.Choice(["auto", "ctags", "scan"]), default="auto")
def build(profile, dirs, base, merge, out, symbols):
    """Build the catalog, to --out or stdout."""
    catalog = build_catalog(dirs, load_profile(profile), base, symbols)
    if merge:
        carry_over(catalog, json.loads(read(merge)))
    text = serialise(catalog)
    if out:
        Path(out).write_text(text, encoding="utf-8")
    else:
        click.echo(text.rstrip())
    touched = sum(s["touched"] for s in catalog["symbols"])
    click.echo(f"catalog: {len(catalog['files'])} files, {len(catalog['symbols'])} symbols ({touched} touched), "
               f"{len(catalog['clusters'])} clusters, symbols from {catalog['generated']['symbolsFrom']}", err=True)


@cli.command()
@click.option("--catalog", "path", required=True, type=click.Path(exists=True, dir_okay=False))
@click.argument("terms", nargs=-1, required=True)
def find(path, terms):
    """Symbols whose name, signature or purpose carries the terms."""
    found = find_symbols(json.loads(read(path)), terms)
    for score, s in found:
        click.echo(f"{score}  {s['id']}  {s['kind']}  {s.get('purpose') or s.get('signature')}")
    if not found:
        click.echo(f"none: no symbol's name, signature or purpose carries {' '.join(terms)}")
