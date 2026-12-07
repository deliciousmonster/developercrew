# Build a product

Starts at G2: `developer sdlc status` shows the project's design approved, and each slug is a TASK
row in `sdlc/development.md`. Before that, the stage's own task runs (`draft_requirements`,
`solution_design`, `plan_development`). Follow `<crew>/src/developercrew/config/tasks.yaml` along the product track: `product_intake`, `soak_harness`,
`context_brief`, `design`, `design_review`, `framing_review`, `catalog_lookup`, `build_change`,
`break_change`, `quality_lens`, `operator_experience_lens`, `reproduce_must_fix`,
`consolidation_sweep`, `apply_consolidation`, `verify_consolidation`, `platform_legs`,
`release_gates`, `parity_review`, `soak_change`, `write_product_docs`, `docs_parity`,
`release_package` and `prepare_outbound_act`. Code starts only after `framing_review` ends on
`Verdict: sound`, or on the owner's word recorded in the folder, as the slug's half of G2. `break_change`, `quality_lens`,
`operator_experience_lens` and `reproduce_must_fix` repeat with fresh Reviewers until a round
reproduces no must-fix, and a fifth round without a clean one goes to the owner. A `docs_parity`
must-fix returns the drafts to `write_product_docs`. `release_gates` records a named gate or the
second opinion as not run until it exists, which is not a pass. Stop at `publish_release` and at
posting `draft_announcement`'s drafts: each waits on the owner naming it. A defect in the target
found on the way goes to **Carry an issue** (`flows/carry-issue.md`).
