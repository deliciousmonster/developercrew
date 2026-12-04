---
summary: "When a soak runs, how it is run and recorded, a target's acceptance bar, and what a soak does not prove."
load_when: "planning or running a soak, a trial, or a CI leg in Docker"
---
# Soak

A soak is for a change whose failure shows over hours rather than in a test. It runs in the
configuration a customer deploys, on the build that will ship, before anything is published as
`latest`. A target's guide sets the length and the schedule and says why; the practice has run long
single runs and compressed hours in which every fault action fires at least once.

A run proves that its subject stayed up under load and injected failures for its length, on the build
the run names, in that one configuration. It proves nothing about another build or host layout, and
nothing the evaluator does not read. What it does not prove is written beside what it does, with the
recorded duration and not a round one.

- A pass is read from the underlying columns, not the verdict. An evaluator that judged drift from
  the run's own steady reading passed a run broken from its first row.
- A trial passed while every row read idle with no traces, because the seed configured a tracer and
  never installed it. Check before the run, and in the rows after, that the thing measured is present.
- Scaffolding failures are held, not retried into a pass. A give-up path returns its budget.
- Before a run prepares, it stops what earlier runs left up, read from live state and not a state
  file, and clears a pid file a killed process left if nothing live holds it.
- A run refuses to start beside another driver. Restarting a long run is a person's decision, under a
  new run id. The recorded duration is the one that ran.
- A long run prunes what it generates, and its setup is a script.
- The run is a plain OS process under the platform's service manager with its state on disk, so it
  outlives the session, and its tooling is committed the day it is built.
- Every background call is one bounded command, with the container's stop as its last step:
  `timeout -k 60s <declared length + 15m> sh -c 'docker run --rm --name <run> ... > run.log 2>&1 &
  W=$!; while kill -0 $W 2>/dev/null; do docker stats --no-stream <run> >> mem-<run>.txt; sleep 20;
  done; wait $W'; timeout 90s docker stop <run>; timeout 30s docker ps -a --filter name=^<run>$`. The sampler ends with the
  run and the deadline ends both. A docker client killed at the deadline leaves its container running,
  so `docker stop` by the run's own name ends it, and the closing `docker ps -a` lists nothing once
  `--rm` has removed it. Each command in the list carries its own `timeout`. The duration is one number with its unit (`135m`, not `2h15m`), since the guard
  reads no other. A detached sampler once outlived its docker run and left the Lead silent for hours.
- A soak from a packed artifact records each tarball's sha256 and reads the installed copy back
  against those bytes.

Run output (logs, status rows, data roots) is git-ignored and machine-local, and a data root can hold
generated keys. The folder guide records an observation with its command and date, and a claim
resting on a run points at a tracked `evidence/<date>/` directory or is not made.

## A multi-node mesh with chaos

Where the target replicates, a soak or a rehearsal runs a mesh of at least three nodes in the
topology a deployment uses, and its fault actions include killing a node without warning, restarting
it, and partitioning one from the rest. A pass reads replication from each node, not from the one
that took the write: a write read back on every node within the window the target sets, the target's
replication health endpoint on every node rather than its plain health check, which a node outside
the mesh can still pass, and each node on the same binary, read by hash. A node that is killed and
comes back is checked for the processes it supervised, by pid, since a supervisor killed without
unwinding can leave its children running on the old binary. Chaos that a test gates to one kernel,
such as a partition built on a Linux facility, does not run elsewhere, and a run elsewhere records it
as not run.

## A shared box

A mesh and its replication windows are load sensitive: on one target a joiner's read back missed its
window while another mesh and several builds ran beside it, with no code changed. A mesh run, a soak
and every measurement take a quiet-box hold (`shared-box.md`): the peers it affects are told first,
no build or other run is in flight when it starts, the target's cap on concurrent builds and its disk
floor hold across every session, and the run gets its own ports and its own root, leaving every port,
root and process the target reserves alone, a running demo included. When the target's work outranks
the crew's on that machine, the crew holds for it without asking it to hold.

## A target's acceptance bar

Where the target keeps its own acceptance matrix or proof tools, a soak or a rehearsal reads them
(`target-harness.md`, Promotion chains and acceptance matrices): the record names the matrix cells
the run covered and each one it did not, a skipped cell is not a pass, and the binary under test is
the one built from the commit named, pinned by path and read by hash, never the one installed on the
path. A harness that skips when no binary resolves reads as passed; check that each run found its
binary before reading its verdict.
