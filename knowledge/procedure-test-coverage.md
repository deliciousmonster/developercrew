---
summary: "The proof standard for a product change: layer, mechanism, evidence, placement and legs."
load_when: "writing or reviewing the tests of a product change"
---
# Test coverage

The gate is a proof standard, not a measured percentage; that default has not yet been put to the
owner. Since 2026-10-05 it holds the account's product changes; on the issue track the failing test
and its placement go into the issue as text (`issue-body.md`), and the control and the area suite
belong to a branch, which an issue no longer has. The layer, mechanism, evidence, placement and leg rules come from a landing in which a
maintainer's fix carried each of them and the account's branch carried none.

- **Negative assertions.** "Spawn without a name throws" proves enforcement; "spawn with a name works"
  passes on a runtime with no enforcement at all. An assertion driven through a wrapper stayed green
  with the check it names removed, and only a direct one caught it.
- **A control run against the built artifact.** Strip the change out of what the test runner loads,
  leave everything else, and record which tests fail. A test script that loads the previous build has
  not seen an unbuilt edit. The folder records the control as a command that can be rerun, the tests
  that then fail, the commit and the date. The control runs at every layer the plan names.
- **Red on base, then green, then mutations.** The new test runs on `<base>` first and fails there
  for the reason the issue names; a test that never ran red proves nothing. Then it passes on the
  branch. Then each named mutation, a hand edit that removes or inverts one guarantee the change
  adds, is saved with `git diff > <name>.patch`, run, and undone with `git apply -R <name>.patch`;
  each must turn a test red, and one that does not names a missing test. No mutation tool is needed.
  The ticket's evidence folder holds the round: `evidence/<date>/<TICKET>/rN-plan.md`, `rN-red.log`,
  `rN-green.log`, `rN-mutations.log` (each patch, the test it turned red) and `pr-body-rN.md`.
- **The area suite on the branch and on plain upstream**, both numbers reported. The area suite is the
  suites, at every layer the plan's test table names, that hold the tests of the files the branch
  changes, and the folder guide names each with its command. A failure that reproduces on untouched
  upstream is excluded from the gate with a companion check that asserts it still fails without the
  fix and passes with it. Check any failure against plain upstream before spending an hour on it.
- **Layers.** A defect that crosses threads, processes or a deployed configuration gets an
  integration test beside its unit tests, in the target's own integration harness. The branch shipped
  unit tests alone, because the area suite was then defined as the unit-test directory.
- **Mechanism.** A test exercises the mechanism the issue claims. A synchronous test cannot validate a
  cross-thread race: the branch's one worker thread set up a zombie and nothing raced, where the
  maintainer's suite started eight workers on one stale record.
- **Evidence becomes a test.** A harness that proved the defect is ported into the target's tests, or
  `plan.md` says why it cannot be. A race harness and a container script both proved the defect and
  stayed in the evidence folder. A ported test fails on base in N of N runs with N recorded, or is
  made deterministic: one run of a race that shows in a quarter of trials catches it about a quarter
  of the time.
- **Placement.** A test sits where every CI leg that runs the code it covers collects it, which the
  placement gate checks (`quality.md`). The branch's test sat in a directory the Windows leg does not
  collect, so its Windows path had a test no Windows leg ran; the maintainer's first commit did the
  same and a later one moved it.
- **Platform legs.** Each leg that runs the change runs before filing, or is named as not run with the
  reason, and whether a leg is required does not decide whether it runs. The maintainer's fix merged
  with its Windows unit job failing two of its own tests, a leg the target does not require. A Linux
  leg this machine skips runs in Docker through the Soak operator. Without a host for a leg, the folder
  and the body say "placed on the leg, not run there", which is not a pass.

A coverage claim names the branch, commit, platform and image that ran, and names as not run what the
target's CI covers and the local gate did not. A suite is not a deployed configuration, so a change
touching process lifetime or locks also runs the way a customer deploys it, and the assertions that
run makes become the integration test.

Reduce, do not accrete. When a fix takes several attempts, delete the machinery from the attempts
that did not work: revert each piece, rerun the binding test at volume, and keep only what fails
without it.
