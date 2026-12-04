---
summary: "How the Cartographer builds, searches and sweeps the catalog so no helper is written twice."
load_when: "about to write a new helper, writing a context brief, or sweeping for consolidation"
---
# The catalog

Lanes that work in isolation write the same helper twice, and a branch writes one upstream already
has. The Cartographer keeps a catalog so that question gets asked before the code is written, and
sweeps for what got through anyway.

## What it holds

Every file, function and class in the lanes' working trees and in the target repository's own code
the change touches. For each symbol: its signature, inputs, outputs, side effects, callers and
callees, and a one-line purpose, so near-duplicates are found by meaning as well as by shape. For
each cluster of symbols that repeat one another: its members, the evidence, a tag and a canonical
home.

The catalog for a target is `<target>/state/catalog.json` in the workspace, git-ignored
and machine-local like the rest of `state/`. It is rebuilt, never edited by hand, except for the
fields the model writes.

## How it is built

Tooling finds the shapes and the model writes the meaning.

    uv run --project <crew> developer catalog build --profile <language> --dir <first lane> --dir <lane> ... \
      --base <base> --merge <target>/state/catalog.json --out <target>/state/catalog.json
    uv run --project <crew> developer catalog find --catalog <target>/state/catalog.json <words...>

- **Symbols** come from Universal Ctags when it is installed and from the language profile's
  function and class patterns when it is not; the catalog records which. Tree-sitter or an LSP,
  where one runs, reads a symbol more exactly than either, and the Cartographer uses it to check a
  cluster before tagging it.
- **Callers and callees** are recorded by name: an identifier followed by `(`, capped at twenty
  callers with the full count kept. A name match is not a resolved reference, so a caller list that
  matters to a proposal is confirmed through the LSP's references first.
- **Clones by shape** come from the gates' token-window hash across every lane, and from identical
  bodies. jscpd, PMD CPD and Semgrep, where installed, find clones by token and by syntax tree that
  the hash misses; Semgrep runs with `--metrics=off` and local rules only. What they find is joined
  to the catalog's clusters by the Cartographer.
- **Purpose, inputs, outputs and side effects** are written by the model, one line each, for the
  symbols a change touches and for every candidate a lookup weighs. `--merge` carries them to the
  next build wherever a symbol's path, name and body are unchanged, so a purpose is written once per
  version of the code.

The first `--dir` is read whole; each further lane contributes only what its branch brings against
`--base`, since the rest of its tree is the same upstream code. Without `--base`, give one
directory, as for one of the account's own repositories.

## Tags

- **Exact duplicate.** Same tokens or the same body. Merge into the canonical home and move the
  callers.
- **Same behaviour, different contract.** One core behind the contract each caller needs, or the
  callers moved to one contract where they can take it.
- **Same concept with options.** One implementation with a parameter, only where the callers need
  the options today; otherwise the copies stay apart and the tag says why.
- **Forced copy.** Logic that must exist twice, such as a check a separately spawned script carries
  because it cannot import the parent's module. It is never merged. It gets a conformance test that
  runs both copies over the same cases and fails when they disagree.

## Lookup, before a new helper

Before the Engineer writes a helper, a type or a module, the lookup answers whether it exists here,
in another lane, or upstream. The answer names the symbol to reuse, as `path:line` at the commit,
or says none, with the words and tools the search used. A none is a claim like any other: it names
what was searched.

## The context brief, before design

Before a slug's design, the Cartographer writes `<slug>/context.md` on the deep tier. The catalog
indexes symbols; the brief reads what the catalog does not, and every entry is a path at the tip or
a "none" naming the search.

- **The invariant** the defect breaks, in one line.
- **Every note, primitive and helper upstream keeps for that invariant**, found from the target's
  own note index by meaning, across every directory and not only the touched one. A routing table
  once sent a reader of the touched directory to a note on tokens and TLS while the lock note that
  matched lived in a sibling directory. A lock, identity, retry or publication question always
  searches the whole index.
- **Each clause of a matching primitive's note**, listed for the plan to keep or reject.
- **The rules sibling pull requests state.** Each rule a pull request the folder cites already
  states becomes a row, since a sibling's generation rule against a stale unregister was the same
  class as an exit unlink the plan deferred.
- **The test layers and helpers** that fit the defect, the CI legs that run the touched code, and the
  review checks that apply, from `<target>/UPSTREAM-PRACTICE.md`.
- **What the target's other folders cite**, from `grep` over `<target>/*/plan.md` and
  `<target>/*/AGENTS.md` for the touched files and the invariant's words. One lane had cited the lock
  and another had noted that a test directory sat outside the Windows gate, and the lane that needed
  both found neither.

## Sweep, after integration

Once the Lead has integrated a change, the sweep reads the clusters that touch it and proposes, for
each: one canonical home, the callers to move, and the test that proves the copies equivalent
before they are merged. The Engineer applies it and the Reviewer verifies it on a scratch copy.

On an upstream contribution the sweep never proposes moving upstream code the branch does not
touch, since that widens the change; it proposes the branch reuse upstream's symbol instead, and a
duplicate that lives wholly upstream is at most a finding for the folder, not a change. Between the
account's own lanes and packages, every cluster is in scope.
