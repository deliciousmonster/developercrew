---
language: typescript-node
name: TypeScript and JavaScript on Node.js
extensions: [".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"]
exclude: ["node_modules/", "dist/", "build/", "coverage/"]
manifests: [package.json]
comments:
  line: ["//"]
  block:
    - open: "/*"
      close: "*/"
  doc_block:
    - open: "/**"
      close: "*/"
  ignore: ['^#!', '^/// <reference', '@ts-expect-error', '@ts-ignore', 'eslint-disable', 'prettier-ignore', 'c8 ignore', '^/\*!']
  doc_stop: '^\*?\s*@[a-zA-Z]'
  max_lines: 2
  doc_max_lines: 2
limits:
  file_lines: 300
  function_lines: 50
functions:
  body: braces
  quotes: ['"', "'", "`"]
  regex_literals: true
  start: '^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)|^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*(?::[^=]+)?=>|^\s*(?:(?:public|private|protected|static|async|override|readonly|get|set)\s+)*(?!(?:if|for|while|switch|catch|return|function)\b)([A-Za-z_$#][\w$]*)\s*\([^)]*\)\s*(?::[^{;]+)?\{'
classes:
  start: '^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)'
duplication:
  min_tokens: 50
dependencies:
  outdated: npm outdated
  audit: npm audit --audit-level=high
---

# TypeScript and JavaScript on Node.js

## Toolchain
- Node project: `package.json`. TypeScript when `tsconfig*.json` exists or `typescript` is a devDependency; otherwise JavaScript, maybe typed by JSDoc under `checkJs`.
- `"type": "module"` makes `.js` ESM; `.mjs`/`.mts` and `.cjs`/`.cts` override per file. Keep what the file uses.
- The lockfile names the package manager: `package-lock.json` npm, `pnpm-lock.yaml` pnpm, `yarn.lock` yarn, `bun.lock` or `bun.lockb` bun; `packageManager` confirms it. Use only that one; never add a second lockfile.
- Build: `scripts.build`; `tsc -b` when tsconfig has `references`; a bundler by its `*.config.*`. Monorepo: `workspaces`, `pnpm-workspace.yaml`, `turbo.json`.
- Tests: `.mocharc.*` is mocha; `node --test` in `scripts.test` is the node runner.
- Lint and format: `eslint.config.*` is flat config, the only kind ESLint 10 reads; `.eslintrc.*` means ESLint 8, or 9 under `ESLINT_USE_FLAT_CONFIG=false`; `.oxlintrc.json`; `.prettierrc*`.
- Pins to honour: `engines.node`, `.nvmrc`, `.node-version`, `volta`, the exact `typescript` version. The CI matrix names the Node lines tested; run the lowest too.
- As of 2026-09, `typescript@latest` is 7.x, the native compiler with only an `unstable/*` JS API, and typescript-eslint 8.x peers `typescript <6.1.0`. A repo on typescript-eslint stays on TS 6.0 or older; a fix never bumps it.

## Commands
`npx --no --` runs the project's own binary or fails; plain `npx` without a TTY fetches it from the registry.
```sh
npm ci  # exactly the lockfile; fails if package.json disagrees
npm run build --if-present
node --run start  # skips pre/post hooks, unlike npm run
npm test  # the suite as CI runs it
node --test --test-name-pattern='^parses empty$' test/parse.test.ts  # one test; stripped types need imports naming .ts
npx --no -- mocha --grep 'parses empty' test/parse.test.js  # one test, mocha
node --test --test-randomize  # Node 24.16+; no race detector, this finds order dependence; replay: --test-random-seed
node --trace-warnings --pending-deprecation --unhandled-rejections=strict dist/index.js  # nearest thing to a sanitizer
npx --no -- mocha --forbid-only --fail-zero --check-leaks  # strict mocha; a hang without --exit means leaked handles
npx --no -- eslint . --max-warnings 0  # lint; warnings fail
npx --no -- oxlint --deny-warnings  # where the repo uses oxlint
npx --no -- prettier --check .  # format check
npx --no -- tsc --noEmit -p tsconfig.json  # typecheck; tsc -b for project references
node --test --experimental-test-coverage --test-coverage-lines=90  # coverage floor, node runner
npx --no -- c8 --check-coverage --lines 90 npm test  # coverage floor, mocha
npm outdated  # exits 1 when anything is behind
npm audit --audit-level=high  # exits non-zero at high or above
npm ls --all  # exits non-zero on missing or invalid dependencies
```

## Idioms a maintainer expects
- Throw `Error` subclasses, never strings; chain with `new Error(msg, { cause })`; errors callers branch on get a stable `code`. A `catch` handles or rethrows.
- Every promise is awaited or returned; one API never mixes callbacks and promises; `async` only where it awaits.
- `node:` prefix on built-ins, and Node before a dependency: `fetch`, `node:test`, `util.parseArgs`, `pipeline` from `node:stream/promises`.
- ESM relative imports carry the extension: `./x.js`, also from `.ts` under NodeNext.
- The `exports` map is the public API. A new export is a minor release, a changed signature or error `code` a major one; types change in the same commit.
- `strict` stays on: `unknown` and narrowing, not `any`; `import type` for types. Code run by type stripping avoids `enum`, `namespace` and parameter properties.
- camelCase values, PascalCase types and classes, UPPER_SNAKE only for constants; file names follow the repo.
- Tests mirror the repo's layout, use `node:assert/strict`, name one behaviour each and close servers and timers in `after`. The regression test fails on the base commit.
- Prettier owns formatting: untouched lines stay untouched, no drive-by renames.
- A `.changeset/` directory means the PR carries a changeset.

## Comments
- Syntaxes: `//` line, `/* */` block, `/** */` JSDoc or TSDoc. Tooling comments are exempt: `#!`, `/// <reference>`, `@ts-expect-error`, `eslint-disable`, `prettier-ignore`, `c8 ignore`, `/*!` banners. A suppression still states its reason.
- A regex misreads strings and regex literals, so tokenize: `oxc-parser` `parseSync(file, src).comments` gives type and range; in an ESLint rule, `sourceCode.getAllComments()`.
- Rule: at most two lines, one where possible. Say why, not what the next line does. No history or issue numbers, no commented-out code, no JSDoc `{type}` repeating the signature. Doc comments on exports keep the budget unless the repo's lint demands `@param` tags.
- `no-warning-comments` flags TODO and FIXME. ESLint 9+ warns on stale suppressions; `--report-unused-disable-directives` makes them errors. No core rule caps a comment's line count; the crew's checker does.

## Size limits
They bind new and changed code; a fix never splits an upstream file to meet one.
- File: 300 lines without blanks and comments, one responsibility read in one sitting. `max-lines`, default 300, counts both until `skipBlankLines` and `skipComments` are set.
- Function: 50 lines, one screen and a test of its own. `max-lines-per-function`, default 50, same two options.
- Parameters: 3 positional, then an options object, which grows without breaking callers. `max-params`, default 3.
- Nesting: depth 3, callbacks 3, complexity 10; early returns flatten. `max-depth` (default 4), `max-nested-callbacks` (10) and `complexity` (20) each need the setting.
- Diff: about 200 changed non-test lines, one concern.

oxlint shares these rule names and options. Check without touching upstream config: `oxlint -c <crew>/src/developercrew/config/lint/crew.oxlintrc.json <files>` (skips nested configs), or `eslint -c <crew>/src/developercrew/config/lint/crew.eslint.config.mjs <files>` with `files` covering `.ts` under typescript-eslint's parser; `--no-config-lookup` leaves `.ts` unmatched.

## Duplication and bloat
- `npx jscpd@5 --min-tokens 50 --exit-code 1 src` exits 1 on any clone; `--baseline-from-ref origin/main --fail-on-new-clones 0` exits 1 only on clones the branch added. Without the `0` it swallows the path.
- `npx knip@6` reports unused files, exports and dependencies, and exits non-zero on any.
- Search the repo's utils and dependencies before writing a helper.

Strip on sight:
- `typeof` and null checks on internal values the types guarantee; validate once, at the public boundary.
- `?.` and `??` on values never nullish; `!` and `as` that quiet the checker.
- `catch (e) { throw e }`, and log-and-rethrow wrappers adding no context.
- `async` around a returned promise, `new Promise` around a promise, `return await` outside `try`.
- One-call wrappers, one-method classes, barrel files, interfaces with one implementation.
- Options, overloads and type parameters no caller uses; flags defaulting to today's behaviour.
- A dependency for what Node ships; leftover `console.log`.
- Tests asserting a mock received what the test passed it, `assert.ok` on a value always truthy, whole-object snapshots checking one field.

Lint help: `no-useless-catch`, `require-await`; typed (oxlint needs `--type-aware` and `oxlint-tsgolint`): `@typescript-eslint/no-unnecessary-condition`, `no-unnecessary-type-assertion`.

## Dependencies
- `^1.2.3` takes minors and patches, `^0.2.3` only patches, `~` patches. Change versions with `npm install pkg@x.y.z`, never by editing the lockfile.
- Breaking: any major, any 0.x minor, a raised `engines.node`, a move to ESM-only, a narrowed `exports` map, a changed peer range. TypeScript minors can break type checks; treat them as majors. `@types/node` tracks the lowest supported Node.
- Read the release notes between the versions; `npm diff --diff=pkg@old --diff=pkg@new` shows the published code change.
- `npm install --min-release-age=7` and `npx npm-check-updates@23 --cooldown 7` skip versions under a week old, giving a hijacked release time to be pulled. Evaluate with `--ignore-scripts`.
- Prove it: record `npm ci && npm test` on the base commit; bump one package per commit; then fresh `npm ci`, build, typecheck, lint, test, `npm ls --all`, `npm audit`. `git diff --stat` on the lockfile shows only intended packages moved.
- A fix PR carries a bump only when the fix needs it.

## Soak and load
- Run the built output, not a watcher: `NODE_ENV=production node --heapsnapshot-signal=SIGUSR2 dist/server.js`. A small `--max-old-space-size=256` makes a leak fail sooner.
- Load: `npx autocannon@8 -c 50 -d 3600 -j http://127.0.0.1:3000/route > run.json`, `-R 2000` for a fixed rate; read p99 latency, errors and non-2xx. A library gets a script driving its public API in a loop.
- CPU: `node --cpu-prof --cpu-prof-dir=prof dist/server.js` under load writes a `.cpuprofile` for DevTools, only on a clean exit, so handle SIGINT. clinic@13 wrote no report on Node 24.16.
- Log as JSON every 10 to 60 s: `process.memoryUsage()` (`rss`, `heapUsed`, `external`); handles from `process.getActiveResourcesInfo().length`; `monitorEventLoopDelay()` p99; GC pauses via a `PerformanceObserver` on `gc`; fds via `lsof -p PID | wc -l`. Threads: the libuv pool (`UV_THREADPOOL_SIZE`, default 4) plus workers.
- A leak is `heapUsed` or handle count climbing across hours after GC. Snapshot an hour apart with `kill -USR2 PID`; comparing them in DevTools Memory names the growing constructor.
