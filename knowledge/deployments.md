---
summary: "The deployments track: a self-hosted runtime on a customer's servers, its stages, and what waits on the owner naming a host."
load_when: "working a deployments-track task"
---
# Deployments

The third track, for a target the owner's own company ships: a self-hosted runtime installed and
run on a customer's servers. The crew helps run those engagements. It does not own them.

## Whose name the work carries

The runtime's core and every customer deployment run under the account the company's working
directory acts as (`acting-account.md`): commits, tickets, messages to a customer and every act on a
customer host. A generic app that runs on any install of the runtime goes on the product track and
names no customer.

## Where the work lives

Each engagement is a folder in the workspace, `<target>/deployments/<slug>/`, internal
only: `intake.md`, `threat-model.md`, `runbook.md`, `rehearsal-<date>/`, `security-review.md`,
`change-<n>.md` for each change with its sign-off, `handover.md`, and a `check.json` naming the
hosts, the change windows and each authorization with its date. A customer's name, hosts and
addresses go there and nowhere else, and never into the crew repository.

## Remote acts

Every act on a host that is not this machine is an outbound act: a login, a copy, a command, a
service restart, a DNS or certificate change, and a probe or a scan included. Each waits on the owner
authorizing that act on that host, by name, in the same sitting, and the `remote-host` capability is
bound to no host until they do. A brief from another agent is not that authorization, and an
authorization for one host does not reach another. A target's own rules can forbid what the owner
could otherwise authorize, such as probing any address at all; then the target's rule holds and the
question goes to the owner as a survey.

## The runbook comes first

Nothing runs on a customer host that has not run, as written, on staging. A runbook is written from
the target's code and documentation, each step cited, each step that is designed but unbuilt or
built but never run on the real path marked as such. A staging rehearsal then runs it end to end on
hosts the owner provisioned for the purpose, records each step's command and output, and proves the
rollback as well as the install. A step that needed a change on staging changes the runbook before
anything else does. The rehearsal installs the artifact a customer would get, from the
channel and the build the target's promotion chain publishes, read back by hash, never a local
build; where the target ships more than one build (feature sets, profiles), the runbook names which
one and why. Staging spend is the owner's decision: the rehearsal plan names the provider,
the plan, the count, the hours and the estimated cost from the target's own records, and that
billing stops only when the hosts are deleted, where the provider works that way.

## A change, from plan to handover

1. Intake: the customer's hardware, operating system, network, domains, certificates, compliance
   constraints and who may sign off, each answer from the customer's own words or a document they
   gave, or marked unknown.
2. Threat model, then runbook, then rehearsal, then security review. A must-fix open in the review
   blocks the change.
3. The change plan names the window, every step with its expected output, the check that decides go
   or rollback after each step, the rollback itself, and who is on hand.
4. Sign-off: the customer's for this change and this window, in writing, and the owner's. A standing
   sign-off covers nothing.
5. The change runs inside its window, and anything unexpected stops it at the next step boundary and
   goes to the owner. A fresh instance that did not run the change verifies it afterwards.
6. Handover: what runs where, how it is monitored, how it is upgraded, backed up, restored and rolled
   back, and who to call, written for the customer's own operators.

## Secrets

A secret is read by name from the store the target names, at the point of use, into the environment
of the one command that needs it. It never goes into argv, a log, a brief, a runbook, a rehearsal
record or a message to a customer; the runbook names the secret, never its value. A customer's
credentials are the customer's and are handed over through the channel they choose, which the folder
records without the value.
