# Quality gates

    uv run developer gates all --profile <language> --dir <worktree> --base upstream/main
    uv run developer gates deps --profile <language> --dir <checkout>

`all` runs the comment, length and duplication gates; `deps` reads the network and runs by name.
With `--base`, a gate reports only what the branch brings, working tree included. Duplication uses
jscpd when it is on the path (`--jscpd on|off|auto`) and a built-in token-window hash otherwise; the
jscpd path has not run here. Exit 0 is a pass, 1 a finding, 2 a missing profile or checkout.
`knowledge/quality.md` says who runs them and when.

    uv run developer gates placement --practice <target>/upstream-practice.json --dir <checkout> \
      --base upstream/main [--head <ref>] --plan <target>/<slug>/plan.md

Two release gates run on product branches, `uv run developer gates fails-on-base` and
`uv run developer gates test-layers`, owned by the Reviewer, with `developer second-opinion` beside
them; the `release_gates` task records one that did not run as not run.

`placement` takes no profile and stays out of `all`. It lists each test file the branch adds and
each test the plan's front matter names, with the CI legs `upstream-practice.json` says collect it.
It exits 2 when `--plan` is missing or the plan has no `tests` block, and 1 on any of these: no leg
collects a test; no leg on a system the plan's `ci` list names collects it; or the diff names a
system in code outside the test directories, as `process.platform === 'win32'` does, and no leg on
that system collects an added test. A system counts for that last rule only when one of its legs
collects a tree of tests rather than named files, and the patterns that name one can be replaced
per target (`knowledge/upstream-practice.md`). `--head` reads a commit without checking it out.
It reads where a test sits, never whether it passes there.

    uv run developer gates fails-on-base --repo <checkout> --base upstream/main --head <ref> \
      [--test-cmd "<cmd>"] [--tests <glob>]... [--plan <plan.md>] [--practice <file>] [--setup "<cmd>"]...

`fails-on-base` makes a temporary worktree at the merge base of `--base` and `--head`, checks out
only the head's versions of the test files the branch adds or modifies, runs `--setup` steps in
order and then the test command once per test file, and repeats that in a worktree at the head. A
test file that passes on the base proves nothing, and one that fails at the head is broken; either
is exit 1. No changed test file, a failed setup step or a malformed command is exit 2. Test files
are those matching `--tests`, the paths in the plan's `tests` block, or `tests.collect` in
`upstream-practice.json`, and `**/*.test.*`, `**/*.spec.*`, `**/*_test.*` and `**/test_*.*` when
none is given. The command defaults to `node --test`, takes the file at `{file}` or at its end, and
runs without a shell: quotes group words, nothing expands, and `&&` is refused, so each build step
is its own `--setup`. A failure is reported by its exit and its first stderr line, or first stdout line when stderr is empty, never its argv.
The worktrees are removed on every path out, an interrupt included.

    uv run developer gates test-layers --repo <checkout> --base upstream/main [--head <ref>] --plan <plan.md>

`test-layers` reads the `layers` list of the plan's front matter, each layer a `name` and a `path`
glob or list of globs, and exits 1 when the diff adds lines to no file under some layer; a plan with
no `layers` list is exit 2. It reads where tests were added, not what they assert.
