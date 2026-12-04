---
summary: "The bar a product branch meets to carry what the target's maintainers would carry, item by item."
load_when: "doing a framing or parity review, or designing a product change"
---
# Maintainer parity

Since the owner's decision of 2026-10-05 this bar holds the account's own products: the account
writes no fix for upstream, and a product branch is released only when it carries what the target's
maintainers would carry in a component built on their code. Item 6's legs are the product's own CI
legs and the target versions it supports, and item 7's note is the product's own design document.
The release gates check items 5 and 10 mechanically (`products.md`). The rest of this file keeps
the words of the landing that set the bar, when it held an upstream branch.

A branch is offered only when it carries what a maintainer's own fix would most likely carry. The
rule comes from a landing: a maintainer's agent closed one of the account's issues with its own fix,
and every input that fix used was already in the checkout the branch had been designed against, a
sibling lock's design note, the primitive that lock exports, the multi-worker integration helpers
and the Windows test gate's directory list. The branch used none of them.

## The framing review, before code

`plan.md` carries, in order: the invariant; a failure-semantics row for every probe, read and
destructive act; the alternatives, an upstream primitive among them; what it does not do; the design
note; the test table; and the verification as commands, with a `tests` block in its front matter.
`uv run --project <crew> developer render task design` prints the full brief.

A fresh maintainer proxy reads `plan.md` against `<slug>/context.md` and the target's own review
checks, as recorded in `<target>/UPSTREAM-PRACTICE.md`: the premise first, then whether the plan
changes the right code path, then whether its tests can exercise the mechanism the issue claims. It
also checks that upstream's primitive for the invariant is among the alternatives, with a row per
clause of that primitive's note, and that the test table fits the defect. `framing.md` ends on one
line:

    Verdict: sound | better-alternative | too-narrow

`sound` lets code start. Either of the others names what to change, and code starts only after a
revised plan clears or the owner's word is recorded in the folder; `designVerdict` in `check.json`
carries the result. These words are not a target's own on purpose. One target's review action
parses a line-anchored `Framing-Verdict:` field in a pull request body, so an internal record never
takes that form, and nothing the account files carries `Framing-Verdict`, `Review-Coverage`,
`Complexity` or `Review-Attention`, which would claim a review the target's process defines.

## The bar, before filing

`parity.md` is the maintainer proxy's check of the branch, one row per item, each met, added, or not
applicable with its source. Design and review cite these items by number.

1. `context.md` names the notes of the touched directories and of each directory that guards the
   same invariant. The note that mattered lived in a sibling directory the routing never pointed to.
2. The invariant is stated and a named test enforces it.
3. Unknown authorizes no destructive act, and an absent answer is confirmed by a second probe
   (`quality.md`, The failure-semantics lens).
4. Upstream's primitive is reused, or the plan says why it does not fit, its premise checked against
   the new caller. A copied tolerance rule once rested a cross-platform match on a 50 ms window.
5. The test layers fit the defect, and a test exercises the mechanism the issue claims
   (`procedure-test-coverage.md`).
6. Every CI leg the code runs on collects its tests, and each leg ran or is named as not run.
7. A design note ships where the target keeps notes, under its rules.
8. The alternatives weighed and the limits accepted are written for the maintainer.
9. The target's published review checks were applied in every review round, each finding answered.
10. Past parity: each safeguard stripped from the built artifact with the tests that then fail
    counted, and every leg run before filing. The maintainer's fix merged with its own Windows job
    failing two of its tests.

`parity.md` is keyed to the change, not the tip: `parityPatchId` in `check.json` is the first field
`git diff <base>...HEAD | git patch-id --stable` printed when it was written. A clean rebase
leaves it valid; a changed diff makes it stale, the target's checker prints which, and the filing
preparation stops on a stale one.

## Review rounds

Review after code runs in rounds: the adversarial lens, the quality lens and the skeptic's
reproduction, each by an instance that wrote none of what it judges. A reproduced must-fix goes to
the Engineer and opens the next round. The loop ends on a round that reproduces nothing, and a fifth
round without one goes to the owner; `reviewRounds` in `check.json` keeps the count. The maintainer's
fix ran six rounds, and its commits after the first added a second probe before reading a process as
absent, retries on a Windows sharing error, recovery under contention and bounded waits. A review on
the author's model family says so in the folder; whether a second family reviews is the owner's.

## After a replacement lands

The maintainer proxy compares the replacement with `branch.patch` concern by concern, its CI record
included, and proposes edits to the target's `UPSTREAM-PRACTICE.md` and to the crew's knowledge, each
tied to the miss it answers. This is internal: the account reviews no one else's pull request.
