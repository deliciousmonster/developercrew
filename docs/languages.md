# Language profiles

A profile is `knowledge/languages/<language>.md`: YAML frontmatter the gates read, then prose the
Engineer works from (toolchain, commands, idioms, comments, size limits, duplication and bloat,
dependencies, soak and load). Intake picks the profile from the target's manifests and the target's
guide records it; the Scout builds the baseline with it; the Engineer renders once per profile. A
polyglot slug gets one Engineer per language, working in turn in the slug's one worktree under one
Reviewer. `frontend` and `typescript-node` share `package.json` as their manifest; intake tells them
apart by where the code runs, as the frontend profile's Toolchain says, and a full stack repository
takes both.

| Field | Meaning |
|---|---|
| `language` | The profile's name, equal to its file name |
| `name` | The language as a reader names it |
| `extensions` | File suffixes the gates read |
| `exclude` | Path prefixes the gates skip, such as build output and vendored code |
| `manifests` | Files that select the profile at intake; a branch that changes one runs the deps gate |
| `comments.line`, `comments.doc_line` | Line comment prefixes, doc prefixes checked first |
| `comments.block`, `comments.doc_block` | Block delimiters as `open` and `close` pairs |
| `comments.ignore` | Patterns for directive lines that are not prose, such as a build tag |
| `comments.doc_stop` | A pattern after which a doc comment's lines stop counting, such as its tags |
| `comments.max_lines`, `comments.doc_max_lines` | The limits, in lines that carry text; `unlimited` turns doc comments off |
| `limits.file_lines`, `limits.function_lines` | Size limits in lines of code, blanks and comments left out |
| `limits.file_stop` | A pattern after which a file's lines stop counting, such as a test module |
| `functions.body` | `braces` or `indent` |
| `functions.start` | A pattern for the line a function starts on; its first group names it |
| `functions.quotes` | String delimiters; a tripled one is a multi-line string |
| `functions.regex_literals` | True where `/.../` literals exist, so `//` inside one is not a comment |
| `classes.start` | A pattern for the line a class, struct or other type body starts on, for the catalog |
| `duplication.min_tokens` | The smallest token window counted as a duplicate |
| `dependencies.outdated`, `dependencies.audit` | Shell commands that exit non-zero on a finding |

The patterns are heuristics: a function signature that opens a brace outside its parentheses, or a
regex literal after an identifier, can mislead them, and the Reviewer's quality lens reads design
the gates cannot.

Where a profile names a linter's size rules, the config lives in `src/developercrew/config/lint/` with the limits
the profile states, so a target's own config is never touched: `go-size.yml` for golangci-lint v2,
and `crew.oxlintrc.json` and `crew.eslint.config.mjs` for TypeScript and JavaScript. The ESLint config
takes the TypeScript parser from the target's own install and skips `.ts` without one. Measured on
darwin: oxlint 1.83.0 loads the oxlint config and reports its rules, and ESLint 9.39.4 reports on
`.js` with no TypeScript parser installed. golangci-lint was not
installed, so `go-size.yml` has not run.
