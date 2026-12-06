# Survey the repository (no issue given)

1. **Intake** (`intake`, Lead): fill the intake sheet: license, governance and CONTRIBUTING, issue
   and PR templates, CI and required checks, maintainer activity, and where the company's business
   runs through the code (the paths a paying customer walks).
2. **Clone and baseline** (`baseline`, Scout with the Engineer's language profile): clone to
   `<clone_root>/<org>/<repo>`, the org in lower case, with `upstream` fetch-only and a
   push URL that cannot resolve; no fork. A local target is not cloned (**A local target** (`flows/local-target.md`)). Detect the languages and pick profiles from
   `<crew>/knowledge/languages/`: each profile's `manifests` and `extensions` name what selects it.
   A `package.json` selects `typescript-node` for server and library code and `frontend` for a UI,
   which is code under `.tsx`, `.jsx`, `.vue`, `.svelte` or browser `.css` files, or a dependency on
   React, Next.js, Svelte, Vue or Solid; a repository with both gets both profiles, one Engineer each. Build, run, and record the full suite's counts on the default
   branch. Then the engineering intake (`engineering_intake`, Scout): how upstream builds and tests
   a change, from its agent files, design notes, test harnesses, CI selectors and pinned review
   prompts, into `<record>/UPSTREAM-PRACTICE.md` and its JSON.
3. **Soak and load harness** (`soak_harness`, Soak operator): run the software as a customer would,
   under representative load and injected faults, and record memory, handles, processes and
   threads, latency and errors over time. A short trial first, then an hour.
4. **Analysis**, as one Workflow of parallel lenses, each finding with evidence and a reproduction.
   A lens that needs the running software reads the soak's recorded output or asks the Soak
   operator for a run; no lens starts a container itself.
   - Cartographer: the catalog of the whole tree,
     `uv run --project <crew> developer catalog build --profile <language> --dir <checkout> --out <target>/state/catalog.json`;
     duplicate and near-duplicate clusters; dead code, from symbols with no caller by name,
     confirmed through the LSP before it counts.
   - Leaks: growth in memory, handles, processes or zombies across the soak, with the suspect.
   - Performance: profiles under load, hot paths, p95 and p99, allocation.
   - Resilience and correctness: kill, restart, network faults, races, error paths.
   - Dependencies: `uv run --project <crew> developer gates deps --profile <language> --dir <checkout>`, and what
     upgrading costs.
   - Tracker: open issues and PRs, their age, which findings confirm or duplicate them.
   A skeptic reproduces each finding before it counts (`confirm_reproduction`).
5. **Recommendation** (Lead): rank the defects that survived by impact on the customer's path and
   strength of evidence, and the needs a plugin or app could meet (`product_intake`, Scout) by who
   they serve. Put the top few of each to the owner as a survey. Continue with a defect under
   **Carry an issue** (`flows/carry-issue.md`), or with a product under **Build a product** (`flows/build-product.md`).
