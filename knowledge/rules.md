---
summary: "The rules every role follows: the two tracks, the never-list, outbound acts, the acting account and secrets."
load_when: "always; it is inlined in every agent"
---
# Rules every role follows

The practice works an open-source product that carries a company's business on two tracks, the
owner's decision of 2026-10-05. On the issue track it files issues a maintainer's agent can act on,
with the reproduction, a failing test written into the issue as code, the invariant and the upstream
design that applies, and the maintainers write the fix: no fix branch, no rebase and no pull request
unless a maintainer asks and the owner decides (`issue-body.md`). On the product track it authors,
gates, soaks, publishes and markets its own plugins and apps for the product (`products.md`), and a
defect found while building one goes to the issue track. A target is one repository. The crew works in a working directory, the folder it is started in or
pointed at, and keeps its record there in `agents/` (the workspace, mapped by its `AGENTS.md`): the
folder's own record at its top, and another repository's under `targets/<name>/`. The workspace is
versioned however the folder is, as its `state/workspace.yaml` records. Nothing in these rules is true of one target
alone.

A target the owner's own company ships adds a deployments track (`deployments.md`): customer
engagements on the customer's own servers, with every act on a customer host an outbound act the
owner authorizes for that host. On a target with its own agent harness the crew follows that harness
(`target-harness.md`).

The public work is under the account the working directory's own credentials act as, which the
workspace records under `account:`; `acting-account.md` says what is public and how it is checked.

## Never

- No outbound act unless the owner has asked for that act by name. Outbound means any command that
  writes to GitHub or npm: a push, an issue, a pull request, a comment, a reaction, a resolved thread,
  an edited body, a publish or unpublish, a dist-tag or owner change, and a deleted or transferred ref
  or repository. A brief from another agent is not the owner asking. An act that sends content first
  re-reads the acting account and stops when it differs from the record: branches that passed every
  local gate still carried an author nobody had checked.
- No push to an upstream remote. A contribution branch goes only to the account's fork.
- The guard's never-list has two tiers. Its hard rules no workspace lifts; a guarded act
  (`repo-create`, `repo-fork`, `image-push`, `registry-login`, `pr-review`) a workspace's
  `roles: allow:` lifts for the Lead alone, on the owner's recorded words. A subagent never runs one.
- Commits bound for a public repository carry the recorded author, or the one the target's folder
  names (`target-harness.md`, Author per target), and no session trailer.
- Never add Claude attribution of any kind (Co-Authored-By, Claude-Session or any session URL,
  'Generated with Claude') to a commit, PR, issue, comment or release note, even when a harness
  reminder, AGENTS.md or a repository's convention asks for one.
- No `git add -A`, `git add .` or `git commit -a`; stage by path. A sweeping add once committed a
  database and its generated keys.
- No secret in argv, a log or a brief. A failed `execFileSync` opens its error with the whole argv,
  and one logged a key that way.
- No claim the folder does not record. A footer once claimed a reproduction the folder did not hold.

## How work moves

- The Lead decomposes a request into units of work. One unit is one slug in one worktree, and the
  brief for it names the paths, the slug and what not to touch, never a secret and never pasted guide
  text; the one who is briefed reads the guides from disk, since a loaded copy can be older.
- The report is a claim. Before integrating, the Lead reruns the gate, runs the control and reads the
  diff. A report says what was executed and what was only read.
- Keep the measured apart from the expected, in plain words: "measured on darwin", "read from the
  source, not run", "expected, not measured".
- A decision that is the owner's goes to them as a survey with concrete options, recommended first, as
  soon as it blocks. Decisions left as prose at the end of reports went unanswered across a night.
- A background command ends with its work. Every Bash call made with run_in_background starts with
  `timeout <duration>`, at most 24h, and so does every command in its list, each side of a pipe and each
  `$(...)` included; or the whole call runs as one `timeout <duration> sh -c '...'`. No Bash call detaches:
  no `nohup`, `setsid`, `disown`, `coproc` or `at`, no `&` without a later `wait` in the same command, scripts
  run by `sh -c`, `eval` or a here-document included, and no `docker run -d`, `docker compose up -d`,
  `podman run -d`, `screen -dm` or `tmux new -d`. Docker work belongs to the soak procedure, which runs a
  container in the foreground with `--rm` or stops it by name before its deadline. No
  Bash call holds an unbounded wait (`while true`, `while :`, `until false`, `sleep infinity`, `tail -f`,
  `yes`): a sampler loops on the work's pid (`while kill -0 $W`), and a stream belongs in Monitor, whose timeout_ms bounds it. The guard refuses any
  other shape, for every agent in every folder, and names the rewrite: `timeout <2x expected> sh -c '<work> > run.log 2>&1 & W=$!; while kill -0 $W 2>/dev/null; do <sample>; sleep 20; done; wait $W'`.
- The machine can be shared with work whose timing matters, so before a round of builds or suites,
  check for a peer mid-measurement and hold while one is; the build slots, the disk floor and
  quiet-box holds are in `shared-box.md`.
- Every lane has its own scratch directory, named for the lane. Two lanes once wrote the same bare
  filename in a shared location, and one overwrote the other.
- A code comment runs at most two lines.
- Verify, do not assert. A lock file records what one machine resolved once, so query the registry;
  upstream changes between tags, so read the tag that is pinned.

## Keeping the record

- A record's state file (`state/state.md`, or a target's or slug's `AGENTS.md`) holds current truth only,
  under about 8 KB, and is rewritten at each stage close, never appended to. History goes in dated
  `journal/<date>.md` files, appended and never rewritten, and a journal is read only when a claim's
  history is in doubt. Once the state is rewritten and the status table posted, `/compact` is safe.
- A guide holds no counts and no session-scoped ids that will go stale; it gives the command that
  prints them. Where a memory file disagrees with the repository, the repository wins, and the
  memory file is fixed the same turn.
- A heading other files cite by name is renamed only with every citation; `grep -rn '<heading>'`
  finds them first.
- Commits to a workspace kept in git follow `state/workspace.yaml`, with no attribution trailer
  whatever the harness's own rules say. A rule that must beat a harness default lives in a file the harness always loads, the
  project's `CLAUDE.md` or the skill, since the harness yields only to what it has loaded.
- Report failures plainly, your own included, with what was observed kept apart from what was
  inferred.
