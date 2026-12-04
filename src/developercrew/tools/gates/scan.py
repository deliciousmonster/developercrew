# Scanners over one file's text and a checked profile: comment runs, function spans, tokens and the
# token windows two files share. Heuristics by design; tests/test_gates.py pins what each one finds.
import re
from bisect import bisect_left, bisect_right
from collections import defaultdict
from functools import lru_cache
from itertools import groupby

HAS_TEXT = re.compile(r"[^\W_]")
REGEX_BEFORE = re.compile(r"(?:^|[(,=:\[!&|?{};]|\breturn)\s*$")
REGEX_BODY = re.compile(r"(?:\\.|\[(?:\\.|[^\]\\\n])*\]?|[^/\\\[\n])*[/\n]?")
BRACE = re.compile(r"[(){};]")
TOKEN = re.compile(r"[A-Za-z_$][\w$]*|\d[\w.]*|[^\s\w]", re.A)


def _closing(text, block):
    pair, doc = block
    at = text.find(pair["close"])
    if at < 0:
        return doc, text, block, ""
    return doc, text[:at], None, text[at + len(pair["close"]):]


def _entry(line, c, block):
    """(doc, text, open block, text after its close) for a comment line, or None for code."""
    if block:
        return _closing(line, block)
    if not line or any(p.search(line) for p in c["ignore"]):
        return None
    for prefixes, doc in ((c["doc_line"], True), (c["line"], False)):
        if prefix := next((p for p in prefixes if line.startswith(p)), None):
            return doc, line[len(prefix):], None, ""
    for pair, doc in [(p, True) for p in c["doc_block"]] + [(p, False) for p in c["block"]]:
        if line.startswith(pair["open"]):
            return _closing(line[len(pair["open"]):], (pair, doc))
    return None


def comment_runs(text: str, c: dict) -> list[dict]:
    """Runs of consecutive comment lines; `lines` counts the lines that carry text."""
    runs, run, block, stopped = [], None, None, False
    for i, raw in enumerate(text.split("\n"), 1):
        line = raw.strip()
        entry = _entry(line, c, block)
        if not entry:
            run = None
            continue
        doc, body, block, after = entry
        if not run or run["doc"] != doc:
            run, stopped = {"start": i, "end": i, "lines": 0, "doc": doc}, False
            runs.append(run)
        run["end"] = i
        stopped = stopped or bool(doc and c["doc_stop"] and c["doc_stop"].search(line))
        run["lines"] += bool(HAS_TEXT.search(re.sub(r"^\s*\*+", "", body))) and not stopped
        if after.strip():
            run = None
    return runs


@lru_cache
def _string(delimiter: str, multiline: bool):
    d, any_ = re.escape(delimiter), r"[\s\S]" if multiline else "."
    return re.compile(rf"{d}(?:\\[\s\S]|(?!{d}){any_})*(?:{d})?")


def _literal_end(text: str, i: int, quote: str) -> int:
    if quote == "/":
        return REGEX_BODY.match(text, i + 1).end()
    delimiter = quote * 3 if text.startswith(quote * 3, i) else quote
    return _string(delimiter, len(delimiter) == 3 or quote == "`").match(text, i).end()


def mask(text: str, profile: dict):
    """The text with comments and literals blanked, newlines kept, and the literals as (offset, text)."""
    c, out, strings, i, code = profile["comments"], [], [], 0, 0
    while found := profile["opener"].search(text, i):
        i, opener = found.start(), found[0]
        block = next((b for b in c["blocks"] if b["open"] == opener), None)
        if opener in c["starts"]:
            end = text.find("\n", i) % (len(text) + 1)
        elif block:
            end = text.find(block["close"], i + len(opener))
            end = len(text) if end < 0 else end + len(block["close"])
        elif opener == "/" and not REGEX_BEFORE.search(text, max(0, i - 80), i):
            i += 1
            continue
        else:
            end = _literal_end(text, i, opener)
            strings.append((i, text[i:end]))
        out += [text[code:i], re.sub(r"[^\n]", " ", text[i:end])]
        i = code = end
    return "".join(out) + text[code:], strings


def _code(lines) -> int:
    return sum(1 for line in lines if line.strip())


def file_code_lines(text: str, profile: dict) -> int:
    """Lines of code, blanks and comments left out, up to the profile's file_stop marker."""
    lines, stop = mask(text, profile)[0].split("\n"), profile["limits"]["file_stop"]
    if stop:
        lines = lines[:next((i for i, line in enumerate(text.split("\n")) if stop.search(line)), len(lines))]
    return _code(lines)


def _brace_end(masked: str, offsets: list[int], start: int):
    """The body is the first brace group outside parentheses; a `;` before it means a declaration only."""
    limit, depth, parens = offsets[start + 20] if start + 20 < len(offsets) else len(masked), 0, 0
    for found in BRACE.finditer(masked, offsets[start]):
        ch = found[0]
        if depth == 0:
            parens += (ch == "(") - (ch == ")")
            if parens > 0:
                continue
            if ch == ";" or found.start() > limit:
                return None
        depth += (ch == "{") - (ch == "}")
        if ch == "}" and depth <= 0:
            return bisect_right(offsets, found.start()) - 1 if depth == 0 else None
    return None


def _indent_end(lines: list[str], start: int):
    indent = [len(line) - len(line.lstrip()) for line in lines]
    end = next((j for j in range(start, len(lines)) if lines[j].rstrip().endswith(":")), None)
    for j in range(end + 1, len(lines)) if end is not None else ():
        if lines[j].strip():
            if indent[j] <= indent[start]:
                break
            end = j
    return end


def spans_of(text: str, profile: dict, pattern) -> list[dict]:
    """Spans of whatever pattern starts, a function or a class, bounded as the profile's bodies are."""
    masked = mask(text, profile)[0]
    lines, offsets, spans = masked.split("\n"), [0], []
    for line in lines[:-1]:
        offsets.append(offsets[-1] + len(line) + 1)
    for i, raw in enumerate(text.split("\n")):
        if not (found := pattern.search(raw)) or not lines[i].strip():
            continue
        braces = profile["functions"]["body"] == "braces"
        if (end := _brace_end(masked, offsets, i) if braces else _indent_end(lines, i)) is not None:
            name = next((g for g in found.groups() if g), found[0]).strip()
            spans.append({"name": name, "start": i + 1, "end": end + 1, "lines": _code(lines[i:end + 1])})
    return spans


def function_spans(text: str, profile: dict) -> list[dict]:
    return spans_of(text, profile, profile["functions"]["start"])


def tokenize(text: str, profile: dict) -> list[tuple[str, int]]:
    """Tokens outside comments as (token, line), each string literal one token."""
    masked, strings = mask(text, profile)
    newlines = [found.start() for found in re.finditer("\n", text)]
    found = sorted([(m.start(), m[0]) for m in TOKEN.finditer(masked)] + strings)
    return [(token, bisect_left(newlines, offset) + 1) for offset, token in found]


def find_duplicates(files, size: int, focus=None) -> list:
    """Clones among files [(path, tokens)] of at least size tokens, as (a, b, tokens) with each side
    (path, start, end). With focus, {path: lines}, only windows touching a focused line are sought."""
    vocabulary, wanted, pairs = {}, defaultdict(list), defaultdict(list)
    ids = [[vocabulary.setdefault(t, len(vocabulary)) for t, _ in tokens] for _, tokens in files]
    hashes = [[hash(tuple(row[i:i + size])) for i in range(len(row) - size + 1)] for row in ids]
    for f, (path, tokens) in enumerate(files):
        hot = [line in focus.get(path, ()) for _, line in tokens] if focus is not None else None
        for i, h in enumerate(hashes[f]):
            if hot is None or any(hot[i:i + size]):
                wanted[h].append((f, i))
    for f, row in enumerate(hashes):
        for i, h in enumerate(row):
            for g, j in wanted.get(h, [])[:20]:
                if not (f == g and abs(i - j) < size) and ids[g][j:j + size] == ids[f][i:i + size]:
                    pairs[g, f, j - i].append(j)
    clones = set()
    for (g, f, shift), starts in pairs.items():
        for _, run in groupby(enumerate(sorted(starts)), lambda e: e[1] - e[0]):
            run = [j for _, j in run]
            n = run[-1] - run[0] + size
            sides = [_side(files[g], run[0], n), _side(files[f], run[0] - shift, n)]
            clones.add((*sorted(sides, key=lambda side: (side[0].lower(), side)), n))
    return sorted(clones, key=lambda clone: (clone[1][0].lower(), clone[1], clone[0]))


def _side(file, at: int, n: int):
    return file[0], file[1][at][1], file[1][at + n - 1][1]
