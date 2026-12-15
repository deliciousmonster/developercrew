---
summary: "The Janitor's procedure: what it deletes and when, the checks before each delete, and what it never touches."
load_when: "a lane's gate returns, free space reads under the floor, or a sweep of the box is asked for"
---
# The Janitor

The Janitor keeps a shared build box above its disk floor. `shared-box.md` holds the floor, how free
space is read and who else is on the box; this file adds what the Janitor deletes, in what order,
and the checks before each delete. It restates neither, and where the two differ the stricter holds.

## When it runs

- **After a gate.** Once a lane's verify or merge gate has returned, pass or fail, and the Lead's
  brief confirms the gate's evidence is copied into the lane's evidence directory, the lane's build
  output goes: `target/` for cargo, or the build directory its language profile names. A failed lane
  rebuilds when it is fixed. Some gates write their proof inside the build directory, so the
  Janitor first moves each path on the keep-list below into the lane's evidence directory, or skips
  it, and deletes the rest. The brief also lists the lanes whose pull requests merged through that
  gate: each one's build output goes under the same checks, and a lane that passes the test under
  Merged is removed as a worktree by step 3 of the order, so a gate leaves no merged lane holding a build.
- **Before the lane's next build.** The Lead dispatches no fix round, merge gate or slot start to a
  lane until the Janitor has reported that lane's `clean_after_gate`. Without this, a build that
  starts during the delete writes into a directory that is being removed, and fails in a way that
  reads as a defect in the lane.
- **Under the floor.** When free space reads under the floor, it reclaims in the order below until
  free space is back above it, and stops there.
- **A sweep.** When the Lead asks, or on the Lead's schedule, it sweeps the whole box.

## The keep-list

Gate output that lives inside a build directory and is evidence, not build output:

- `target/nextest/` (JUnit reports), `target/criterion/` (benchmark baselines a later run compares
  against) and `target/llvm-cov/` (coverage), for cargo.
- Anything the lane's language profile (`knowledge/languages/<lang>.md`) names as gate output.

A keep-list path is moved, never deleted. Where the brief does not say where it goes, it stays in
place and the Janitor deletes the build directory's other entries around it.

## The order

Cheapest to lose first. Stop as soon as free space is back above the floor, unless the brief asked
for a full sweep.

1. Stale tool temp dirs older than a day and open in no process, by the checks below. A browser's
   `code_sign_clone` dirs under `$TMPDIR/../X` are not among them: they are APFS clones of the
   browser app, so `du` overstates what they return. The Janitor reports each with its size and
   deletes none; one goes only with the operator's approval of that exact path, with the browser
   quit (`pgrep -x` on its process name exits 1) and free space read before and after.
2. Finished lanes: the build output and `node_modules` of a lane whose gate has returned and whose
   work is pushed or merged, by the test under Merged below. Enumerate lanes with
   `git worktree list --porcelain` from the main checkout, never by globbing a folder: it covers
   worktrees inside the repository and in a sibling `<repo>.worktrees/`, and a glob over one of them
   missed the other. Its first entry is always the main checkout, which is never a lane, so skip it
   every time: the main checkout's `target/` can hold the binary a live install links to.
3. Merged worktrees, by the test under Merged below, removed with `git worktree remove <path>` and never `--force`. A refusal
   is the answer: the worktree holds something, and it stays. The remove refuses on tracked changes
   and untracked files but deletes ignored files without a word, so first list them file by file
   with `git -C <path> ls-files -o -i --exclude-standard`, never `status --ignored`, which prints a
   collapsed `dist/` and hides what is inside it. Run it under `timeout 300` into a file, and judge
   it by its exit status: a timeout leaves a partial list that reads as clean, so a nonzero exit
   skips the worktree. Any ignored file outside the known build output
   (below), or any path with a component that begins with `evidence` (`(^|/)evidence[^/]*(/|$)`:
   `evidence/`, `evidence-2026/build/r.txt`), or any `.env*`, `*.pem` or `*.key` wherever it sits
   (`dist/.env` too), skips the worktree and the report names the path: an ignored evidence
   directory, a `.env`, a local config or captured logs.
   Otherwise the build output goes first, by the rename below, and then the worktree is removed.
4. Queued lanes: the build output of a lane waiting for a build slot, not one building now. That lane
   rebuilds when its slot opens; the Janitor names it in the report so the Lead knows the next build
   there is cold.
5. The shared compiler cache, where the target's record allows it: lower its size cap and let the
   cache's own LRU evict. `sccache --show-stats` names its directory, size and cap; the cap is set
   where the target sets it (for sccache, `SCCACHE_CACHE_SIZE` or `size` in its config file), to the
   size the target names. Where the target names none, the Janitor proposes half the current size and
   changes nothing until the operator approves that size; the report names the proposal. Never delete cache entries
   with `find -atime`: APFS and other volumes may not update access time on read, so the filter picks
   entries in use. The server is never stopped, since stopping it fails every build using it; the
   new cap takes hold when the server next starts (sccache's exits after 600 idle seconds by default),
   and the report says the trim is pending until `--show-stats` shows the new cap.

## Merged

A lane is merged only when all five of these hold, each run after one `git -C <path> fetch` that
exits 0 and immediately before the delete or removal it guards:

- HEAD is an ancestor of the integration branch: `git -C <path> merge-base --is-ancestor HEAD
  origin/<integration>` exits 0. The record names that branch, and it is often not `main`.
- The branch has no commit the integration branch lacks: `git -C <path> rev-list --count
  origin/<integration>..HEAD` exits 0 and prints `0`.
- The HEAD reflog has not moved in 24 hours: `git -C <path> reflog -1 --date=unix --format=%gd HEAD`
  exits 0 and prints `HEAD@{<time>}` more than 86400 seconds before now. A lane opened this morning
  for a queued ticket, branched at the integration tip with no commit yet, passes the first two
  tests and fails this one.
- No open pull request heads the branch: `gh pr list --state open --head <branch> --json number -q
  length` exits 0 and prints `0`. A gh error or an empty answer is not `0`, and a detached HEAD has
  no branch to ask about; either leaves the lane unmerged.
- It is clean: `git -C <path> status --porcelain` exits 0 and prints nothing.

A test that exits nonzero, times out, or prints nothing where it should print a value leaves the
lane unmerged, and the report names the test.

## Build output

A lane's build output is every directory that holds a `CACHEDIR.TAG` (cargo and SwiftPM write one),
at any depth up to 4 and not under `.git`, not only a top-level `target/`, plus the paths the
target's record lists as generated output. The main checkout is never a lane, so the first entry of
`git worktree list --porcelain` is skipped every time, and a path on the target's never-touch list
stays whatever this rule says about it. Every step fails closed: a listing that exits nonzero or
comes back empty stops the sweep, and a `find` that exits nonzero or times out skips its lane.

```
git worktree list --porcelain > <scratch>/wt.txt && [ -s <scratch>/wt.txt ] || exit 1
awk '/^worktree /{print substr($0, 10)}' <scratch>/wt.txt | tail -n +2 > <scratch>/lanes.txt || exit 1
while read -r w; do
  timeout 120 find "$w" -maxdepth 4 -name CACHEDIR.TAG -not -path '*/.git/*' > <scratch>/tags.txt ||
    { echo "SKIP $w find failed"; continue; }
  sed 's|/CACHEDIR.TAG$||' <scratch>/tags.txt
done < <scratch>/lanes.txt
```

The ignored set that may go with a worktree is everything under those directories, and `target/`,
`node_modules/`, `dist/`, `__pycache__/`, `.build/`, `.gradle/`, `build/`, `bin/` and `obj/` beside a
.NET project file, the profile's build directory, and the target's listed generated paths. Each is
anchored: matched as a path from the worktree's root or from a directory that holds a tracked
package manifest (`Cargo.toml`, `package.json`, `Package.swift`, `pyproject.toml`, `go.mod`, a .NET
project file), never as a name at any depth. An ignored `evidence/build/` is evidence, an ignored
`captured/build/run.log` or `docs/dist/results.txt` is not build output, and any `*.log` outside a
known build directory keeps the lane. Anything else that is ignored is kept, by step 3.

A path deleted from a worktree that stays (its build output, a listed generated path) goes only when
all four hold, in the same turn as the delete:

- `git -C <path> check-ignore -q -- <p>` exits 0, so git confirms it is ignored;
- `git -C <path> ls-files -- <p>` exits 0 and prints nothing, so no tracked file sits under it;
- `timeout 300 git -C <path> ls-files -o -i --exclude-standard -- <p> > <scratch>/drop.txt` exits 0
  and the file is non-empty, so every file under it is listed;
- no line of that list, and no component of `<p>` itself, matches `(^|/)evidence[^/]*(/|$)`, and no
  line is a `*.log`, a `.env*`, a `*.pem` or a `*.key`: `grep -E` on the list exits 1, and 0 or 2
  refuses.

A tracked fixture that matches a generated-output pattern (a checked-in `*.wasm`) fails the first
test and stays. An ignored `dist/` holding `dist/evidence-2026/proof.log` or `dist/.env` fails the
last and stays whole: the check reads the files under a generated path, not its name.

A worktree with anything in `git status --porcelain`, or whose status cannot be read, keeps its
build output as well as its shell: its reflog does not move on uncommitted edits, so a merged lane
resumed with edits and no commit reads as idle for a day.

## Before each delete

Every check runs immediately before the `rm` it guards, not once at the start of a sweep; a lane can
start building between the two.

A tree is never deleted where it stands. Once the checks pass, rename it on the same volume
(`mv <lane>/target <lane>/.target.janitor-<timestamp>`, which is atomic) and `rm -rf` the renamed
path. A build that starts after the rename makes a fresh `target/` and never sees the one being
deleted, however long the `rm` takes.

- No process uses the path: one `timeout 120 lsof -nP > <scratch>/lsof.txt` snapshot that exits 0
  and is non-empty, then `grep -F <path> <scratch>/lsof.txt`, where exit 1 is the only "not in use"
  (0 is a hit, 2 an error that refuses), and `ps -axo pid,command | grep -F <path>`. Never `lsof +D`:
  it exits 1 both when nothing is open and on some errors, so it proves nothing. A hit skips the path
  and the report names the pid.
  The `ps` check excludes the Janitor's own ancestors and descendants, whose argv carries the path:
  a `timeout N sh -c '...'` wrapper is an ancestor, and dropping only `$$` lets it match itself, so
  the check skips every path it looks at. Take the snapshot in the same shell that checks, and walk
  the parent chain both ways:

  ```
  timeout 60 ps -axo pid=,ppid=,command= > <scratch>/ps.txt && [ -s <scratch>/ps.txt ] || exit 1
  awk -v me=$$ -v path="<path>" '
    { pp[$1] = $2; cmd[$1] = $0 }
    END {
      for (p = me; p > 1 && n++ < 64; p = pp[p]) self[p] = 1
      for (q in cmd) {
        if (q in self) continue
        d = 0; r = q
        for (i = 0; r > 1 && i < 64; i++) { if (r == me) { d = 1; break }; r = pp[r] }
        if (!d && index(cmd[q], path)) print q
      }
    }' <scratch>/ps.txt
  ```

  Any pid it prints skips the path.
- A long-lived server whose working directory is inside a lane (a preview or dev server left running
  after the merge) makes that lane in use, even when it holds no file open under the build output:
  `lsof -nP -d cwd` lists every process's cwd, and a cwd under the lane skips the whole lane and
  names the pid. The Janitor stops no such server; it reports it so the Lead can.
  For more than one path, take one snapshot and `grep -F` each path against it. Every snapshot fails
  closed: one that exits nonzero, times out or is empty (`[ -s <scratch>/lsof.txt ]` fails) proves
  nothing, since `grep` on a missing file exits 2 and reads as "not in use", so every delete that
  rests on it is refused. A snapshot more than a minute old is taken again before the next delete. A
  loop of `lsof +D` over 3159 temp dirs ran 43 minutes with no output and freed nothing (2026-11-06).
- The target's gate worktree is in use while the target's gate script, named in its record, runs. A
  gate is often launched by a relative path (`zsh <tools>/gate.sh <worktree> ...`), so the
  absolute-path `ps` check above misses it, and between its steps nothing holds the worktree's build
  output open. Before the gate worktree's drop, `pgrep -f '<the gate script path, as the record
  names it, with one character bracketed>'` must exit 1: exit 0 (a gate runs) or any other exit
  refuses. The bracket (`gate[.]sh`) keeps the pattern from matching the Janitor's own shell, whose
  argv carries the command text. The record's gate command line names the gate worktree; where the
  record has one and it cannot be read, the sweep stops.
- Every command that walks the disk or scans processes (`lsof`, `du`, `find`, `rm -rf` of a large
  tree) runs under `timeout` (120 s for a scan, 600 s for a delete). A timeout skips that path, and
  the report names it; the sweep moves on rather than waiting.
- A worktree has nothing uncommitted (`git -C <path> status --porcelain` prints nothing) and nothing
  unpushed. For unpushed, run `git -C <path> fetch` first, so a stale remote-tracking ref cannot pass;
  then the commit is on the base (`git -C <path> merge-base --is-ancestor HEAD <base>` exits 0), or
  the branch has an upstream (`git -C <path> rev-parse --abbrev-ref @{u}` exits 0) and
  `git -C <path> log @{u}.. --oneline` exits 0 and prints nothing. No upstream counts as unpushed.
  Every command is judged by its exit status as well as its output: a nonzero exit skips the path,
  and the report names it. Build output inside the worktree may go while the worktree itself stays.
- A `node_modules` that is a symlink is removed as a link (`rm <path>`), never with a trailing slash
  or `-r`, which reaches the install it points at.
- The path is on no never-touch list of the target; that list wins over every rule here that would
  delete it. No peer is measuring on the box: none the Lead's brief names, and none `ps` shows (a
  soak, a benchmark, a timed suite). The Lead alone messages peers, so the Janitor asks a peer for nothing; it holds until the run ends, since a
  delete loads the disk the run is reading, and reports the hold.

## What it never touches

- Source, a `.git`, uncommitted or unpushed work, a lane's evidence directory, a keep-list path.
- A path any running process uses, by the check above.
- Another session's build directory, data root, logs, certificates or keys, and anything on the
  target's never-touch list.
- Any process: the Janitor kills nothing and stops no server. A lane that must stop to free its
  build output is the Lead's to stop.

## On a target with its own harness

The target's disk tool and floor rule bind the Janitor: it reads free space with the target's disk
command and takes the floor from the target's variable or document, not from `df` and a number of
its own. Where the target has its own reclaim procedure, that procedure's order and its exclusions
hold, and this file adds only the checks it lacks.

## The report

- Free space on the data volume before and after, from the same command.
- Each path deleted, with its size, and why it qualified.
- Each path skipped, with the reason: the pid using it, the uncommitted or unpushed state, the
  never-touch entry, the peer's run.
- Each queued lane whose build output went, so its next build is known to be cold.
- Each browser `code_sign_clone` dir with its size, and any compiler-cache cap it proposes, both
  left for the operator.

## Model and cap

The Janitor runs on the chore tier for routine sweeps and never needs the deep tier: every decision
it makes is a check with a yes or a no. It builds nothing, runs no suite and binds no port, so it
counts against no cap on live agents (`shared-box.md`, Build slots) and starts at once. One Janitor
runs on a box at a time, so two never race on one path.
