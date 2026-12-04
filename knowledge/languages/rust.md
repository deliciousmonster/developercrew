---
language: rust
name: Rust
extensions: [".rs"]
exclude: ["target/"]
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
    - open: "/*!"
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
  start: '^\s*(?:pub(?:\([^)]*\))?\s+)?(?:default\s+)?(?:const\s+)?(?:async\s+)?(?:unsafe\s+)?(?:extern\s+"[^"]*"\s+)?fn\s+([A-Za-z_]\w*)'
classes:
  start: '^\s*(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait|union)\s+([A-Za-z_]\w*)|^\s*impl(?:<[^>]*>)?\s+(?:[\w:<>, ]+\s+for\s+)?([A-Za-z_]\w*)'
duplication:
  min_tokens: 50
dependencies:
  outdated: cargo outdated --root-deps-only --exit-code 1
  audit: cargo audit -D warnings
---

# Rust engineer profile

## Toolchain

- A `[workspace]` table in the root `Cargo.toml` means run everything there with `--workspace`.
- Honour `rust-toolchain.toml` (or legacy `rust-toolchain`), which rustup obeys in that tree; `rust-version` in `[package]` or `[workspace.package]` is the MSRV; `edition` sets language rules.
- Read `.cargo/config.toml`, `clippy.toml`, `rustfmt.toml`, `deny.toml` and `.config/nextest.toml` (dot-prefixed names count too) before building.
- A committed `Cargo.lock` means `--locked`. CI files are ground truth: copy their commands and feature sets first.
- Pointing `HOME` at an empty directory, to keep a test off the real home, also moves `RUSTUP_HOME` and `CARGO_HOME`, so cargo finds no toolchain and refetches every crate. Export both at their real paths first, or set the one variable the test reads instead of `HOME`.

## Commands

```sh
# build every target; fails if Cargo.lock would change
cargo build --workspace --all-targets --locked
# run a binary as users would
cargo run --release --locked -p <crate> -- <args>
# tests; nextest skips doctests
cargo nextest run --workspace --all-features --locked
# doctests
cargo test --doc --workspace --all-features --locked
# one test by exact path
cargo nextest run -p <crate> -E 'test(=module::tests::name)'
# ASan (`thread` is TSan; it segfaulted here on macOS 26, use Linux); triple from `rustc -vV`; --target keeps flags off build scripts
RUSTFLAGS=-Zsanitizer=address RUSTDOCFLAGS=-Zsanitizer=address cargo +nightly test -Zbuild-std --target aarch64-apple-darwin
# undefined behaviour in unsafe code; slow, no FFI
cargo +nightly miri test
# lint as CI does; warnings fail
cargo clippy --workspace --all-targets --all-features --locked -- -D warnings
# format check
cargo fmt --all --check
# typecheck at both feature extremes
cargo check --workspace --all-targets --all-features --locked
cargo check --workspace --no-default-features --locked
# MSRV still builds
cargo +<rust-version> check --workspace --locked
# coverage; doctests on nightly: `--no-report nextest`, `--no-report --doc`, `report --doctests`
cargo llvm-cov nextest --workspace --all-features --lcov --output-path lcov.info
# direct dependencies behind latest; exits 1 if any
cargo outdated --root-deps-only --exit-code 1
# compatible updates the lockfile would take
cargo update --dry-run --verbose
# RustSec; unmaintained, unsound and yanked fail too
cargo audit -D warnings
# bare `cargo deny check` needs a deny.toml; without one every license fails
cargo deny check advisories bans
```

Crates with exclusive features break under `--all-features`; use CI's list there.

## Workspaces

A large workspace makes the full gate a twenty minute build, so it runs once, not in a loop. Where
the target names its own gate set or a wrapper that runs it, that is the gate, in its order.

- Iterate on the cheapest build that validates the step, `cargo build -p <crate>`, and
  `--all-targets` once tests change. When the change is complete, run the per-crate gate once for
  every crate touched: `cargo nextest run -p <crate>`, `cargo fmt --check -p <crate>`, rustdoc with
  its lints denied, then clippy last. Then the workspace gate, once, before the branch is handed back.
- Reverse dependents: a per-crate gate cannot see a crate that depends on the one changed. List them
  with `cargo tree -i <crate> --workspace --depth 1` (the crate's package name, as `cargo metadata
  --no-deps` prints it) and build each before handing back.
- Generated artifacts: the test that proves a committed artifact current (a baseline, a schema, a
  corpus, a WIT file) usually lives with the generator, in another crate. Editing the artifact or its
  source runs the generator's crate too.
- Clippy runs last, or in its own `--target-dir`. Build and clippy use different compiler wrappers,
  so in one target directory each invalidates the other and the workspace compiles twice; a second
  directory doubles the disk instead.
- One target directory per worktree, and one cargo command in it at a time. Never point two lanes at
  one `target/` or set a shared `CARGO_TARGET_DIR`: cargo locks the directory, a second command blocks
  and reads as hung, and a concurrent writer corrupts timings. Never build in the main checkout's or
  another session's target.
- A shared compiler cache (`RUSTC_WRAPPER=sccache`) is what makes a target per worktree affordable;
  it is safe to share across worktrees, grows to tens of gigabytes, and is the first thing reclaimed
  when the disk runs short (`shared-box.md`, The disk floor).
- Gates write their proof inside `target/`: nextest JUnit under `target/nextest/<profile>/`,
  criterion baselines under `target/criterion/`, `cargo llvm-cov` output under `target/llvm-cov/`.
  These are gate output, not build output: copy them to the lane's evidence directory before
  `target/` is deleted, and keep criterion baselines a later benchmark compares against
  (`janitor.md`, The keep-list).
- Anything run as a server, a node or a measurement is a release build from the worktree's own
  target directory, `cargo build --release --locked -p <crate>`, and is run by that path. A binary
  resolved from the path or an install directory is whatever was installed last; check its commit
  stamp or mtime before reading a run as the branch's.
- `cargo doc` exits 0 on a broken intra-doc link unless the rustdoc lints are denied
  (`RUSTDOCFLAGS='-D warnings'`); a deletion is where that gate earns its place.
- Default features compile what the target's CI compiles locally. A feature off by default, and a
  file under `cfg(target_os = "linux")` on any other host, is compiled, linted and tested by nothing
  locally; name it as not run, and lint the feature the change touches by name.
- nextest gives each test its own process, so process-global state never makes two tests collide;
  only an operating system resource (a fixed port, a shared path) does. A test earns a serial group
  by naming that resource. An `#[ignore]` test reports as nothing at all, so read where the target
  runs its ignored tests before adding one.
- A mutation or vacuity check restores the file so its mtime moves; `cp -p` restores the old mtime,
  cargo keeps the object built from the mutation, and the run tests the mutation. Check the mutated
  run compiled before reading its verdict.
- A build killed for memory reruns with `CARGO_BUILD_JOBS=1` or `2` before anything else changes.

## Idioms a maintainer expects

- Return `Result` and propagate with `?`. No `unwrap`, `expect` or `panic!` on a path input reaches in library code. Reuse the crate's error type and error crate; add none. Messages lowercase, no trailing period.
- Keep the existing module layout, `foo.rs` beside `foo/` or `foo/mod.rs`; never mix.
- RFC 430 casing. Getters drop `get_`; conversions use `as_`, `to_`, `into_`.
- Unit tests in `#[cfg(test)] mod tests` at the file's foot; `tests/` uses the public API only; name a regression test for the behaviour.
- `pub(crate)` unless exported; no dependency type in a public signature the crate does not already expose.
- Removing or re-signing a `pub` item, or adding a field to an exhaustive struct, is a major bump; run `cargo semver-checks` when a fix touches the API.
- Take `&str`, `&[T]`, `impl AsRef<Path>`, not `&String` or `&Vec<T>`. Borrow before `.clone()`.
- Every `unsafe` block carries `// SAFETY:`, every `unsafe fn` a `# Safety` doc. Prefer a safe fix.
- Suppress at the narrowest scope with `#[expect(lint, reason = "...")]`; below MSRV 1.81 neither `expect` nor `reason` exists, so plain `#[allow]`.
- Features are additive; feature-gated code compiles with and without the feature.
- No blocking call or `std::sync::Mutex` guard across `.await` (`clippy::await_holding_lock`). Log through the crate's `tracing` or `log`, never `println!` or `dbg!`.

## Comments

- `//` line, `/* */` block (nests); doc `///` and `/** */` outer, `//!` and `/*! */` inner. `////` is plain.
- Find added ones with `git diff -U0 | grep -E '^\+.*(//|/\*)'`; `//` in a string or URL also matches, so confirm with tree-sitter-rust `line_comment` and `block_comment` nodes.
- At most two lines, one where possible. State why or an invariant. No history ("was", "previously", issue numbers); the commit holds it. No restating the code.
- `// SAFETY:` and doc summaries obey the limit. Exempt: an `# Errors`, `# Panics` or `# Safety` section a lint the crate enables requires. A doctest is code.

## Size limits

| Measure | Default | Reason | Enforcement |
|---|---|---|---|
| File | 500 lines before `#[cfg(test)]` in a new file; never split one inside a fix | Tests share the file; a split is an unasked refactor | None in clippy or rustfmt; `wc -l`, `tokei` |
| Function | 50 lines | One screen of review | `clippy::too_many_lines` (pedantic), `too-many-lines-threshold`, default 100 |
| Parameters | 5, then a struct; no two bools | Call sites stay readable | `clippy::too_many_arguments` (warns above 7), `too-many-arguments-threshold`; `clippy::fn_params_excessive_bools` (pedantic, above 3), `max-fn-params-bools` |
| Nesting | 3 control levels in a body | `?` and `let else` flatten it | `clippy::excessive_nesting`, silent until `excessive-nesting-threshold` is set; counts inline `mod`, `impl` and `fn` blocks, so calibrate per file |
| Diff | 200 changed non-test lines, one concern | Review time is scarce | Cargo.lock touches only packages the fix needs |

A fix adds no `clippy.toml`. Copy the repo's into scratch, set thresholds (a repeated key fails), and run `CLIPPY_CONF_DIR=<scratch> cargo clippy --all-targets -- -W clippy::too_many_lines -W clippy::fn_params_excessive_bools`; the variable replaces the lookup rather than merging. Clippy itself disowns `cognitive_complexity` as a measure.

## Duplication and bloat

- Clones: `npx jscpd --min-tokens 50 --format rust --ignore "**/target/**" --exit-code 1 src`. Local repeats: `clippy::match_same_arms`, `clippy::branches_sharing_code`, `clippy::if_same_then_else`.
- Before a helper, `rg` for an existing one, then std and crates already in `cargo tree`.
- `cargo tree -d` shows duplicate versions a change added; `cargo machete` (fast, heuristic) or `cargo +nightly udeps --all-targets --all-features` finds unused ones.
- Sweep only added lines: `cargo clippy --all-targets -- -W clippy::pedantic -W clippy::nursery`.

Strip:
- Checks the types guarantee: `is_empty()` before an iterator, bounds checks before `.get()`, hand-written `Option` maps (`clippy::manual_map`).
- `Result` or `Option` from a function that cannot fail (`unnecessary_wraps`); `unused_async`; `unused_self`.
- A function or newtype forwarding one call; a trait with one impl and no test double; `Box<dyn Trait>` where a concrete type serves; a builder for two fields.
- Config fields, features, generics or `pub` with one user; unused derives; error variants never built; `map_err(|e| e)`; logging an error then returning it.
- `.clone()` or `collect::<Vec<_>>()` a borrow or iterator avoids (`redundant_clone`, `needless_collect`).
- Tests no control defends: a lone `assert!(r.is_ok())`, re-implementing the code under test, testing derives or std, `#[should_panic]` without `expected`. A new test fails on the base commit and passes on the fix; record both.

## Dependencies

- Caret is the default: `1.2` means `>=1.2.0, <2.0.0`; in `0.x` the minor is breaking, in `0.0.x` every release.
- One package at a time: `cargo update <crate>`, or `--precise <ver>`. Bare `cargo update` rewrites the lockfile and belongs in no fix.
- A major bump edits `Cargo.toml`; read release notes for every version skipped, via the repository `cargo info <crate>` names.
- Breaking for dependents: a bumped dependency whose types are public API, a raised `rust-version`, a removed or changed feature.
- Resolver `"3"`, default from edition 2024, prefers versions whose `rust-version` fits; confirm with `cargo +<rust-version> check --locked`.
- Proof: identical suite commands before and after; `git diff --stat Cargo.lock` names only intended packages; `cargo tree -d` adds nothing; `cargo audit` and `cargo deny check advisories bans` pass.

## Soak and load

- Build `cargo build --release --locked`; `CARGO_PROFILE_RELEASE_DEBUG=line-tables-only` symbolises profiles.
- Fixed rate so runs compare: `oha -z 1h -q 200 -c 32 --latency-correction --no-tui --output-format json <url>`. `k6` when the scenario needs a script. `cargo bench` measures functions, not soak.
- Sample every 30 to 60 s: RSS by `ps -o rss= -p <pid>` or `VmRSS`/`VmHWM` in `/proc/<pid>/status`; `Threads` there or `ps -M -p <pid>` on macOS; handles by `ls /proc/<pid>/fd | wc -l` or `lsof -p <pid>`.
- Tasks: tokio's stable `RuntimeMetrics::num_alive_tasks` and `global_queue_depth`; `tokio-console` needs `console-subscriber` and `RUSTFLAGS="--cfg tokio_unstable"`.
- No GC: an RSS slope under steady load is a leak (unbounded channel or map, `Rc` cycle, unjoined task) or allocator retention. glibc arenas grow with threads; compare jemalloc `stats::allocated` with `stats::resident` first. Heap profile with `heaptrack` or the `dhat` crate.
- Pass: a plateau after warm-up, base and fix run under the same load.

## Runtime hosts

A Rust server that hosts other code and replicates its own data: a WebAssembly host, a TLS and
mutual TLS stack, an embedded store and a cluster protocol. Read for a deployment, a security review
or a product that runs on such a host; changing the host is its maintainers' work.

- wasmtime: the engine's `Config` decides what a guest may do, so read it first (epoch interruption,
  fuel, the pooling allocator and its limits, the WASI capabilities a store is given). With epoch
  interruption every host-to-guest call refreshes the store's deadline first, or the call traps on
  entry; a new entry point added without it is the defect to look for.
- rustls: the server and client configs, the crypto provider installed, the root store a client
  trusts, and for mutual TLS the client verifier and the authority it trusts. A peer's certificate
  from another authority is refused at the handshake, never checked after it; a test that disables
  verification to pass is a defect, not a fix.
- RocksDB through `rust-rocksdb`: a prebuilt library and one compiled from source can differ in
  compression support, and a store written with one codec may not open under a build without it.
  One process holds a database's lock; a restart that races the old process fails to open, so stop,
  confirm the process is gone, then start. Backups are the library's checkpoint or backup engine,
  never a copy of a live directory.
- Raft and gossip: membership changes, the seed or bootstrap node, and what a node does when its
  peers run another binary. Replication health is read on every node from the endpoint that reports
  it, never inferred from a plain health check.
- cgroups v2 and namespaces: memory, CPU, pids and I/O ceilings, overlay mounts and the effective
  capability set that permits them exist on Linux only. Off Linux such code compiles to no-ops or
  errors, so a containment test passes while enforcing nothing; an isolation claim needs a run on a
  Linux host with the capability, and code gated with `cfg(target_os = "linux")` is not compiled,
  linted or tested on any other host.
- A test that kills a supervisor process must kill it as a process (SIGKILL, not a dropped handle),
  since an in-process harness unwinds and reaps the children the real failure leaves behind.
