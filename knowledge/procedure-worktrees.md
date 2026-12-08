---
summary: "Which checkouts are worked, how worktrees, branches and commits are made, and the folder layout."
load_when: "creating a worktree, committing on a branch, or opening a folder"
---
# Worktrees, the branch and the folders

## Worktrees

Since the owner's decision of 2026-10-05 two kinds of checkout are worked. A target's checkout, at
`<clone_root>/<org>/<repo>` (the workspace's `clone_root:`, else `$DEVELOPERCREW_CLONE_ROOT`, else
`~/src`), holds reproductions, an issue's failing test before its text
goes into the issue, and the issue branches made before that date, which are frozen. Its remote
`upstream` fetches only, behind a push URL that cannot resolve and names no account. A product's
repository, `<product>`, wherever the owner keeps it (in the working directory or at a path the
owner gives), is where the account's code is written now, and each change gets a worktree inside
it, cut from its `main`.

Since the owner's ruling of 2026-12-04, which replaces that of 2026-11-20, a worktree lives beside
its repository, at `<repo>.worktrees/<name>` (crewkit 0.24.0, `crewkit.machine.worktrees`). Never inside the
repository (`.claude/worktrees/`, `.worktrees/`): there linters, test runners and indexers read it as
a second copy of the code, Node resolves packages through it, and deleting the repository deletes it.
Never in a folder shared across repositories (one `wt/` for everything): there nothing says whose it is, and
on 2026-12-04 that folder held 28 worktrees from a dozen repositories, five of them with unsaved work.

A subagent launched with isolation `"worktree"` (the Agent tool's `isolation: "worktree"`, a Workflow
agent's `isolation: 'worktree'`) gets one at `<repo>.worktrees/<name>` through crewkit's
`WorktreeCreate` hook, on a branch `worktree-<name>`, with the name the harness picks. The hook cuts it
from the session checkout's current HEAD, so the session's checkout is on the base before the launch;
when it is not, the agent makes the worktree from `main` itself. For any other repository the agent
makes it itself, on the branch the brief names:

    git -C <checkout> fetch upstream
    crewkit worktree add <checkout> <slug> --detach --base <base>
    crewkit worktree add <product> <slug> --branch <branch> --base main
    crewkit worktree list <product>
    crewkit worktree prune <product>          # shows the plan; --yes on the Lead's word

- Nothing goes in the repository's `.gitignore`: the worktree is outside it.
- A worktree is removed when its stage closes, unless it holds the result: `crewkit worktree prune`
  removes only those with no changed file and no commit that exists nowhere else, and never forces.
- A worktree made inside a repository before 2026-12-04 moves beside it with `crewkit worktree move
  <repo>`, which keeps its link to the repository.
- With Claude Code's sandbox on, a sandboxed command writes only inside the working folder, so a
  worktree beside it needs the parent folder in `sandbox.filesystem.allowWrite`.

- A `node_modules` symlinked from another checkout resolves what that checkout installed, so a gate
  run wants a real install. `npm ci` through the symlink empties the install it points at, which other
  worktrees share (read in npm's source, not run), so run `test -L node_modules && rm node_modules`
  first.
- Diff against the base with three dots, `git diff main...HEAD`; two dots names the base's new files
  as the branch's.
- A commit or rebase stamps the checkout's `user.name` and `user.email` and the current zone, so it
  runs with `TZ=UTC`. When the author a commit would carry differs from the workspace's record, stop
  and report. In a repository other sessions also work in, nothing writes `user.*` to its config,
  which every worktree shares: the author goes on the one command (`target-harness.md`, Author per
  target).
- Worktrees of one repository share its refs, its stash and its config. `git stash` pushes and pops
  one stack for every session, so it is never used; `git checkout <ref> -- <path>` overwrites
  uncommitted work with no undo, so it is never used on a tree that may hold any.
- On a target with its own lane tool, that tool opens the worktree, not the commands above
  (`target-harness.md`, Using the target's own tooling).
- On a conflict, run `git rebase --abort` and report the files; resolving one is a unit of its own.
- A conflict-free rebase proves nothing about base code the branch dropped, so read the three-dot
  diff for removed lines and rerun the control.
- A frozen issue branch is never rebased. Re-reading and rebasing after every upstream move had taken
  a large share of the crew's commits in its first week, for branches no maintainer read.

## The branch and its commit

A product branch is cut from the product's `main` and merged only after the release gates pass, so
the gates have a base to fail on. Everything on it is public once it reaches GitHub, and nothing is
pushed without the owner asking.

- Subject style is measured from the repository's log. This counts conventional prefixes among the
  last 300 subjects; where they are the minority, the subject is a plain sentence:

      git log --format=%s -300 --no-merges main | grep -cE '^[a-z]+(\([^)]*\))?!?: '

- Author, committer and tagger are the recorded author, dates at +0000, no session trailer
  (`acting-account.md`). Fixtures use neutral names.
- Stage by path. Never `git add -A`, `git add .` or `git commit -a`.
- Figures come from git, never from editing: `git diff --numstat main...HEAD` for sizes and
  `git log -1 --format=%B` for a message. Guides once described a tip since amended.
- A code comment runs at most two lines.

## The issue folder

The folder is the record, at `<target>/<slug>/` in the workspace.

- `issue.md` is what gets filed, to the bar in `issue-body.md`, with the failing test in it as code.
- `context.md` is the context brief the issue's upstream design section comes from.
- `check.json` is what the target's checker reads.
- `AGENTS.md` is what a session needs to pick the folder up cold.
- `evidence/<date>/` holds captured output behind a claim, the failing test's runs included. It is
  read for secrets and home paths, then tracked.

A folder made before 2026-10-05 also keeps `plan.md`, `commit-message.md`, `branch.patch` and
`pull-request.md` of its frozen branch, and its two equalities with the branch are no longer kept.

`<base>` in a command is the ref a lane branches from and diffs against: `vcs.base` in the
workspace's `state/workspace.yaml` (such as `origin/dev`) when set, else upstream's default branch, read
and not assumed: `git -C <checkout> symbolic-ref --short refs/remotes/upstream/HEAD` prints it (run
`git remote set-head upstream --auto` once if it fails).

`check.json` fields: `slug` and `title` (the directory name and the issue's H1); `watch`, the upstream
paths the issue describes, on which the checker reports new commits; `search`, terms to search
upstream's issues for; `issue`, `epic` and `related`, issue numbers, with `related` subtracted from
search hits; `pullRequest`, once one exists; on a product change, `designVerdict`, where `owner`
waits on the owner and `null` blocks the build; and, in the frozen folders only, `branch`,
`worktree`, `verifiedAgainst` and `verifiedOn`, which nothing restamps. A `verifiedAgainst` of
`null` prints as never verified and blocks filing.

## The product change folder

At `<target>/products/<slug>/` in the workspace, since a product's own repository reads as
an ordinary open-source package: `context.md`, `plan.md`, `framing.md`, `parity.md`, an
`evidence/<date>/` for the gates' and soaks' output, and a `check.json` holding `designVerdict`,
`parityPatchId` and `reviewRounds`, which the target's checker does not read.
