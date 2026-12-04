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
  it, and deletes the rest.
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

1. Stale tool temp dirs: a browser's old `code_sign_clone` dirs under `$TMPDIR/../X`, and the like,
   older than a day and open in no process.
2. Finished lanes: the build output and `node_modules` of a lane whose gate has returned and whose
   work is pushed or merged.
3. Merged clean worktrees, removed with `git worktree remove <path>` and never `--force`. A refusal
   is the answer: the worktree holds something, and it stays. The remove refuses on tracked changes
   and untracked files but deletes ignored files without a word, so first run
   `git -C <path> status --porcelain --ignored`. Any ignored path outside the known build output
   (`target/`, `node_modules/`, the profile's build directory), or any path under `evidence/` or matching `evidence-*`,
   skips the worktree and the report names the path: an ignored evidence directory, a `.env`, a local
   config or captured logs. Otherwise the build output goes first, by the rename below, and then the
   worktree is removed.
4. Queued lanes: the build output of a lane waiting for a build slot, not one building now. That lane
   rebuilds when its slot opens; the Janitor names it in the report so the Lead knows the next build
   there is cold.
5. The shared compiler cache, only while no build runs (`ps` shows no compiler or build tool).
   `sccache --show-stats` names its directory and size. Delete the oldest entries by access time
   (`find <dir> -type f -atime +<days> -delete`) until the cache sits at the size the target names,
   or at half its size where none is named. The server is never stopped: stopping it fails every
   build that is using it.

## Before each delete

Every check runs immediately before the `rm` it guards, not once at the start of a sweep; a lane can
start building between the two.

A tree is never deleted where it stands. Once the checks pass, rename it on the same volume
(`mv <lane>/target <lane>/.target.janitor-<timestamp>`, which is atomic) and `rm -rf` the renamed
path. A build that starts after the rename makes a fresh `target/` and never sees the one being
deleted, however long the `rm` takes.

- No process uses the path: `lsof +D <path>` for a small tree, `lsof -nP | grep -F <path>` for a large
  one, and `ps -axo pid,command | grep -F <path>`. A hit skips the path and the report names the pid.
  For more than a handful of paths, take one snapshot (`timeout 120 lsof -nP > <scratch>/lsof.txt`)
  and `grep -F` each path against it; never loop `lsof +D` over many paths. Each `+D` walks its
  tree and scans every process, so a loop over 3159 temp dirs ran 43 minutes with no output and
  freed nothing (2026-11-06).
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
- The path is on no never-touch list of the target, and no peer is measuring on the box: none the
  Lead's brief names, and none `ps` shows (a soak, a benchmark, a timed suite). The Lead alone
  messages peers, so the Janitor asks a peer for nothing; it holds until the run ends, since a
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

## Model and cap

The Janitor runs on the chore tier for routine sweeps and never needs the deep tier: every decision
it makes is a check with a yes or a no. It builds nothing, runs no suite and binds no port, so it
counts against no cap on live agents (`shared-box.md`, Build slots) and starts at once. One Janitor
runs on a box at a time, so two never race on one path.
