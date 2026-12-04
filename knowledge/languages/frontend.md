---
language: frontend
name: Browser frontends in TypeScript and JavaScript
extensions: [".ts", ".tsx", ".js", ".jsx", ".vue", ".svelte", ".css"]
exclude: ["node_modules/", "dist/", "build/", "coverage/", "out/", ".next/", ".svelte-kit/", ".nuxt/", ".output/", "storybook-static/", "playwright-report/", "test-results/"]
manifests: [package.json]
comments:
  line: ["//"]
  block:
    - open: "/*"
      close: "*/"
    - open: "<!--"
      close: "-->"
  doc_block:
    - open: "/**"
      close: "*/"
  ignore: ['^#!', '^/// <reference', '@ts-expect-error', '@ts-ignore', 'eslint-disable', 'prettier-ignore', 'stylelint-disable', 'svelte-ignore', '@vite-ignore', 'webpackChunkName', '__PURE__', 'c8 ignore', 'v8 ignore', '^/\*!']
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

# Browser frontends in TypeScript and JavaScript

The code a browser runs: components, pages, styles and the client side of a full stack app. Server
code, such as an API handler or a Next.js route handler, stays under `typescript-node`; a repository with
both gets both profiles, one Engineer each, in turn in the slug's one worktree. Everything
`typescript-node` says about the package manager, lockfiles, `npx --no --`, TypeScript pins and
error handling holds here and is not repeated.

## Toolchain
- Selected at intake when `package.json` depends on a UI framework (`react`, `next`, `svelte`, `vue`, `solid-js`, `astro`) or the tree holds `.tsx`, `.jsx`, `.vue` or `.svelte` files, or static `index.html` with its own scripts and styles.
- The framework, its version and its build tool are the target's own; a product follows the template it starts from.
- Build config by its file: `vite.config.*`, `next.config.*`, `svelte.config.js`, `nuxt.config.*`, `astro.config.*`. Build output (`dist/`, `.next/`, `.svelte-kit/`, `out/`) is never committed and the gates skip it.
- Unit and component tests: Vitest where `vitest.config.*` or `vitest` is a devDependency, with `@testing-library/<framework>` for components; Jest only where the repository already runs it.
- Browser tests: Playwright where `playwright.config.*` exists; the target's own runner otherwise.
- Lint: the target's `eslint.config.*` or oxlint config with its framework plugin (`eslint-plugin-react-hooks`, `eslint-plugin-svelte`, `eslint-plugin-vue`, `@next/eslint-plugin-next`); `stylelint` for CSS where the repository has a config.

## Commands
```sh
npm ci
npm run build  # the production build; its size report is the bundle number below
npx --no -- vite preview --port 4173  # serve the built output, never the dev server, for every browser check
npx --no -- vitest run  # unit and component tests
npx --no -- vitest run src/cart.test.tsx -t 'adds an item'  # one test
npx --no -- playwright install --with-deps chromium  # once per machine or image
npx --no -- playwright test --project=chromium  # the browser layer
npx --no -- playwright test e2e/cart.spec.ts -g 'checkout keyboard path' --repeat-each=20  # one browser test, at volume for a flake
npx --no -- eslint . --max-warnings 0
npx --no -- tsc --noEmit -p tsconfig.json  # svelte-check or vue-tsc --noEmit where the framework needs its own
npx --no -- stylelint '**/*.css' --max-warnings 0  # where the repository has a stylelint config
```

## Idioms a maintainer expects
- Components follow the framework's own conventions as the target writes them: React function components and hooks under the rules of hooks, Svelte's reactive statements and stores in Svelte 4 (runes only where the target is on Svelte 5), Vue single file components in whichever of the Composition or Options API the file already uses, Next.js app router server and client components split where the target splits them.
- State lives where one owner can hold it; a fetch runs once per need through whatever data layer the target uses, never in a render body.
- Styling follows the target: Tailwind classes where it uses Tailwind, CSS modules or scoped `<style>` where it uses those. No new styling system arrives with a change.
- Client code reads only public configuration; anything that needs a credential runs on the server side, in a route handler, and the client calls it.
- Tests query by role and accessible name (`getByRole('button', { name: 'Save' })`), not by class or test id, so a test that passes also shows the control can be found by a screen reader.

## Accessibility
The bar is WCAG 2.2 at level AA, checked by a tool in CI and by hand on the keyboard path.
- **Semantic elements.** A button is a `<button>`, a link an `<a href>`, a list a list, headings in order, one `<main>`. A `div` with a click handler fails.
- **Labels.** Every input has a `<label>` or `aria-label`, every image an `alt` (empty when decorative), every icon button an accessible name.
- **Keyboard path.** Every action a mouse reaches is reachable and operable with Tab, Shift+Tab, Enter, Space and Escape, in a visible order, with no trap; a dialog moves focus in and returns it on close. A browser test walks the main path by keyboard alone.
- **Focus visible.** A focused control shows an indicator; `outline: none` without a replacement fails.
- **Contrast.** 4.5:1 for body text, 3:1 for large text and for the edges of controls.
- **Automated check.** axe-core in CI, through `@axe-core/playwright` (`new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()`) or the target's equivalent, on every page the change touches, asserting zero violations with impact `serious` or `critical`. Lesser findings are recorded, not hidden. The tags and package names are from memory and not yet run here.

## Browser tests
- The browser layer is a named layer in the plan's `layers` list, so the test-layers gate fails a branch that adds none:

      layers:
        - name: unit
          path: ["src/**/*.test.ts", "src/**/*.test.tsx"]
        - name: browser
          path: ["e2e/**/*.spec.ts", "integrationTests/**/*.spec.ts"]

- A browser test runs against the production build served by preview or by the target running the component, not the dev server, and against stock upstream where the UI talks to it.
- It asserts what a user sees and does: the text, the role, the URL, the network response, never a component's internal state.
- A Playwright run inside a container goes to the Soak operator, who owns Docker; a target that runs its harness that way names the script (`test:e2e:docker`, say).

## Visual checks
- Screenshots of every page the change touches, at phone width (390 by 844) and desktop width (1440 by 900), in light and dark mode where the target has both, taken through whatever browser automation the session has: the Chrome extension's tools, or a Playwright script with `page.setViewportSize`.
- Saved under the folder's `evidence/<date>/screens/`, named `<page>-<width>-<theme>.png`, with the commit and the command or tool that took each. A claim that a layout works at a width names its screenshot.
- Where the target keeps visual snapshot tests (tagged `@visual` and run with `toHaveScreenshot`, say), a changed snapshot is updated by its own command in its own commit, and the old and new images are read side by side before it is.

## Performance budget
Numbers are measured on the production build and recorded in the folder; a number from memory is not a budget.
- **Bundle size.** After `npm run build`, the gzipped size of each entry and route chunk, measured from the files the build writes (`gzip -c dist/assets/<chunk>.js | wc -c` per chunk for Vite, the same over `.next/static/chunks/` for Next.js), not from a size column a build tool may drop between versions. Recorded on the base and on the branch; growth past what `plan.md` budgets is a finding.
- **Largest contentful paint.** On the preview build, by `npx lighthouse <url> --only-categories=performance --output=json --output-path=<evidence>/lh-<page>.json --chrome-flags=--headless`, read from `audits['largest-contentful-paint'].numericValue`, or a `PerformanceObserver` on `largest-contentful-paint` in a Playwright test. Three runs each on base and branch, the median recorded with the machine and throttling. Google's threshold for good is 2.5 s at the 75th percentile of real users; a lab run on this machine is a comparison between base and branch, not that measurement.

## No secret in the client
- Build tools inline public environment variables into the shipped JavaScript by prefix: `NEXT_PUBLIC_`, `VITE_`, `PUBLIC_` in SvelteKit, `NUXT_PUBLIC_`, `VUE_APP_`. A key, token or password under one of those prefixes is shipped to every visitor and fails review.
- After the build, grep the output (`dist/`, `.next/static/`, `.svelte-kit/output/client/`) for every secret value the test environment uses and for tokens, home paths and session links; one hit is a must-fix. Source maps that ship publicly are read the same way.
- A server's operations API credential never reaches the browser; the UI calls a resource that holds it.

## Comments
- Syntaxes: `//` line, `/* */` block, `/** */` doc, `<!-- -->` in `.vue`, `.svelte` and HTML templates, `/* */` in CSS. Tooling comments are exempt: the TypeScript and ESLint suppressions, `stylelint-disable`, `svelte-ignore`, `/* @vite-ignore */`, `webpackChunkName`, `__PURE__` annotations. A suppression still states its reason.
- Rule: at most two lines, one where possible, as in `typescript-node`. JSX comments (`{/* ... */}`) obey it too; the gate does not see them, since they open with a brace, so the Reviewer reads them.

## Size limits
They bind new and changed code; a change never splits an upstream file to meet one.
- File: 300 lines without blanks and comments. A single file component counts its template, script and style together; past 300, split it into child components.
- Function: 50 lines, the JSX or template a function returns included. The gate measures a function with a brace body; an arrow component whose body is a parenthesised JSX expression is not measured, so `eslint -c <crew>/src/developercrew/config/lint/crew.eslint.config.mjs` with `max-lines-per-function` is its check.
- Parameters, nesting and complexity as in `typescript-node`; props arrive as one object.
- CSS: one file per component or page as the target lays it out, no selector deeper than three levels.
- Diff: about 200 changed non-test lines, one concern; screenshots and snapshots do not count.

## Duplication and bloat
- `npx jscpd@5 --min-tokens 50 --exit-code 1 src` as in `typescript-node`; `npx knip@6` finds unused files, exports and dependencies, and its framework plugins name the entry points. Neither has run here on a `.vue` or `.svelte` tree.
- Before writing a component, search the target's component directory and its UI library (`@radix-ui/*`, say, or whatever the target's package manifest names); a second button, dialog or form field next to the library's is a finding.

Strip on sight:
- `useEffect` or a watcher that copies one piece of state into another; derive it instead.
- `useMemo` and `useCallback` with no measured cost behind them, `React.memo` on a component whose props change every render.
- Wrapper components that pass every prop through, a context with one consumer, a hook called once.
- `aria-*` attributes that repeat what the element already says (`role="button"` on a `<button>`).
- A CSS rule no selector in the change matches, `!important` without a reason, vendor prefixes the build already adds.
- Snapshot tests of a whole component that check one string.

## Dependencies
- As in `typescript-node`. A UI library or framework major is its own change with its own plan, never carried by a feature.
- Bundle cost is part of a new dependency's review: the branch's bundle number beside the base's.

## Soak and load
- A frontend soaks in a browser held open: a Playwright script that walks the main path in a loop for the soak's length against the production build, logging `performance.memory.usedJSHeapSize` (Chromium only), the DOM node count from `document.getElementsByTagName('*').length`, open WebSocket and EventSource connections, and console errors, every 60 s, as JSON.
- A leak is heap or node count climbing across hours after a forced GC (`--js-flags=--expose-gc` and `gc()` in the page). A heap snapshot through the Chrome DevTools protocol an hour apart names the retained objects.
- Load on the server side is the `typescript-node` profile's; the browser loop is one user, not load.
