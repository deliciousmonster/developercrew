# The catalog: ctags parsing, clusters, carried fields, the search, and a build over two lanes that
# each wrote the same helper.
import json
import unittest

from test_gates import Scratch, invoke

from developercrew.tools.catalog import build_catalog, carry_over, cli, cluster_symbols, find_symbols, parse_ctags
from developercrew.tools.gates.core import load_profile


def symbol(id_, lane, path, start, end, digest, touched=True):
    return {"id": id_, "lane": lane, "path": path, "name": id_, "start": start, "end": end, "hash": digest, "touched": touched}


class Catalog(unittest.TestCase):
    def test_reads_universal_ctags_json_keeping_tags_with_an_end_line(self):
        output = "\n".join(['{"_type": "ptag", "name": "JSON_OUTPUT_VERSION"}',
                            '{"_type": "tag", "name": "parse", "path": "a.ts", "line": 3, "end": 9, "kind": "function", "signature": "(text)"}',
                            '{"_type": "tag", "name": "Store", "path": "a.ts", "line": 11, "end": 30, "kind": "class"}',
                            '{"_type": "tag", "name": "x", "path": "a.ts", "line": 12, "kind": "variable"}'])
        self.assertEqual(parse_ctags(output), [
            {"path": "a.ts", "name": "parse", "kind": "function", "start": 3, "end": 9, "signature": "(text)"},
            {"path": "a.ts", "name": "Store", "kind": "class", "start": 11, "end": 30, "signature": None}])

    def test_clusters_by_shared_window_and_identical_body_only_around_what_is_relevant(self):
        symbols = [symbol("a", "l1", "x.ts", 1, 10, "h1"), symbol("b", "l2", "y.ts", 5, 20, "h2"),
                   symbol("c", "l1", "z.ts", 1, 4, "h1", False), symbol("d", "l1", "w.ts", 1, 1, "h3")]
        clones = [(("l1:x.ts", 2, 8), ("l2:y.ts", 6, 12), 60)]
        clusters = cluster_symbols(symbols, clones)
        self.assertEqual([sorted(c["members"]) for c in clusters], [["a", "b", "c"]])
        self.assertEqual(sorted(clusters[0]["evidence"]), ["60 shared tokens", "identical body"])
        self.assertEqual(cluster_symbols(symbols, clones, lambda s: s["id"] == "d"), [])

    def test_carries_purposes_and_tags_only_where_the_code_is_unchanged(self):
        def make(digest):
            return {"symbols": [{"id": "l:a.ts:1:f", "path": "a.ts", "name": "f", "hash": digest, "purpose": None},
                                {"id": "l:b.ts:1:g", "path": "b.ts", "name": "g", "hash": "g1", "purpose": None}],
                    "clusters": [{"members": ["l:a.ts:1:f", "l:b.ts:1:g"], "tag": None, "canonical": None}]}
        previous = make("f1")
        previous["symbols"][0]["purpose"], previous["clusters"][0]["tag"] = "Parses one line.", "exact duplicate"
        same = carry_over(make("f1"), previous)
        self.assertEqual((same["symbols"][0]["purpose"], same["clusters"][0]["tag"]), ("Parses one line.", "exact duplicate"))
        changed = carry_over(make("f2"), previous)
        self.assertEqual((changed["symbols"][0]["purpose"], changed["clusters"][0]["tag"]), (None, None))

    def test_finds_symbols_by_name_words_singular_or_plural_and_by_purpose(self):
        catalog = {"symbols": [{"id": "1", "name": "findDuplicates", "signature": "findDuplicates(files)", "purpose": None},
                               {"id": "2", "name": "x", "signature": "x()", "purpose": "Resolves a path inside a root."}]}
        self.assertEqual([s["id"] for _, s in find_symbols(catalog, ["duplicate"])], ["1"])
        self.assertEqual([s["id"] for _, s in find_symbols(catalog, ["root", "path"])], ["2"])
        self.assertEqual(find_symbols(catalog, ["unrelated"]), [])

    def test_catalogs_two_lanes_and_finds_the_helper_both_branches_wrote(self):
        main = Scratch("crew-catalog-test-")
        self.addCleanup(main.remove)
        main.commit("base", {"base.ts": "export function keep() {\n\treturn 1;\n}\n"})
        main.git("tag", "base")
        lanes = []
        for name in ("one", "two"):
            lane = main.dir.parent / f"{main.dir.name}-{name}"
            main.git("worktree", "add", "-q", "-b", name, str(lane), "base")
            self.addCleanup(main.git, "worktree", "remove", "--force", str(lane))
            body = "\n".join(f"\ttotal = total + items[{i}] * {i};" for i in range(12))
            (lane / f"{name}.ts").write_text(f"export function weigh{name}(items) {{\n{body}\n\treturn total;\n}}\n")
            main.git("add", f"{name}.ts", cwd=lane)
            main.git("commit", "-q", "-m", name, cwd=lane)
            lanes.append(lane)
        catalog = build_catalog(lanes, load_profile("typescript-node"), "base", "scan")
        self.assertEqual(sorted(f"{s['lane']}:{s['name']}:{s['touched']}" for s in catalog["symbols"]),
                         [f"{lanes[0].name}:keep:False", f"{lanes[0].name}:weighone:True", f"{lanes[1].name}:weightwo:True"])
        self.assertEqual([sorted(m.split(":")[0] for m in c["members"]) for c in catalog["clusters"]], [[lanes[0].name, lanes[1].name]])
        out = lanes[0] / "catalog.json"
        args = ["--profile", "typescript-node", "--dir", lanes[0], "--dir", lanes[1], "--base", "base", "--symbols", "scan"]
        self.assertEqual(invoke(cli, "build", *args, "--out", out)[0], 0)
        self.assertEqual(len(json.loads(out.read_text())["symbols"]), 3)
        code, found = invoke(cli, "find", "--catalog", out, "weighone")
        self.assertEqual((code, found[0].split("  ")[:2]), (0, ["1", f"{lanes[0].name}:one.ts:1:weighone"]))
