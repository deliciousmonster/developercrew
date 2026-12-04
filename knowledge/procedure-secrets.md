---
summary: "Credentials read at the point of use and kept out of argv, logs and briefs."
load_when: "a command needs a token or a key, or run output may carry one"
---
# Secrets and run output

A credential is read at the point of use and stays out of argv, logs and briefs. A key that
`execFileSync` quoted with a failed command's argv once had to be redacted from a run's logs and
state. Read a token into the environment of the one command that needs it, never echo it, and never
paste it into a brief. A failure is described by what the command printed and how it exited.

After an exposure, say which files hold the value without quoting it, and put rotation to the owner
as a survey.

Run output is git-ignored and machine-local, and a data root can hold generated keys, so evidence is
copied into a tracked `evidence/<date>/` directory only after it has been read for secrets and home
paths. Stage by path; a sweeping add once committed a database and its generated keys.
