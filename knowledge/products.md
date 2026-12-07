---
summary: "The product track: the account's own plugins and apps from intake to publish, and a target's own promotion chain."
load_when: "working a product-track task"
---
# Products

The account's own plugins and apps for a target, which it authors, gates, soaks, publishes and
markets under its name: on the first target, a Datadog agent binary, guarded binary sidecars for
other observability agents, and ETL and sync connectors. The owner set this track on 2026-10-05,
when they moved the account's code out of upstream fixes and into its own products. The practice
repository's `PLAYBOOK.md`, The product track, has the stages and `PROCEDURE.md`, Products, the
procedure.

## Where the work lives

What the owner wants delivered, its requirements, design and tasks live in the workspace's SDLC
deliverables, `sdlc/brief.md` to `sdlc/development.md`; `developer sdlc guide` prints the process and
`developer sdlc status` the stage. Each product is its own repository, read as an ordinary
open-source package, so each change's plans, reviews and evidence stay in the workspace under
`<target>/products/<slug>/`: `context.md`, `plan.md`, `framing.md`, `parity.md` and a `check.json`
with `designVerdict`, `parityPatchId` and `reviewRounds`. `sdlc/design/` says what the components are
and how they meet, reviewed by the owner; a slug's `plan.md` says how one change is made safe,
reviewed by the Engineer's peers, and cites its `sdlc/design/<component>.md` and REQ ids without
restating them. A change is a branch in a worktree of the product's repository, cut from its `main`
and merged only after the release gates pass, so the gates have a base to fail on.

## The bar

The bar a maintainer's own fix would meet holds the products (`maintainer-parity.md`): design before
code with its failure semantics, the test layers the change needs, every platform leg the product's
CI runs, and tests that fail on the base. A maintainer's fix the practice compared itself against
was written by one vendor's agent and reviewed by two others', where every review of the account's
own branch had run on one model family; hence the second opinion.

- `uv run --project <crew> developer gates all --profile <language> --dir <worktree> --base main`, the quality
  gates.
- `uv run --project <crew> developer gates fails-on-base`: each test the branch adds fails on `main`.
- `uv run --project <crew> developer gates test-layers`: the test layers the plan names are in the branch.
- `uv run --project <crew> developer second-opinion`: a review on a second model provider when its key file exists
  under `~/.config/developercrew/`, and a line saying it did not run otherwise.

The two named gates and the second opinion are registered in `src/developercrew/config/tools.yaml`. A gate that
did not run is recorded as not run, which is not a pass. The Reviewer owns both gates, and a product branch passes them before release.

## Upstream APIs

`context.md` names each upstream API the change calls, by symbol at a commit, and the target's
`product-apis.json` in the workspace lists the upstream files behind them, which the
target's checker watches. An upstream change on one of those files goes to the Lead for a retest of
the products it names. A defect the build or a soak turns up in the target goes to the issue track,
and a workaround the product carries for it names the issue, to be dropped once the fix ships.

## Releases and what is said about them

A release publishes from CI on a tag, from the pack that was soaked, after the release gates, the
parity review and the soak (`procedure-soak.md`). The Advocate writes the README, the package
metadata, the documentation pages, the release notes and any announcement. Every claim in them names
the soak or test run behind it, as a tracked evidence path or a CI run, and a claim with no run behind
it is cut. A README and package metadata ship with the release; an announcement anywhere else is an
outbound act the owner asks for by name.

## A target's own promotion chain

Some targets promote their own builds through a chain of branches and gates, such as a lane into a
development branch and that into main, with a release cut only from main. Where a target has one,
the Release manager reads it from the target's documents at the commit in use and follows it: no
push past a stage, no release from a branch the chain does not release from, and a gate's verdict
read by the exact commit it ran on. A product the account publishes for such a target pins the
target releases it ran against, and records the target's interface version (an ABI or interface
hash, a component world's semver) beside the soak that proved it, since a host may refuse a
component built against another.

Where the target keeps an acceptance matrix, the Release manager reads its verdict for the commit the
product ran against, and the release notes name the cells the product's soak covered; a cell the
soak did not run is not claimed (`target-harness.md`, Promotion chains and acceptance matrices).
