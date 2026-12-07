# Quality gates

    uv run developer gates all --profile <language> --dir <worktree> --base upstream/main
    uv run developer gates deps --profile <language> --dir <checkout>

`all` runs the comment, length and duplication gates; `deps` reads the network and runs by name.
With `--base`, a gate reports only what the branch brings, working tree included. When jscpd is on
the path (`--jscpd on|off|auto`), the duplication gate uses it, and a built-in token-window hash
otherwise; the jscpd path hasn't run here. Exit 0 is a pass, 1 a finding, 2 a missing profile or
checkout. Who runs them and when is in `knowledge/quality.md`.

    uv run developer gates placement --practice <target>/upstream-practice.json --dir <checkout> \
      --base upstream/main [--head <ref>] --plan <target>/<slug>/plan.md

On product branches two release gates run, `uv run developer gates fails-on-base` and
`uv run developer gates test-layers`, owned by the Reviewer, with `developer second-opinion` beside
them. If one of them didn't run, the `release_gates` task records it as not run.

`placement` takes no profile and stays out of `all`. It lists each test file the branch adds and
each test the plan's front matter names, with the CI legs `upstream-practice.json` says collect it.
With `--plan` missing, or a plan that has no `tests` block, it exits 2. Exit 1 comes on any of these:
no leg collects a test; no leg on a system the plan's `ci` list names collects it; or the diff names a
system in code outside the test directories, as `process.platform === 'win32'` does, and no leg on
that system collects an added test.

For that last rule, a system counts only when one of its legs collects a tree of tests rather than
named files, and the patterns that name one can be replaced per target
(`knowledge/upstream-practice.md`). Given `--head`, the gate reads a commit without checking it out.
It reads where a test sits, never whether it passes there.

    uv run developer gates fails-on-base --repo <checkout> --base upstream/main --head <ref> \
      [--test-cmd "<cmd>"] [--tests <glob>]... [--plan <plan.md>] [--practice <file>] [--setup "<cmd>"]...

The `fails-on-base` gate makes a temporary worktree at the merge base of `--base` and `--head` and
checks out only the head's versions of the test files the branch adds or modifies. In it, `--setup`
steps run in order and then the test command once per test file, and the gate repeats that in a
worktree at the head. If a test file passes on the base it proves nothing, and if it fails at the
head it's broken; either is exit 1. No changed test file, a failed setup step or a malformed command
is exit 2.

Test files are those matching `--tests`, the paths in the plan's `tests` block, or `tests.collect` in
`upstream-practice.json`, and `**/*.test.*`, `**/*.spec.*`, `**/*_test.*` and `**/test_*.*` when
none is given. By default the command is `node --test`; it takes the file at `{file}` or at its end,
and runs without a shell: quotes group words, nothing expands, and `&&` is refused, so each build step
is its own `--setup`. Each failure is reported by its exit and its first stderr line (or first stdout
line when stderr is empty), never its argv. On every path out, an interrupt included, the worktrees
are removed.

    uv run developer gates test-layers --repo <checkout> --base upstream/main [--head <ref>] --plan <plan.md>

The `test-layers` gate reads the `layers` list of the plan's front matter, each layer a `name` and a `path`
glob or list of globs, and exits 1 when the diff adds lines to no file under some layer; a plan with
no `layers` list is exit 2. It reads where tests were added, not what they assert.
