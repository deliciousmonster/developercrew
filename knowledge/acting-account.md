---
summary: "Who the crew acts as in public, the re-check before every outward act, the guarded acts a project allows, and what a publish shows."
load_when: "writing anything public, or preparing an outward act"
---
# The acting account

The crew's work is attributed to whatever account the working directory's own credentials act as:
the global `gh` login, a token the folder's git config or environment supplies, or no account at all
in a synced drive folder. The crew never switches accounts, never runs `gh auth switch`, never adds a
remote, and reads no credential the folder does not already use.

## The record

At the start of a run the Lead reads the acting account in the working directory, with the folder's
own environment: `gh api user --jq .login`, the remote URLs, and `git config user.name` and
`user.email`. `developer workspace resolve` prints the login and the author as `account`. The Lead
says what it read and asks the owner once to confirm it, and records the answer in `state/workspace.yaml`
under `account:`, with the date and the owner's words.

## Before every outward act

A push, pull request, issue, comment, release or publish first re-reads the acting account in the
environment of the command that will act (`gh api user --jq .login`, and `npm whoami` before an npm
write) and the author of each commit it sends. When either differs from the record, the crew stops
and reports; the owner settles it, and the crew changes no credential to make them match.

## Guarded acts a project allows

Some outward acts fit one project and not another: a brand-new project creates its repository, an
established one does none of them. `tools.yaml` lists them under `never.guarded`, each with an id:
`repo-create` (`gh repo create`), `repo-fork` (`gh repo fork`), `image-push` (`docker push`),
`registry-login` (`docker login`) and `pr-review` (`gh pr review`). The guard denies each to every agent
in a workspace until `roles: allow:` in `state/workspace.yaml` lifts it, and then for the Lead alone.
The Lead asks once per workspace (`modes/setup.md`, Guarded acts) and records the owner's words and the
date. An allow lifts the guard only: the act still waits for the owner to name it, and the acting
account is re-read before it. On 2026-11-21 the owner approved a new public repository and
`gh repo create` was still denied to every role, so a Lead edited `roles.json` by hand for one run.

## What is public

The issue and pull request bodies and each reply. The commit message with its trailers, and every
added line of the diff, fixtures and comments included. Author and committer with their dates. A
tag's name, tagger, date and message. The branch name and the fork a pull request comes from. Every
Actions run on a public repository, with its log and its artifacts. On npm: the package page, each
maintainer in every packument, the `author`, `repository`, `homepage` and `bugs` fields of the
published `package.json`, the provenance attestation, and every badge and URL in the README. What was
published stays in mirrors and archives after removal.

## Commits and publishing

Commits carry the recorded author and no session trailer, with dates at +0000 (the git tool sets
`TZ=UTC` for commit, rebase and tag). Where worktrees share a config, the author goes on the one
command (`target-harness.md`, Author per target). Packages publish from CI through trusted
publishing, never from this machine, and their maintainer and owner fields are the acting account as
its profile shows it. Before the tag that publishes, the last CI run's log is read for secrets and
home paths, since no gate reads a log.
