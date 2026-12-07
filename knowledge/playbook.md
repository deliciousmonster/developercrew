---
summary: "Each stage of both tracks: its status, entry, who acts, what is recorded and its exit."
load_when: "starting or closing a stage, or deciding which stage comes next"
---
# The playbook

Two tracks share a target, its intake and its checkout, the owner's decision of 2026-10-05. On the
issue track the account files defects for the maintainers to fix; on the product track it builds,
releases and markets its own plugins and apps for the target. Each stage says what lets it start,
who acts, what is done, what is recorded and where, and its exit. A target's `INTAKE.md` overrides
any default here.

The decision followed a landing: a maintainer's agent fixed one of the account's issues and took
nothing from the branch the account had rebased beside it for days, and the folder's guide had
filled with that upkeep. The account now writes code only for its own products, and an issue
carries what a maintainer's agent needs to write the fix.

An issue whose reproduction stops failing at the tip goes to Close. A product change that fails a
gate, a soak or a review round goes back to Design and build. A target past Fork with no
`UPSTREAM-PRACTICE.md` goes back to Fork for its engineering intake first.

## 1. Identify

**Starts:** the owner asks for a target, or work on one turns up a finding. **Who:** the Scout reads
and drafts, the Lead checks each answer against its source, and the owner chooses the target.

Choose the company by who pays and for what. The product is the software, the software is open
source, and customers pay for something beside it, such as a managed cloud or an enterprise tier; a
defect in what they run is a defect in revenue, and a plugin they need is a product. Favour the
subsystem the team is visibly investing in and the path a paying customer walks. The reliable way
in is to ship something on the product, so a defect arrives with its reproduction. Rank by blast
radius and by silence, and prefer a defect with a measurement. Before a finding becomes a folder,
search upstream by behaviour, in what has merged as well as what is filed, and classify it by the
target's security policy. A vulnerability never goes to the public tracker; it goes to the owner as
a survey, and nothing about it is sent until they name the channel and the sender.

- **Recorded:** `<target>/INTAKE.md`, a folder per finding with its `check.json`, a row in the
  target's guide.
- **Exit:** the target folder has its `CLAUDE.md`, `AGENTS.md` and sourced `INTAKE.md`.

### The intake sheet

`<target>/INTAKE.md` answers these before the first filing, each from a file and line at a named
commit, or from an issue or pull request number. An answer with no source is unknown, never a rule.
Licence, CLA and sign-off. Whether an issue must come first, and whether its form asks intent to fix.
Required fields, where vulnerabilities go, and which forms apply a label, since an outside author
cannot set one. Reviewers and bots, and whether a bot or an agent picks up issues. Release targeting,
what is declined, house style, where user docs live, and the range of first maintainer response
times, with sources. The pull-request answers are recorded too, for the day a maintainer asks for
one: the template, any gate on the body, the merge methods, and whether force-pushes are welcome
during review.

## 2. Fork

**Starts:** a target is chosen. **Who:** the Scout clones, builds and runs the baseline with the
Engineer's language profile; the Lead reads the remotes back. The owner creates any fork, since an
agent never registers anything, and a new target needs none: no branch goes to one unless a
maintainer asks for a pull request and the owner decides to offer it.

    git clone --origin upstream https://github.com/<org>/<repo>.git <checkout>
    git -C <checkout> remote set-url --push upstream DO-NOT-PUSH-upstream-is-read-only

When the owner does create a fork, add it as a remote named `fork` and point
`remote.pushDefault` at it, so a bare push can never reach upstream. GitHub opens a pull request only
within one fork network, so a fork made by import or copy instead of GitHub's fork button can never
open one against upstream.

    git -C <checkout> remote add fork https://github.com/<account>/<repo>.git
    git -C <checkout> config remote.pushDefault fork

- **Recorded:** in the target's guide, the remotes and a baseline run of the area suites on
  untouched upstream with commit, date and platform; then the engineering intake below.
- **Exit:** `git remote get-url --push upstream` prints the placeholder; the baseline is written
  down; `UPSTREAM-PRACTICE.md` and its JSON are written and sourced; the target's checker runs.

### The engineering intake

After the baseline, the Scout writes `<target>/UPSTREAM-PRACTICE.md`: how upstream engineers a change
(`upstream-practice.md`). Both tracks read it: an issue names the notes and primitives that apply,
and a product change is held to what upstream's own engineering would carry. Each answer cites a
heading or symbol at a named commit, and one with no source is unknown.
`<target>/upstream-practice.json` lists the cited files for the checker and the legs for the
placement gate.

## The issue track

No fix branch, no rebase and no pull request, unless a maintainer asks for one; the owner then
decides by survey whether to offer it.

### 3. Reproduce

**Starts:** a finding from Identify, or a defect a product's build or soak turned up. **Who:** the
Scout reproduces; a fresh Scout reruns the reproduction from its command alone; the Cartographer
writes the context brief; the Scout writes the failing test.

Reproduce on untouched upstream at the tip with a command anyone can rerun. Write the failing test in
upstream's own harness, in a scratch worktree at the tip, at the path where the CI legs that run the
code collect it, and record that it fails in N of N runs. Commit nothing; the test's text goes into
the issue (`issue-body.md`).

- **Recorded:** the folder: `check.json`, `AGENTS.md`, `context.md`, the evidence and the first
  `issue.md`.
- **Exit:** a second Scout has reproduced it, and the failing test fails at the tip as recorded.

### 4. File the issue

**Starts:** Reproduce's exit, `issue.md` at the issue bar, the Editor's issue-quality read passed,
and the owner asking for this filing. **Who:** the Scout prepares the filing; the Lead files it under
the acting account, re-read against the record first.

In one sitting: run the target's checker and read **Since the last check**; rerun the failing test
at the tip, and go to Close if it passes; search again for a duplicate by behaviour; re-read the
acting account against the record; file, with `issue.md`'s H1 as the title and
the rest as the body, through the target's form route where `INTAKE.md` names one; set `issue` in
`check.json`.

- **Recorded:** `issue` in `check.json`, and a dated row in the folder guide: the URL, the commit
  checked, the acting account.
- **Exit:** the issue is open.

### 5. Watch

**Starts:** the issue is open. **Who:** the Scout runs the upstream check on its timer
(`procedure-checker.md`); the Correspondent drafts replies, which the owner sends; the Editor reads
each draft cold.

- **A question:** answer from the folder; what it cannot support is called unknown, or measured
  first.
- **A request for a pull request or a rebase:** the owner decides by survey. A frozen branch is not a
  ready one: it is brought to the product track's bar before anything is offered.
- **A maintainer going quiet:** nothing is posted. Past the response time `INTAKE.md` records, the
  owner decides on one short follow-up.
- **Upstream fixes it:** the Scout records the landing and scores it (`benchmark.md`), proposing
  edits to the target's `UPSTREAM-PRACTICE.md` and to the crew's knowledge. What the fix leaves out
  is a new finding, not a review: the account reviews no one else's pull request.
- **Recorded:** the folder guide, a dated row per comment and the benchmark row.
- **Exit:** the issue is closed.

### 6. Close

**Starts:** the fix has merged, or the reproduction no longer fails. **Who:** the Scout re-tests; the
Lead comments only when the owner asks.

Re-test on the first release carrying the fix, and comment only if the defect still reproduces, with
the release and the commands. A workaround a product carried is dropped once its supported range
includes that release. Nothing retires a folder from the checker.

A frozen branch's worktree and local branch are removed at close (`git worktree remove`, then
`git branch -D`); its branch on a fork is deleted only when the owner asks.

- **Recorded:** the folder guide's last row: the release carrying the fix, the re-test, the date.
- **Exit:** none; the folder is the record.

## The product track

The account's own plugins and apps for the target (`products.md`). The bar a maintainer's own fix
would meet holds them (`maintainer-parity.md`).

### 7. Product intake

**Starts:** the owner names a product, or the Scout's reading turns up a need. **Who:** the Scout
reads and drafts; the Lead checks each claim; the owner chooses by survey.

What the target's users need, from upstream's issues, discussions and documentation and from what
the account's own soaks and products ran into: each need with its sources, who it serves, the
upstream APIs a product would call, the licences of anything it would ship, and what exists already.

- **Recorded:** draft questions for `sdlc/interview.md`; the Lead runs the interview and drafts
  `sdlc/requirements.md` (`draft_requirements`), then `sdlc/design/` and `sdlc/development.md` once each gate
  before is approved. `developer sdlc guide` has the process; no dated plan or `PLAN.md` is kept.
- **Exit:** the owner has chosen what to build, in order, and approved the requirements (G1).

### 8. Design and build

**Starts:** the owner's choice. **Who:** the Cartographer writes the context brief; the Engineer
writes `plan.md`; the Reviewer gives it a design pass; a fresh maintainer proxy gives the framing
review, and code starts only once the project's design is approved (G2) and the framing is `sound`
or the owner's word is recorded; the Cartographer answers
whether each helper exists; the Engineer builds on a branch in a worktree of the product's
repository; Reviewers run the adversarial, quality and operator-experience lenses and the skeptic's
reproduction in rounds until one reproduces nothing; the Cartographer sweeps for repeats across the products.

- **Recorded:** `<target>/products/<slug>/`: `context.md`, `plan.md` and `framing.md` before any
  code, then the review rounds.
- **Exit:** a round reproduces no must-fix.

### 9. Gate

**Starts:** Design and build's exit. **Who:** the Reviewer runs the release gates and the second
opinion; the Soak operator runs the platform legs; a fresh maintainer proxy writes `parity.md`.

The quality gates, `fails-on-base`, `test-layers`, every platform leg the product's CI runs, the
second opinion where its key file exists, and `parity.md` (`products.md`).

- **Recorded:** each gate's command and exit, `parity.md`, and each leg's result.
- **Exit:** every gate exits 0 and `parity.md` holds at the branch's patch id.

### 10. Soak

**Starts:** Gate's exit. **Who:** the Soak operator, on the pack that would publish, on stock upstream
in the configuration a user deploys, for the length the target's guide sets (`procedure-soak.md`).

- **Recorded:** a tracked evidence directory with the run and what it does not prove.
- **Exit:** the run passes on its underlying columns.

### 11. Publish

**Starts:** Soak's exit and the owner asking for this release by name. **Who:** the Release manager
prepares the version, the pack's sha256 against the soaked pack's, the pack listing and the CI
log read; the Lead pushes the tag that makes CI publish.

- **Recorded:** the release notes and a dated row in the target's guide.
- **Exit:** `npm view <package> dist-tags` shows the version.

### 12. Market

**Starts:** a release is published or about to be. **Who:** the Advocate drafts; the Editor reads
cold; the Lead posts only what the owner asks for by name.

READMEs, package metadata, documentation pages, release notes and announcement drafts, every claim
naming the soak or test run behind it. Filed issue text never markets a product.

- **Recorded:** each draft with its sources beside the product change's folder.
- **Exit:** the owner has the drafts.
