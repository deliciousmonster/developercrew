---
language: wasm-components
name: WebAssembly component apps
extensions: [".rs", ".wit"]
exclude: ["target/", "wit/deps/"]
manifests: [Cargo.toml, Cargo.lock]
comments:
  line: ["//"]
  doc_line: ["///", "//!"]
  block:
    - open: "/*"
      close: "*/"
  doc_block:
    - open: "/**"
      close: "*/"
  doc_stop: '^(?:///|//!)\s*#\s'
  max_lines: 2
  doc_max_lines: 2
limits:
  file_lines: 500
  file_stop: '^#\[cfg\(test\)\]'
  function_lines: 50
functions:
  body: braces
  quotes: ['"']
  start: '^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?(?:extern\s+"[^"]*"\s+)?fn\s+([A-Za-z_]\w*)'
classes:
  start: '^\s*(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait)\s+([A-Za-z_]\w*)|^\s*(?:interface|world|resource|record|variant|flags)\s+(%?[a-z][\w-]*)'
duplication:
  min_tokens: 50
dependencies:
  outdated: cargo outdated --root-deps-only --exit-code 1
  audit: cargo audit -D warnings
---

# WebAssembly component apps

Apps a host runtime loads as WebAssembly components against a WIT world the host defines: the guest
side of the component model, compiled to `wasm32-wasip2`. The gates read the Rust guest and the WIT
files with this profile. A guest in Go, Python or JavaScript is also gated with the `go`, `python`
or `typescript-node` profile on its own files; a C# guest has no profile here yet. The component
rules below hold for every guest language. The host itself, in Rust, is the `rust` profile's, Runtime
hosts.

## Toolchain

- The host names the worlds it serves, their WIT packages and versions, and which guest
  toolchains each world admits. Read them from the host's `wit/` tree and its app documentation at
  the commit the product targets; a world that exports owned resource handles or async functions
  may be reachable from Rust's `wit-bindgen` alone, and a reduced world with plain records serves
  the rest.
- Vendor the host's WIT under the app's `wit/deps/` exactly as the host's template does, and never
  edit it there; a change to the world goes to the host's tracker.
- Rust: `wit-bindgen` with `cargo build --target wasm32-wasip2 --release`, or `cargo component` where
  the host's template uses it. Honour the template's `.cargo/config.toml` pin of the host SDK.
- Go: TinyGo with the `wasip2` target, `tinygo build -target=wasip2 --wit-package wit --wit-world <world> -o app.wasm .`.
- Python: `componentize-py -d wit -w <world> componentize app -o app.wasm`.
- JavaScript: `jco componentize app.js --wit wit --world-name <world> -o app.wasm`.
- C#: `componentize-dotnet`, the `BytecodeAlliance.Componentize.DotNet.Wasm.SDK` package, with the
  WIT listed in the project file and `dotnet build -c Release`.
- These commands are from each toolchain's documentation and are expected, not run here; the
  host's own template and its build script win where they differ.

## Commands

```sh
# the component builds for the host's target
cargo build --target wasm32-wasip2 --release --locked
# the component is valid and exports the world the host expects
wasm-tools validate target/wasm32-wasip2/release/<app>.wasm
wasm-tools component wit target/wasm32-wasip2/release/<app>.wasm
# guest logic as plain Rust, off the wasm target
cargo nextest run --locked
cargo clippy --all-targets --locked -- -D warnings
cargo fmt --all --check
```

The integration test loads the built component into the host the way a user deploys it, the host's
own deploy command into a scratch root, and drives it over the host's protocols. A unit test of the
guest logic proves nothing about the component boundary.

## WIT and semver

- Each WIT package has its own semver. Under `0.x` the minor is the break-bearing position: a
  patch may add an interface, a function, or a case to a type the guest never has to construct or
  match exhaustively; removing, renaming or re-signing anything is a minor, and so is adding a case
  to a type the guest must handle exhaustively.
- A product pins the package versions it was built against and records them beside the soak that
  proved it. Where the host refuses a component built against a different interface hash, that hash
  is recorded too, and a host release that moves it needs a rebuild and a retest.
- A host that serves an old minor for a stated window still serves it only for that window; the
  product's README names the host releases it ran against.

## Host build cache and ABI changes

- A host that compiles components itself keeps a build cache keyed on its interface identity, an
  ABI or interface hash over its WIT and SDK. After a change to the host's WIT, its SDK or the
  host release, clear that cache whole, as the host's documents name it, before rebuilding: an
  invalidator that fires only on a stored hash that is present and different, or that clears one
  subtree, leaves stale components and generated projects behind.
- A host's own cleanup recipe can miss its cache's real location; read where the compiler writes
  before trusting a glob.
- Rebuild and retest the component after any host release that moves its interface hash, and record
  the hash the soak ran against (WIT and semver, below).
- Generated bindings and baselines are proved current by a test beside their generator; a WIT edit
  runs that test too (`rust.md`, Workspaces).

## Epoch deadlines and blocking

- A host that runs guests with epoch interruption sets a deadline per store and refreshes it before
  each call into the guest; a guest that computes past its deadline traps, and the trap can poison
  the store for the next request. Keep each entry bounded, chunk long work across calls or a
  scheduled task the world provides, and never spin waiting on the host.
- A guest has no threads unless the world gives them, and blocking I/O blocks the instance; use the
  host's async or streaming interfaces where the world has them.

## Schema first

- Where the host derives storage, routes and permissions from a schema, write the schema first: the
  tables, their keys and indexes, and what each exports. The guest writes only the tables the schema
  declares, and a host may refuse every other write.
- Read the host's key rules before choosing a key: hosts reserve separators and prefixes, and a key
  carrying one can write, read back by exact key, and never appear in a list or replicate. Mint ids
  from the host's id function rather than the guest's own randomness.
- Routes follow the host's prefix and resource root; test the route a user calls, not the one the
  template's README shows.

## Comments

The Rust profile's rules hold for Rust guests. In WIT, `///` is a doc comment and `//` a plain one;
both count against the two-line limit, and a doc comment states the contract, not the history.

## Size limits

The Rust profile's limits hold for a Rust guest. A WIT world the product defines for itself, such as
an interface between two of its own components, keeps one interface per concern.

## Duplication and bloat

- Generated bindings are never committed where the template generates them at build time, and the
  gates skip `target/` and `wit/deps/`.
- Before writing a helper, check what the host's SDK and world already give: id minting, time,
  logging, storage, HTTP. A guest copy of a host function is bloat and drifts.
- Each guest language's own profile holds for its own files.

## Dependencies

- Every crate a Rust guest pulls must build for `wasm32-wasip2`; one that needs threads, a native
  library or raw sockets fails at build time or traps at run time. Prefer the host SDK's facilities.
- Component size is a cost the host pays at load: read the built component's size before and after
  a dependency change, and record it.

## Soak and load

- Soak the component deployed into the host from the bundle that would publish, its sha256
  recorded, under the host's production mode with authentication enforced.
- Sample the host's per-instance memory and the instance pool's size, not only the process RSS; an
  instance pool that never shrinks under steady load is the guest's leak or the pool's.
- A trap rate above zero under steady load is a failure, and its message names the entry point.
