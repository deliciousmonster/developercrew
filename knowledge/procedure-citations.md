---
summary: "How a citation is re-read by symbol at a named commit, never shifted by an offset or restamped."
load_when: "citing upstream code, or re-reading citations after upstream moves"
---
# Citations

A citation is re-read by finding the symbol the sentence names in the file at a named commit, never
shifted by an offset and never restamped after a clean rebase. Two re-verifications once said each
citation still landed, and the next found them wrong at those same commits, one 46 lines off
throughout.

    git -C <worktree> show <commit>:<path> | grep -n '<symbol>'
    git -C <worktree> show <commit>:<path> | wc -l

Every form is searched: a full path (`security/loader.ts:1135`), a shorthand inheriting the path
(`:1078`) and a bare filename (`loader.ts:1054`), in `issue.md`, `plan.md`, `AGENTS.md` and
`commit-message.md`. The file length is checked too, since a citation past the end reads as
unchanged, and a commit message prefers no line number. The folder guide records each re-read as a
table of what the citation was and what it is at the named commit; `verifiedAgainst` and
`verifiedOn` in `check.json` are stamped only after every citation is re-read. A citation in
`commit-message.md` is reported rather than edited, since that file must equal the branch's message.

Since the owner's decision of 2026-10-05 the issue folders are frozen: nothing re-reads their
citations, stamps `verifiedAgainst` or rebases their branches, and the upstream check reports no
drift for them. Re-reading after every upstream move had taken a large share of the crew's
commits in its first week, two of them after the issue they served had closed. A new issue cites by
symbol or heading at a named commit, as `UPSTREAM-PRACTICE.md` does, so its text stays true as
lines move, and a product change's `context.md` cites the upstream APIs it calls the same way.
