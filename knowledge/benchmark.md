---
summary: "The rubric that scores the crew against each track: whether a maintainer could fix from the issue, and whether a product change clears a maintainer's bar."
load_when: "recording a landing, or scoring an issue or a product change"
---
# The benchmark

A proposal of 2026-10-05: the rubric is written, and nothing scores it yet. It measures the crew
against what each track is for. On the issue track that is whether a maintainer's fix could be
written from the issue; on the product track, whether the crew's change clears the bar a
maintainer's own change would.

## Issues: after each upstream fix lands

One row per issue upstream fixes, written by the Scout in `benchmark_issue` once `record_landing`
has the landed commit. Each column is yes, partly or no, with the line of the fix's diff, body or
tests that shows it:

| Column | Asks |
|---|---|
| Reproduction | Did the fix's tests or body reproduce the defect the way the issue's reproduction did? |
| Failing test | Did the fix carry the issue's failing test, or a test at the path the issue gave? |
| Invariant | Did the fix establish the invariant the issue named, wherever the issue said it broke? |
| Upstream design | Did the fix use the notes and primitives the issue named? |
| Not named | What the fix carried that the issue did not name: each item a miss for the crew's knowledge. |
| Time | From filing to the fix merging. |

The first row is #3000 against #2968. By the owner's reading on 2026-10-05 the fix reused the
issue's test path, its probes and its scenarios, which would score reproduction and failing test yes.
The practice's comparison records what it carried that the issue did not name: a sibling lock's
primitive, unit suites with eight workers on one stale record, an integration suite, a test placed
where the Windows leg collects it, and a design note. The issue was filed on 2026-10-02 and the fix
merged on 2026-10-04. The scored row, with each line cited, is the first `benchmark_issue` run,
which has not been done.

## Products: replaying a past defect or feature

One row per replay, written by the Reviewer in `benchmark_product`. A case is a defect or feature a
product already shipped, with the commit before it and the folder that recorded it. The crew starts
from the folder's recorded start on a scratch copy at that commit and runs to the release gates.

| Column | Asks |
|---|---|
| Gates | Each release gate's exit on the crew's output: quality gates, fails-on-base, test-layers. |
| Parity | Each item of the parity bar, met or missed, beside the same item for the original change. |
| Second opinion | Whether it ran, and the must-fix items it raised that the crew's own review did not. |
| Cost | Wall time and review rounds. |

The first case is the original Datadog plugin defect: the trace-agent was never built or spawned,
so every span was dropped without a log line, and the fix built and shipped every binary from one
descriptor list with a CI assertion that would have caught it. Choosing the cases and when to run
them is the owner's.

## Limits

A row scores one fix or one replay. An upstream fix that used the issue may have needed it less than
the row suggests, since the maintainers know their code; and a replay knows the original outcome,
which a cold run would not. Both are written beside the row.
