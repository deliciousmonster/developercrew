# Set up the workspace

Read when `developer workspace resolve` reports `exists: false`: the working directory has no
`agents/state/state.md`. A folder that has one is used as it is, with nothing asked. This runs once
per folder, before any other mode.

1. **Ask.** Say which folder the workspace will go in, list what `found` holds (folders under the
   working directory that look like agent records: an `agents/<name>/`, a folder with a `state.md` or an `AGENTS.md` and journal), and ask with
   AskUserQuestion. Recommend **Search the project** when `found` is not empty, and **Start fresh**
   when it is.
   - **Start fresh**: an empty workspace from the template.
   - **Search the project**: rebuild from what `found` lists; a second question picks which of
     them, several allowed, when there is more than one.
   - **Regenerate from a directory**: the owner names a folder, inside the project or not, such as
     an older record of this folder kept elsewhere.
2. **Check who else is working there.** Run ListAgents. A peer session whose working directory is
   this folder may read or write the folders the rebuild moves: message it with what will move and
   when, ask how those folders are kept (a worktree, a branch some lane syncs to, paths cited in
   tickets), and wait for it to be idle. Never rebuild under a soak, a build or a run that writes
   into those folders.
3. **Start fresh** runs `uv run --project <crew> developer workspace init <workdir>`, which commits
   nothing.
4. **Search** and **Regenerate** plan dry first:
   `uv run --project <crew> developer workspace migrate <workdir> --sdlc [--from <dir>[=<into>]]...`, a `--from` for
   each chosen folder. `<into>` is empty for a record of this folder itself and `targets/<name>` for another repository's.
   - `aggregate` and `append` copy each `--from` folder in; a day's journal joins the day's file
     under "From <source>", and any other collision is kept beside the original as
     `<stem>.from-<source>.md`.
   - `add` writes the template files the workspace lacks; `organize` moves `evidence-<date>/` and
     loose logs into `evidence/<date>/`, leaving a link at each dated folder's old name; `format`
     gives each knowledge file a kebab-case name and `name`, `description`, `metadata.type`
     frontmatter.
   Show the owner the counts and the review list, and ask: apply or stop. Then rerun with `--apply`.
5. **After either:**
   - Reconcile each `.from-<source>` file by hand, and write a description for each knowledge file
     the review named. Bring `state/state.md` under about 8 KB, its Now naming work by TASK id.
   - The acting account, whether the crew commits and pushes the record, where clones go, and where the
     project's own knowledge lives (its `docs/`, ADRs, a vendor's documentation site) are an
     interview, `<crew>/interviews/onboard.yaml`, each question's default what `resolve` read. Relay
     it: `developer workspace interview <workdir> next` prints the next question as JSON; ask it with
     AskUserQuestion, the default first and marked "(Recommended)", then `developer workspace interview
     <workdir> answer <id> "<answer>"` (no answer takes the default) until `next` prints `done`. Then
     `developer workspace onboard <workdir>` writes the answers into `state/workspace.yaml`, keeping its
     comments; add the date to each `decided:` and the rulings to `state/decisions.md`. The answers stay
     in `state/onboard.yaml` with their record, and `developer workspace extract <workdir>` reads them
     back out of any record. The knowledge answers are declared in `agents/knowledge/sources.yaml`; fetch
     them with `developer knowledge --ws <workdir> sync`, and offer the ingest flow (`developer knowledge guide`).
     Then ask which guarded acts this project allows (below).
   - `developer workspace verify <workdir>` rebuilds the record twice in a scratch folder: every file is
     either derived (the map in `AGENTS.md`), from the template, or what a role wrote under a rule in
     `config/layout.yaml`'s `files:`. It fails on a file no rule names; add the rule in the same change
     as the role that writes it. `workspace apply <workdir>` refreshes the derived files in place, and
     `workspace upgrade <workdir>` brings a record an older release built (its `state/build.yaml`) up to
     this one.
   - Append a `journal/<date>.md` entry naming each source and what was reconciled.
   - A source outside the workspace is left where it was; offer to remove it only once nothing (a
     soak, a launchd job, a hook) reads from it, and never before the owner says so.
   - Keep the change as `state/workspace.yaml` says.
   - Start the brief: the workspace now holds the SDLC deliverables, and `developer sdlc status` names
     the stage. Draft `sdlc/brief.md` with the owner from what they asked for (`developer sdlc guide`).

## Guarded acts

`tools.yaml` lists under `never.guarded` the outward acts whose fit depends on the project, each with an
id and one line: `repo-create`, `repo-fork`, `image-push`, `registry-login`, `pr-review`. The guard
denies each to every agent in the workspace until `roles: allow:` in `state/workspace.yaml` lifts it,
and then for the Lead alone; a subagent never runs one. The hard rules (a sweeping add or commit, stash,
`checkout --`, a push upstream, the Gmail sends and deletes) no workspace lifts.

Ask once per workspace, in the setup survey, or at **Before any work** when `state/workspace.yaml`
has no `allow:` record. One multi-select AskUserQuestion: which guarded acts does this project allow?
The recommended option goes first, its label ending "(Recommended)":

- A brand-new project with no remote (`git remote -v` prints nothing, or the folder is not a
  repository yet): `repo-create` recommended.
- An established codebase with a remote: **None** recommended.

The other options are **None** or `repo-create`, whichever is not first, `repo-fork`, and
`image-push` with `registry-login` together; the owner names `pr-review` in Other.

Record the answer under `roles:` as one entry with the owner's words, quoted, and the date:
`allow: [{acts: [repo-create], words: "yes, it's new, make the repo", date: 2026-11-21}]`; a None
answer is `acts: []`, so the question is not asked again. A later answer appends its own entry. An
allow lifts the guard and nothing else: each act still waits for the owner to ask for it by name,
and the acting account is re-read before it (`knowledge/acting-account.md`).
