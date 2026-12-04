---
summary: "What a filed issue carries: the reproduction, the failing test as code, the invariant, the upstream design and the platforms tested."
load_when: "writing, checking or preparing an issue for filing"
---
# The issue body

Since the owner's decision of 2026-10-05 the issue is the account's whole contribution to an upstream
defect: the maintainers write the fix, and nothing on the issue track makes, rebases or offers a
branch unless a maintainer asks and the owner decides. The rule comes from a landing. A maintainer's
agent fixed one of the account's issues two days after it was filed and took nothing from the branch
the account had kept rebasing beside it; by the owner's reading it took the issue's test path, probes
and scenarios from the text.

## What the body carries

After the fields the target's issue form asks for:

- **Reproduction:** the command, the commit it ran at, its output, and the platform it ran on.
- **The failing test, as code,** in upstream's own harness and style, with the path it belongs at:
  where every CI leg that runs the code collects it, from the target's `UPSTREAM-PRACTICE.md`. Beside
  it, the runs at the tip: fails N of N, with N, or the rate for a race that could not be made
  deterministic. A synchronous test cannot show a cross-thread race, so a race test starts more than
  one worker or process. The test is run in a scratch worktree and never committed.
- **The invariant** the defect breaks, as one property, with every place the folder found the code
  breaking it. A defect that breaks the same invariant goes in the same issue: one issue left an
  exit handler's unlink by path to a sibling issue, and the maintainer's fix closed it under the
  same invariant.
- **The upstream design that applies:** each design note, primitive and helper the context brief
  found for the invariant, by heading or symbol at a named commit, with the clauses of a note that
  bear on a fix. The maintainer's fix reused a sibling lock's primitive and its note's clauses, which
  the issue had not named.
- **Failure semantics,** where a probe or a destructive act is involved: what a fix must do on yes,
  on no and on unknown (`quality.md`, The failure-semantics lens).
- **Platforms:** each one the reproduction and the test ran on, and each one the code runs on that
  neither did, with the reason.

It proposes no patch and offers no branch or pull request. It places itself against what is filed
and merged, names its siblings under any epic, and ends on the footer the target's `INTAKE.md`
records. Citations are by symbol or heading at a named commit, so the text stays true as lines move
and nothing has to re-read it.

## Sending it

Every body sent to GitHub, a reply's included, is the output of an unwrap step, never the file as
written: GitHub renders a single newline inside a paragraph as a line break, so the paragraphs are
joined first, and the H1 is dropped, since it is filed as the title. An outside author cannot set
labels or an issue type. Where an issue form applies a label, file through that form's route, and
leave every other label to the maintainers' triage; a label can start automation upstream.

## Who checks it

The Scout writes it; the Editor's issue-quality read marks each part above present or missing and
returns the issue until every part is there, then reads it for the voice and claims rules
(`voice-and-claims.md`). The Lead files it only once the owner has asked for that filing by name.
