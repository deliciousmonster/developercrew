# Pursue a goal (a goal given)

The goal is the work order, such as validating every replication mode or measuring a hot path.

1. **Start from the approved requirements** (Lead): the goal is the brief, and `developer sdlc status`
   names the stage. Until G1 is approved, run `draft_requirements`: each REQ is a concrete, checkable
   item from the code and its docs; for "every mode" goals, enumerate the modes from the source
   (configuration keys, enums, CLI flags, tests) and say how each was found. The items to exercise
   are the approved REQ ids.
2. **Baseline and intake** as in **Survey the repository** (`flows/survey.md`), steps 2 and 3, if the target has none.
3. **Exercise each item**, one Workflow stage at a time: an item is done when a run shows it working
   or failing, with its command, output and the commit it ran at. A failure gets a reproduction that
   a second agent confirms (`confirm_reproduction`) before it counts.
4. **Report** a table, REQ by REQ, written as `sdlc/development.md`'s Acceptance rows: what ran, the result, the evidence path. Confirmed defects then
   go to **Carry an issue** (`flows/carry-issue.md`) for a public repository, or to the owner's report for a local target.
