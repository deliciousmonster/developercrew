---
summary: "The per-target upstream checker, its three-hourly timer, and how its report is read."
load_when: "woken by the timer, running drift_check, or reading a target's state/STATUS.md"
---
# The upstream check

Each target has a checker, `<target>/check.mjs` in the workspace. It fetches upstream in a
borrowed worktree and, for each issue folder, reports the issue's state and comment count, the
upstream commits since the last run on the files the folder describes, and upstream's issues that
match the folder's terms minus the numbers it already cites. It also reads two watch lists as rows of
their own: `<target>/upstream-practice.json`, the files `UPSTREAM-PRACTICE.md` cites, and
`<target>/product-apis.json`, the upstream files behind the APIs the account's products call, each
with the APIs and the products it touches. It writes `state/last-check.json`, the baseline, and
`state/STATUS.md`, which opens with **Since the last check**; that delta is the part to read, and
the rest is standing state.

Since the owner's decision of 2026-10-05 the issue branches are frozen, so the checker reports no
branch state, no "needs rebase" and no citation drift. Its limits, read from the code: a failed fetch
is swallowed, so a report can be against the cached ref without saying so; nothing tracks a pull
request; a commit counts as new when it lies between the last run's tip and this one's, so the first
run reports none. The upstream slug and default branch are written into each target's copy.

The check runs every three hours from a timer the Lead owns. A session timer dies with its session
and expires after seven days, so the Lead checks at the start of a session whether one is live and
recreates it from the cron expression and prompt the target's guide records. A job id is never
written down, since one went stale within a day. A timer made before 2026-10-05 carries a prompt
that asked for rebases and citation re-reads, and is replaced.

On each run, report only what appears under **Since the last check** that matters now: issue state
changes, new upstream issues or commits relevant to the filed issues, and upstream changes that
touch the APIs the account's own plugins and apps use. If nothing matters, say so in one line. A
move in a file `UPSTREAM-PRACTICE.md` cites goes to the Scout to re-read the rows that cite it, and a
change to a product API goes to the Lead to brief a retest of the products it names. Nothing is
rebased, re-cited, restamped, filed, commented, opened or pushed from an upstream check.

A second target gets its own checker by copying `check.mjs`, setting its upstream and default branch,
and running it once; it exits 2 until a folder's `check.json` names a checkout that exists. Text
written at the target level, such as a pinned commit in `INTAKE.md`, goes stale with nothing
watching it, so the Scout re-reads it at each stage close.
