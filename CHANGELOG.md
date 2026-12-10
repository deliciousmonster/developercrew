# Changelog

Each release is an annotated git tag, `vX.Y.Z`, with an entry here, newest first. Entries before 0.16.0 are
the release tags' own messages.

## 0.25.0 (2026-12-10)

- crewkit 0.61.0. The crew installs `crewkit.hooks.survey`, a Stop hook scoped to crew workspaces: a turn that leaves the owner a call in prose without an AskUserQuestion is blocked once and told to survey. `browser-read` and `browser-act` now carry `requires: {browser: claude-in-chrome}`, so the guard allows the Chrome tools only where the workspace records `browser: agent: claude-in-chrome`. Reinstall the crew.

## 0.24.0 (2026-12-10)

- `browser-read` and `browser-act`: crew roles can drive Claude in Chrome. `browser-read` (lead, scout, reviewer, devops, deployment_engineer, customer_engineer, tester) reads, inspects and screenshots pages; `browser-act` (form_input and uploads, behind ask) is the Lead's alone. `knowledge/browser.md` holds the rule: click only to reveal, never save, submit, publish or sign in. Reinstall the crew so the agents pick it up.

## 0.23.4 (2026-12-08)

- crewkit 0.60.1: `crewkit install` lints the crew again.

## 0.23.3 (2026-12-08)

- crewkit 0.60.0: crewkit modules moved into folders (`crewkit.hooks.usage`, `crewkit.workspace.rebuild`, ...); every import, `cli.commands` entry and hook command follows. Reinstall the crew so `~/.claude/settings.json` runs the new hook paths.

## 0.23.2 (2026-12-08)

- crewkit 0.58.0: Claude Code only, fewer lines. The README says to grow the crew by editing `crew.spec.yaml` and running `crewkit spec generate`, since `crewkit tool|flow|onboard add` are gone.

## 0.23.1 (2026-12-08)

- crewkit 0.57.0. Imports sit at the top of each module, except where the CLI or the guard keeps CrewAI off its path.

## 0.23.0 (2026-12-08)

- crewkit 0.56.0: `workspace import` replaces `workspace migrate`, and `workspace apply` replaces `upgrade`; setup offers a fresh workspace or a regenerated one, and `resolve` no longer lists `found` records.
- The SessionStart hook is declared under `install.hooks`; the spec drops `version: 2` and `sdlc.sources`.

## 0.22.4 (2026-12-08)

- crewkit 0.55.2: the onboard interview's `found_sources` default lists the folders the workspace holds, and
  a role's `model:` reaches the headless run.

## 0.22.3 (2026-12-07)

- crewkit 0.55.1: the generated crew's map names every folder a workspace keeps, onboarding records the
  folder's vcs kind, and the vcs defaults keep what a workspace records.

## 0.22.2 (2026-12-07)

- crewkit 0.53.2: a project's own repository, as a source, reads its documentation; outlines index documents only.

## 0.22.1 (2026-12-07)

- crewkit 0.53.1: `workspace init --spec` picks up from the interview's open question.

## 0.22.0 (2026-12-07)

- crewkit 0.53.0: shallow sparse git sources (a repository read for its `docs/` is a few megabytes), the project's
  own repository as a folder source of its checkout, `knowledge sync` rewrites the outline and the list, launchers
  matched by what they run, and `credentials exec` to give a command its key.
- The onboarding `credentials` answer may name what a file holds and the variable it is given as.

## 0.21.2 (2026-12-07)

- `developer knowledge outline` indexes every source, each page and section linked to the original, and the ingest guide's notes link each key point there. On crewkit 0.52.0.

## 0.21.1 (2026-12-07)

- `developer workspace resolve` carries the `knowledge` and `browser` fields the skill reads; its own resolve had neither.

## 0.21.0 (2026-12-07)

- Onboarding asks whether Claude in Chrome is installed (`browser`; `developer browser --ws <ws> status | set`), and the skill checks it at every session start: it asks when nothing is recorded, or calls `tabs_context_mcp` and holds the browser flows until the owner reconnects it. On crewkit 0.51.0.

## 0.20.0 (2026-12-07)

- Onboarding asks where keys are kept (`credentials`, after the knowledge sources); `developer credentials --ws <ws> list | add | remove | ask` names them, the guard keeps every role out of them, and a workspace source behind a login connects with one (`developer knowledge credential`). On crewkit 0.50.0.

## 0.19.1 (2026-12-07)

- Source notes share the workspace notes' frontmatter (`type: reference`); the knowledge folder's guide says so. On crewkit 0.49.0.

## 0.19.0 (2026-12-07)

- Setup's interview names the project's knowledge sources and ends with `developer knowledge sync` and the ingest flow; the map and `knowledge/README.md` say where source notes live and how they differ from the crew's own. On crewkit 0.48.1.

## 0.18.0 (2026-12-07)

- The Lead reads `knowledge` from `workspace resolve` and offers `developer knowledge sync` for a stale source and the ingest flow (`developer knowledge guide`) for one its notes are behind; a flow that needs the background reads `knowledge/sources.md` first. On crewkit 0.47.0.

## 0.17.0 (2026-12-07)

- The onboarding asks where the project's own knowledge lives (docs/, ADRs, requirements, a vendor's site), defaulting to the folders beside `agents/`, and declares each answer as a knowledge source (crewkit's docs/knowledge.md); the skill names `developer knowledge --ws <ws> list`. `scripts/push.sh` runs `crewkit denylist` before every push. On crewkit 0.46.2.

## 0.16.2 (2026-12-07)

- crewkit's background-work rules are appended to every role prompt by the renderer, and the copies in knowledge/rules.md and procedure-subagents.md are gone. On crewkit 0.45.2.

## 0.16.1 (2026-12-07)

- The README and docs revised for length and plainness, with no fact or command changed; on crewkit 0.45.1.

## 0.16.0 (2026-12-06)

- On crewkit 0.45.0, and in its standard: README.md in the standard's sections, with the reference (guard, gates,
  second opinion, catalog, language profiles, CrewAI) moved to `docs/`; AGENTS.md renders the hand-written brief
  from `src/developercrew/render/agents_brief.md` ahead of the index; a CHANGELOG.
- The workspace layout drops its `*.md`, `deck/`, `deployments/` and `**/.gitignore` rules: the SDLC deliverables
  live in `sdlc/`, deployments under `targets/<target>/deployments/`, and crewkit's base names `.gitignore`.

## 0.15.2 (2026-12-06)

- The rendered index is AGENTS.md, with CLAUDE.md pointing at it.

## 0.15.1 (2026-12-06)

- On crewkit 0.44.2.

## 0.15.0 (2026-12-06)

- SDLC deliverables in sdlc/.

## 0.14.0 (2026-12-06)

- On crewkit 0.43.0.

## 0.13.0 (2026-12-06)

- On crewkit 0.42.0.

## 0.12.0 (2026-12-06)

- On crewkit 0.41.0.

## 0.11.0 (2026-12-06)

- On crewkit 0.40.0.

## 0.10.0 (2026-12-06)

- On crewkit 0.39.0.

## 0.9.0 (2026-12-06)

- On crewkit 0.38.0.

## 0.8.0 (2026-12-06)

- On crewkit 0.37.0.

## 0.7.1 (2026-12-05)

- On crewkit 0.36.0.

## 0.7.0 (2026-12-05)

- On crewkit 0.34.0.

## 0.6.0 (2026-12-05)

- On crewkit 0.32.0.

## 0.5.0 (2026-12-05)

- Built from crew.spec.yaml on crewkit 0.31.0; workspaces rebuild to a fixed point; onboarding settings as an interview.

## 0.4.0 (2026-12-04)

- Models per role and task, crewkit v0.25.0.

## 0.3.0 (2026-12-04)

- Worktrees beside their repository, crewkit v0.24.0.

## 0.2.0 (2026-12-04)

- On crewkit v0.22.0.
