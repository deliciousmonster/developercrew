---
summary: "The threat model and the security review a deployment needs before its change goes to sign-off."
load_when: "running deployment_threat_model or security_review"
---
# Security review of a deployment

A threat model is written per deployment, before the runbook is final, and a security review is
held against the rehearsed runbook before a change plan goes to sign-off. An open must-fix blocks
the change; the owner may accept a risk in writing, which the folder records with their words and the
date, and nobody else may.

## Threat model

Per deployment, in `threat-model.md`: what is being protected (the customer's data, the runtime's
keys and certificates, the admin surface, the replication mesh), who can reach each surface from
where, and what an attacker gains at each. Each entry names the assumption it rests on and how the
rehearsal or the code shows it holds, or that it is assumed.

## What the review checks

- TLS on every listener the deployment exposes: the certificate served, read from a handshake rather
  than a file on disk, its chain, its names and its renewal path; no listener left on a development
  certificate.
- Mutual TLS between nodes: the private certificate authority that issues node certificates, where
  its key lives, how a joining node pins it, and what a node with a certificate from another
  authority is refused.
- Secrets: the store, its file permissions or access policy, that every secret is read at the point
  of use, and that none reaches a log, a unit file, a shell history or the rehearsal record.
- Data handling: where data rests, whether it is encrypted at rest, who can read a backup, how long
  logs and telemetry are kept and where they go, and what crosses the customer's boundary.
- Authentication on every surface: the production mode the runtime enforces, the bootstrap
  credential and when it is removed, and that no development default reaches the customer host.
- Isolation between workloads: what the platform enforces, on which kernel, and whether the
  rehearsal ran where that enforcement exists. A run on a platform that enforces nothing proves
  nothing about containment.
- The install and operator paths, read in the code, not the docs. A reading of one runtime's
  self-host path on 2026-10-05 found every one of these, and a triage of current source found
  several worse than the reading:
  - a secret on a command line, where the process list and shell history read it, including a
    flag the docs give a file form of that the CLI does not parse;
  - a default credential the code falls back to when a variable is unset, or seeds when only half
    a pair is set;
  - certificate checks turned off on an internal call (`curl -k`, `verify=False`, an accept-all
    verifier) that carries a credential;
  - an updater that installs a binary when its checksum or signature cannot be fetched, rather than
    refusing;
  - a service unit that runs as root with no reason recorded;
  - a documented command, script or download that does not exist or is not published;
  - a capability with a backend and no caller, such as a restore or a secrets reader, which reads
    as shipped and is not.

## Findings

A must-fix carries the command or the source line that shows it, and binds once a second reviewer
reproduces it from that alone. A finding is never fixed by weakening TLS, mutual TLS or
authentication to pass a check; the code or the configuration is fixed instead. The review ends on
the line `Verdict: clear` or `Verdict: blocked`, with each open must-fix listed under it.
