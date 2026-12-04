# Carry an issue

Follow `<crew>/src/developercrew/config/tasks.yaml` along the issue track, in its order and with each task's exit:
`open_issue_folder`, `context_brief`, `write_failing_test`, `write_issue`, `issue_quality` and
`prepare_issue_filing`. No task on this track makes, rebases or pushes a branch: the failing test is
written and run in a scratch worktree, and its text goes into `issue.md`. `issue_quality` returns the
issue to `write_issue` until it carries every part `knowledge/issue-body.md` names. If the target has
no `UPSTREAM-PRACTICE.md`, run `engineering_intake` first. Stop at `submit_issue`: that waits on the
owner naming it. After filing, `drift_check` and the Correspondent watch the thread; a request for a
pull request goes to the owner as a survey. When upstream fixes it, `record_landing` and then
`benchmark_issue`.
