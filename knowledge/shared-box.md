---
summary: "Rules for a machine shared with other sessions: peers asked first, build slots, the disk floor, quiet-box holds and ports."
load_when: "starting a build, a suite, a soak or anything that binds a port"
---
# A shared box

The machine the crew runs on can be shared with other sessions: a target's own agent harness, the
owner's other projects, or another crew lane. They share the disk, the memory, the CPU, the ports and
often one `.git`. A build that fills the disk or a run that loads the box breaks their work as well
as the crew's, and a timed measurement beside a cold build reads the build, not the code. These rules
hold on any shared machine; a target's own box rules add to them, and where the two differ the
stricter holds (`target-harness.md`).

## Who else is here

- Before a round of builds, suites or long runs, list the peer sessions (`ListAgents`) and read what
  each is doing. A peer whose name or working directory matches the target is the target's own.
- Ask first. Before work that loads the box, message the peer that it would affect with what will
  run, for how long and on which ports and roots, and hold while it is mid-measurement.
- Precedence is the owner's to set, and the target's guide records it. When the target's work
  outranks the crew's, the crew holds for it and never asks it to hold, and a quiet window it
  asks for is given without a reply being awaited.
- No session builds or runs inside another's worktree, and none reads another's build directory as
  its own: a paused peer can resume the instant its blocker clears.

## Build slots

- A cap on concurrent heavy builds is machine-wide, across every session, not per agent. A workspace
  build of a large compiled project can take tens of gigabytes of build output and several gigabytes
  of memory; count the builds already running (`ps`) before starting one, and queue behind the cap.
- Clamp a fan-out's parallelism to the box: jobs per build at about the core count divided by the
  builds planned, and the builds planned so their peak memory stays under four fifths of RAM. Memory
  and disk bind before cores do.
- One build tool command per build directory at a time. A second command blocks on the directory's
  lock and reads as hung, and two tools that use different compiler wrappers invalidate each other's
  output in one directory and double the build.
- Never launch every lane at once. Stagger cold builds; warm incremental builds are cheap.
- A cap on live agents exists for the disk and the build slots, so it counts only agents that build,
  run suites or bind ports. An agent that builds and runs nothing (filing tickets, board edits,
  reading, docs, status checks, the Janitor's cleanup) starts at once and never waits for a slot.

## The disk floor

- Read free space on the volume the data lives on, against the floor the target names, before each
  build, before any release build, before opening a lane, and about every half hour while builds run.
  On macOS that is `df -g /System/Volumes/Data`, never `df /`, which reads the sealed system volume.
- The fill happens during the run. Admission above the floor does not mean a build finishes above it,
  so multiply the per-lane cost by the lanes planned before a fan-out, and stop below the floor.
- At zero free bytes some filesystems cannot record a deletion, so `rm` fails too and only an outside
  terminal recovers the machine. Stop well before it.
- The Janitor reclaims disk (`janitor.md`): a lane's build output as soon as its gate returns, then
  under the floor a queued lane's build output and a shared compiler cache, which costs compile time
  and never correctness (`sccache --show-stats` prints where it lives). Another role that builds
  leaves reclaiming to it. Only what the crew owns is reclaimed: never another session's build
  directory, data root, logs, certificates or keys, and never a lane whose work has not landed.

## Quiet-box holds

- A run whose verdict depends on timing (a multi-node mesh with replication windows, a latency or
  throughput measurement, a soak's steady reading, a timing-sensitive reproduction) needs a quiet
  box. Announce the hold to the peers it affects before starting, and start only once no build or
  other run is in flight.
- A result taken on a loaded box is recorded with the load beside it, and a failure seen only under
  load is reproduced on a quiet box before it counts as a defect in the code.

## Ports, roots and processes

- Leave every port, data root and process a peer or the target reserves alone, a running demo
  included. Give every run its own ports and its own root, and read which are taken (`lsof -iTCP
  -sTCP:LISTEN -P`) rather than assume a default is free.
- A tool that uses a fixed root or fixed ports is serial with everything else on the box, and one
  that wipes a root needs the owner's word before it runs.
- Stop only processes the crew started, by the pid it recorded, never by a name match, and a
  background shell only by its own timeout or the Lead's TaskStop. A container the crew started is
  stopped by the `--name` its run gave it.
