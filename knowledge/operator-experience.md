---
summary: "The Reviewer's lens for what an operator meets: install, configuration, first run, errors, upgrade and removal."
load_when: "running the operator-experience lens, or building a product change to pass it"
---
# Operator experience

The Reviewer's third lens on a product change, after the quality lens and on its own scratch copy:
what the person who installs, configures, runs, upgrades and removes the product meets. A defect
here costs a user an afternoon and a maintainer a support thread, and no unit test sees it, so each
check names how it is verified, a command or a read, and what fails it. A failed check is a must-fix
written as a command that reproduces it, and joins the adversarial and quality lenses' must-fix items
in `reproduce_must_fix`; a read with no command behind it is a should-fix. The Engineer builds to
the same checks, so the lens finds what was missed rather than what was never asked for.

The lens reads the product as shipped: the pack `npm pack` writes, installed into a clean directory
on stock upstream, not the worktree. Every command runs with a scratch `HOME` and a scratch data
directory, so nothing the session or an earlier run left behind answers for the product.

## Configuration surface

Every key the product reads, from its config file, the target's config, an environment variable or
a flag, is documented, checked when the product starts, and has a default that does no harm.

- **Documented.** List the keys the code reads (`grep` for the config accessor and for
  `process.env`, `os.Getenv`, `os.environ` or the language's equivalent) and the keys the README
  documents. Fails on a key the code reads and the README does not name, or one the README names and
  no code reads.
- **Checked at start.** Start the product once per key with a value of the wrong type, once with an
  out-of-range value and once with the key misspelled. Fails when it starts anyway and misbehaves
  later, when it exits without a message, or when the message does not name the key.
- **Safe defaults.** Start it with no configuration at all. Fails when a default listens on every
  interface where loopback would do, disables authentication or TLS checks, sends data to a third
  party, or deletes or overwrites anything the product did not create.

## First run

From the README's install steps alone, on a clean host or a fresh container with only what the
README says to install, follow each step as written and stop at the first that does not work.

- Verified by running each step verbatim and recording its command, exit code and output under the
  folder's evidence directory. A container run goes to the Soak operator, who owns Docker.
- Fails on a step that needs a tool, file, account or permission the README does not name, on a step
  that only works from the author's machine, or on a first run that does not reach the state the
  README says it reaches.

## Error messages

Each error a user can cause says what failed, which input caused it, and what to do next.

- Verified by triggering each failure the plan's failure-semantics table lists (missing file, bad
  credential, unreachable upstream, full disk where the product writes, port in use) and reading the
  message the user sees, on the console and in the log.
- Fails on a stack trace as the only message, a message naming no input, an error swallowed into a
  success exit, or any secret, token, password or connection string echoed in it. Grep the captured
  output for each test credential's value; one hit is a must-fix.

## Status output

The product's status resource, endpoint or command states in plain fields whether it is healthy,
whether it is delivering what it exists to deliver, and the last error with its time.

- Verified by reading status in three states: healthy, with its upstream or destination stopped, and
  after that dependency returns. Record each response.
- Fails when status reads healthy while delivery has stopped, when the last error is missing or never
  clears, when a field needs the source to interpret, or when status is only in a log.

## Logs

- Verified by reading the log of the first run and of each triggered failure.
- Fails on a line with no level, a level that does not fit (an expected retry at error, a lost write
  at debug), one event split across lines or many events on one, a secret or full credential in any
  line, or a log that grows without bound at the default level while the product is idle.

## Upgrade and removal

- **Upgrade.** Install the last published version, configure and run it, then install the branch's
  pack over it. Fails when configuration or data the old version wrote is lost or misread, or when a
  breaking change has no line in the release notes saying what to do.
- **Removal.** Uninstall as the README says, then list what is left: files under the data
  directory, `HOME` and temporary directories, processes, ports, scheduled jobs, and records in the
  target's own tables. Fails on anything left that the README does not name, and on removal that
  deletes what the product did not create.

## Docs parity

Every claim in the product's README and docs pages matches a run. On a branch, that is the README
the branch carries; once `write_product_docs` has drafted the Advocate's README, `docs_parity` runs
the same check on the drafts, and a must-fix goes back to `write_product_docs`.

- Verified by listing each claim (an install command, a config key, a default, a status field, a
  supported version, a limit, a number) beside the run or file that shows it, the way the Advocate's
  claim table does, and running each command claim.
- Fails on a command that does not run as written, a default or field the product does not have, a
  version the platform legs did not run, or a number no tracked evidence holds.
