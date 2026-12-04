---
summary: "The quality gates, who runs them, and how a gate's result is read."
load_when: "running or rerunning the gates, or reading a gate's verdict"
---
# Quality

## The gates

`developer gates` in the crew repository runs the quality gates against a checkout with a language
profile. The Engineer runs them before handing work back, the Reviewer reruns them in the quality
lens, and the Lead reruns them before integrating. They exit 0 on a pass, 1 on a finding and 2 when
something they need is missing, and each finding prints its file, line and rule.

    uv run --project <crew> developer gates all --profile <language> --dir <worktree> --base <base>
    uv run --project <crew> developer gates deps --profile <language> --dir <checkout>

With `--base`, a gate reports only what the branch brings: a comment run that touches an added line,
a file or function the branch adds over its limit or grows past it, and a duplicate one side of which
the branch added. Upstream's own code is upstream's. Without `--base`, the whole tree is read, which
is how the account's own repositories are gated.

- **comments:** a run of comment lines longer than the profile allows, two by default. Doc comments
  may carry their own limit in the profile. Directives the profile lists, such as a build tag or a
  lint suppression, do not count.
- **lengths:** a file or a function over the profile's limit.
- **duplication:** a window of the profile's minimum token count that appears twice, with comments
  and whitespace set aside. jscpd is used when it is installed and the built-in token-window hash
  when it is not.
- **deps:** the profile's outdated and audit commands, which read the registry. With `--base` it runs
  only when the branch changes a manifest the profile names. A tool that is not installed is
  reported as unavailable, not as a pass. `all` leaves it out, since it needs the network; run it by
  name.

A gate pass is necessary and not sufficient; it does not read design, and the maintainer proxy's
framing and parity reviews read what no gate can (`maintainer-parity.md`).

- **placement:** whether the CI legs that run the code collect each test the branch adds, from the
  target's `upstream-practice.json` and the `tests` block of `plan.md`'s front matter. It takes no
  profile and stays out of `all`:

      uv run --project <crew> developer gates placement --practice <target>/upstream-practice.json \
        --dir <worktree> --base <base> --plan <target>/<slug>/plan.md

  A plan's tests block lists each test with `ci`, the operating systems whose legs must collect it;
  a missing `--plan` or a plan without the block is exit 2. When the diff names a system in code
  outside the test directories, each added test also needs a leg on that system that collects a
  tree of tests. The gate reads where a test sits, never whether it passes there.
- **fails-on-base:** whether each test file the branch adds or modifies fails on the base with only
  the test changes applied and passes at the head. It builds both sides in temporary worktrees and
  removes them on every path out:

      uv run --project <crew> developer gates fails-on-base --repo <worktree> --base <base> --head <branch> \
        --setup "<build step>" --test-cmd "<runner> {file} <filter>"

  A test that passes on the base proves nothing and fails the gate, as does one that fails at the
  head; no changed test file is exit 2. Each `--setup` and the test command run without a shell, so
  a suite that loads a build gets the build as a setup step, which is the control's rule that a test
  runs against the built artifact.
  One run per side is not N of N for a race; rerun the gate for that.
- **test-layers:** whether the diff adds a test under each layer the plan names. The plan's front
  matter carries a `layers` list beside its `tests` block, with globs quoted, since YAML reads a
  leading `*` as an alias:

      layers:
        - name: unit
          path: "unitTests/**/*.test.js"
        - name: integration
          path: ["integrationTests/**/*.test.ts", "integrationTests/**/*.test.mjs"]

      uv run --project <crew> developer gates test-layers --repo <worktree> --base <base> --plan <target>/<slug>/plan.md

  A layer the diff adds no lines under is exit 1; a plan with no `layers` list is exit 2. The layers
  are the ones the framing review asks for (`procedure-test-coverage.md`, Layers); the gate checks
  that each got a test, not that the test exercises the mechanism.

- **fails-on-base** and **test-layers**, the release gates: `uv run --project <crew> developer gates fails-on-base` checks that
  each test a product branch adds fails on the product's `main`, and
  `uv run --project <crew> developer gates test-layers` that the test layers the plan names are in the branch. The
  Reviewer owns both, and a product branch passes both before release. They exist because the maintainer's fix the
  practice measured itself against carried an integration test layer the account's branch lacked
  (`maintainer-parity.md`), and a test that passes on the base proves nothing
  (`procedure-test-coverage.md`).
- **second opinion:** `uv run --project <crew> developer second-opinion`, held by the Reviewer and the maintainer
  proxy, reviews on a second model provider when its key file exists under
  `~/.config/developercrew/`, and otherwise reports that it did not run (`products.md`).

## The failure-semantics lens

For the plan before code and for every review round after it. Each rule is a miss a maintainer's
fix did not make.

- **Unknown is an outcome of its own.** A probe that cannot answer, a permission error included,
  authorizes no signal, removal, second holder or spawn. A branch read every error from a liveness
  probe as a dead process and replaced the record; the maintainer's fix raised a typed error and
  kept it.
- **Absent is a claim too.** An answer that allows a spawn or a removal is confirmed by a second,
  independent probe: an empty process listing, a platform call returning null and a missing proc
  entry each read as absent until a second probe asked the kernel directly.
- **Identity is the value the OS records, compared exactly.** A tolerance window on a local clock
  reads as unknown.
- **A destructive act re-checks identity at the act.** A wrapper that signalled by pid alone could
  signal a stranger.
- **Publication is atomic**: written, then renamed into place, never written into a file readers
  already see.
- **No lock is taken from a live owner because of its age.** A guard broken after two seconds let a
  second holder in.
- **Cleanup removes only what it owns**, and every wait has a named bound. An exit handler that
  unlinked by path removed its replacement's record.

## The quality lens

The Reviewer's second pass, after the adversarial one, on a scratch copy.

- **DRY.** Logic repeated where one function should hold it, including logic the branch repeats from
  code upstream already has.
- **SOLID, as far as it pays.** A module with more than one reason to change; an interface wider than
  its callers use; a caller that depends on a concrete detail it does not need.
- **Whether each abstraction earns its place.** One caller and no second in sight means the
  abstraction is ceremony; inline it.
- **Bloat.** Strip each helper, each branch and each test in turn, rerun the suite, and record which
  test failed. Whatever no failing test defends is deleted, or it gets the test that defends it.
  Generated code accretes defensive branches, options nobody passes and tests that assert nothing
  the runtime would not; this is how they are found. A test layer, a design note or a safeguard the
  framing review requires stays: it gets the failing test that defends it, not a deletion. The lens
  asks what to remove and the maintainer proxy asks what is missing, and the two meet in that rule.

## The independent review leg

One model family shares its blind spots: a reviewer trained like the author tends to accept what the
author got wrong. Some upstreams record it on each change, as in
`Review-Coverage: authored=codex; ran=claude,gemini; adjudicated=domain`: written by one vendor's
agent, reviewed by two others', with a maintainer deciding. The crew's author and Reviewer are both
Claude, so a branch also gets a review from outside that family before the parity review:

    uv run --project <crew> developer second-opinion --diff <branch.patch> --plan <target>/<slug>/plan.md \
      --prompts <the target's review prompts> --out <target>/<slug>/second-opinion.json

Its findings are claims. The Reviewer reproduces each `must-fix` as it does its own, and a finding
that does not reproduce is recorded as refuted, not dropped. With no key file the tool exits 3 with
`ran: false`; until the owner issues a key, the leg is recorded as not run, and nothing filed says a
second model reviewed the branch. The diff, plan and prompts go to the provider as they are.

## Reduce, do not accrete

When a fix took several attempts, the machinery of the failed ones is deleted. Measure each piece by
reverting it and rerunning the binding test at volume, and keep only what fails without it.

A language profile's diff size is a prompt to split by concern, not a cap on a design that clears the
framing review: past it, `plan.md` says why the invariant needs the lines, or the change splits. Size
breaks ties between designs and never sets the bar, a default not yet put to the owner. The file and
function limits the lengths gate checks still bind.

## Dependency upkeep

Weekly, the Release manager runs the deps gate on each of the account's packages. Each update lands as
an ordinary commit in that repository through the same gates and tests as any
other change, and nothing is published or pushed from the upkeep itself. On an upstream contribution
the deps gate runs only when the branch changes a manifest; upgrading upstream's dependencies is not
the contribution.
