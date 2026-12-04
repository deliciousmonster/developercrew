# The quality gates: what each scanner finds in a file, what each profile reads, and what the gates
# report on a scratch repository with and without a base.
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from click.testing import CliRunner

from developercrew.tools.gates import cli, run_gates
from developercrew.tools.gates.core import SetupError, check_profile, load_profile
from developercrew.tools.gates.scan import comment_runs, file_code_lines, find_duplicates, function_spans, mask, tokenize

TS, PYTHON, RUST, FRONTEND = map(load_profile, ("typescript-node", "python", "rust", "frontend"))


class Scratch:
    """A throwaway git repository in the temporary directory, with its own author."""

    def __init__(self, prefix="crew-gates-test-"):
        self.dir = Path(tempfile.mkdtemp(prefix=prefix))
        self.git("init", "-q", "-b", "main")

    def git(self, *args, cwd=None) -> str:
        author = ["-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
        return subprocess.run(["git", "-C", str(cwd or self.dir), *author, *args], check=True,
                              capture_output=True, text=True).stdout

    def write(self, path, text):
        (self.dir / path).parent.mkdir(parents=True, exist_ok=True)
        (self.dir / path).write_text(text)

    def commit(self, message, files):
        for path, text in files.items():
            self.write(path, text)
        self.git("add", "--", *files)
        self.git("commit", "-q", "-m", message)

    def remove(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def invoke(group, *args):
    result = CliRunner().invoke(group, [str(a) for a in args])
    return result.exit_code, result.output.splitlines()


def lines(*rows):
    return "\n".join(rows)


class Scan(unittest.TestCase):
    def test_counts_comment_lines_with_text_and_stops_a_doc_comment_at_its_tags(self):
        text = lines("// one", "// two", "// three", "code();", "/**", " * Summary.", " * @param a first",
                     " * @param b second", " */", "// -----", "// eslint-disable-next-line no-x", "x();")
        self.assertEqual(comment_runs(text, TS["comments"]), [
            {"start": 1, "end": 3, "lines": 3, "doc": False}, {"start": 5, "end": 9, "lines": 1, "doc": True},
            {"start": 10, "end": 10, "lines": 0, "doc": False}])

    def test_masks_a_regex_literal_holding_slashes_without_eating_the_line(self):
        self.assertTrue(mask("const p = s.replace(/^\\.\\//, ''); f({ a: 1 });", TS)[0].endswith("; f({ a: 1 });"))

    def test_measures_a_function_in_code_lines_past_a_type_literal_in_its_parameters(self):
        text = lines("export function f(o: { a: number }): number {", "\t// note", "", "\tconst x = o.a;",
                     "\treturn x;", "}", "const g = (y) => {", "\treturn y;", "};")
        self.assertEqual(function_spans(text, TS), [{"name": "f", "start": 1, "end": 6, "lines": 4},
                                                    {"name": "g", "start": 7, "end": 9, "lines": 3}])

    def test_measures_a_python_function_by_indentation_docstring_left_out(self):
        text = lines("def f(a,", "      b):", '    """Doc."""', "    x = a", "", "    return x", "y = 1")
        self.assertEqual(function_spans(text, PYTHON), [{"name": "f", "start": 1, "end": 6, "lines": 4}])

    def test_counts_a_rust_file_up_to_its_test_module(self):
        self.assertEqual(file_code_lines(lines("fn a() {}", "// c", "", "#[cfg(test)]", "mod tests {}"), RUST), 1)

    def test_finds_a_repeated_token_window_and_only_where_the_focus_reaches(self):
        body = "\n".join(f"v{i} = v{i} + {i};" for i in range(30))
        files = [("a.ts", tokenize(f"function a() {{\n{body}\n}}", TS)), ("b.ts", tokenize(f"let z = 0;\n{body}\n", TS))]
        clones = find_duplicates(files, 50)
        self.assertEqual([(a[0], b[0]) for a, b, _ in clones], [("a.ts", "b.ts")])
        self.assertEqual(find_duplicates(files, 50, {"b.ts": {1}}), [])

    def test_refuses_a_profile_that_names_no_limit(self):
        data = {"language": "x", "name": "X", "extensions": [".x"], "comments": {"max_lines": 2},
                "limits": {"file_lines": 1}, "functions": {"body": "braces", "start": "fn"}, "duplication": {"min_tokens": 5}}
        self.assertRaises(SetupError, check_profile, data, "x.md")


class Profiles(unittest.TestCase):
    def test_every_language_profile_loads_with_its_limits(self):
        for name in ("frontend", "go", "jvm", "python", "rust", "typescript-node", "wasm-components"):
            profile = load_profile(name)
            self.assertEqual(profile["language"], name)
            self.assertTrue(profile["limits"]["function_lines"] > 0 and profile["comments"]["max_lines"] == 2, name)

    def test_the_frontend_profile_reads_components_templates_and_styles(self):
        self.assertTrue({".ts", ".tsx", ".js", ".jsx", ".vue", ".svelte", ".css"} <= set(FRONTEND["extensions"]))
        vue = lines("<template>", "  <!-- one", "  two", "  three -->",
                    "  <!-- svelte-ignore a11y-click-events-have-key-events -->", "  <p>x</p>", "</template>")
        self.assertEqual(comment_runs(vue, FRONTEND["comments"]), [{"start": 2, "end": 4, "lines": 3, "doc": False}])
        css = lines("/* one */", ".a { color: red; }", "/* stylelint-disable-next-line no-descending-specificity */", ".b {}")
        self.assertEqual(comment_runs(css, FRONTEND["comments"]), [{"start": 1, "end": 1, "lines": 1, "doc": False}])

    def test_the_wasm_profile_reads_a_rust_guest_and_its_wit_and_skips_vendored_wit(self):
        wasm = load_profile("wasm-components")
        self.assertTrue({".rs", ".wit"} <= set(wasm["extensions"]) and {"wit/deps/", "target/"} <= set(wasm["exclude"]))
        wit = lines("/// one", "/// two", "/// three", "interface records {", "  get: func(key: string) -> option<list<u8>>;", "}")
        self.assertEqual(comment_runs(wit, wasm["comments"]), [{"start": 1, "end": 3, "lines": 3, "doc": True}])
        guest = lines("fn handle(req: Request) -> Response {", "\tlet body = route(&req);", "\tResponse::ok(body)", "}",
                      "#[cfg(test)]", "mod tests {}")
        self.assertEqual(function_spans(guest, wasm), [{"name": "handle", "start": 1, "end": 4, "lines": 4}])
        self.assertEqual(file_code_lines(guest, wasm), 4)

    def test_the_frontend_profile_leaves_a_parenthesised_arrow_body_to_eslint(self):
        tsx = lines("export function Cart({ items }: Props) {", "\tconst total = sum(items);", "\treturn <p>{total}</p>;",
                    "}", "export const Row = ({ item }) => (", "\t<li>{item.name}</li>", ");")
        self.assertEqual(function_spans(tsx, FRONTEND), [{"name": "Cart", "start": 1, "end": 4, "lines": 4}])


class Gates(unittest.TestCase):
    def setUp(self):
        self.repo = Scratch()
        self.addCleanup(self.repo.remove)

    def test_with_a_base_reports_only_what_the_branch_brings(self):
        def long(name):
            return lines(f"export function {name}() {{", *(f"\tcall({i});" for i in range(55)), "}")
        self.repo.commit("base", {"old.ts": f"// one\n// two\n// three\n{long('old')}\n", "package.json": "{}\n"})
        self.repo.git("tag", "base")
        self.repo.commit("branch", {"new.ts": f"// a\n// b\n// c\n{long('fresh')}\n"})
        findings, notes, _ = run_gates(["comments", "lengths", "deps"], TS, self.repo.dir, "base")
        self.assertEqual([f"{g}:{p}:{n}" for g, p, n, _ in findings], ["comments:new.ts:1", "lengths:new.ts:4"])
        self.assertTrue(any("changes no manifest" in note for note in notes))
        self.assertEqual(len(run_gates(["comments", "lengths"], TS, self.repo.dir)[0]), 4)
        code, out = invoke(cli, "all", "--profile", "typescript-node", "--dir", self.repo.dir, "--base", "base")
        self.assertEqual((code, out[-1]), (1, "gates comments, lengths, duplication with typescript-node on 2 files, "
                                              "what the branch brings against base: fail, 3 findings"))

    def test_reports_a_failing_dependency_command_and_names_a_missing_one_unavailable(self):
        self.repo.commit("base", {"package.json": "{}\n"})
        profile = {**TS, "dependencies": {"outdated": "echo behind; exit 1", "audit": "crew-no-such-tool --json"}}
        findings, notes, _ = run_gates(["deps"], profile, self.repo.dir)
        self.assertEqual([f[3] for f in findings], ["outdated exited 1: behind"])
        self.assertTrue(any(note.startswith("deps: audit unavailable") for note in notes))

    def test_exits_0_on_a_pass_and_2_on_a_missing_profile_or_checkout(self):
        self.repo.commit("base", {"a.ts": "export const a = 1;\n"})
        self.assertEqual(invoke(cli, "comments", "--profile", "typescript-node", "--dir", self.repo.dir)[0], 0)
        code, out = invoke(cli, "lengths", "--profile", "no-such-language", "--dir", self.repo.dir)
        self.assertEqual((code, out[0][:30]), (2, "lengths: no language profile n"))
        self.assertEqual(invoke(cli, "all", "--profile", "python", "--dir", tempfile.gettempdir())[0], 2)
        self.assertEqual(invoke(cli, "all", "--dir", self.repo.dir)[0], 2)
