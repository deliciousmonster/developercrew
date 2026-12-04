---
language: go
name: Go
extensions: [".go"]
exclude: ["vendor/"]
manifests: [go.mod, go.sum]
comments:
  line: ["//"]
  block:
    - open: "/*"
      close: "*/"
  ignore: ['^//go:', '^//nolint', '^//line ', '^// \+build', '^// Code generated .* DO NOT EDIT\.$']
  max_lines: 2
limits:
  file_lines: 500
  function_lines: 60
functions:
  body: braces
  quotes: ['"', "`"]
  start: '^func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)'
classes:
  start: '^type\s+([A-Za-z_]\w*)(?:\[[^\]]*\])?\s+(?:struct|interface)\b'
duplication:
  min_tokens: 100
dependencies:
  outdated: "out=\"$(go list -m -u -f '{{if .Update}}{{.Path}} {{.Version}} -> {{.Update.Version}}{{end}}' all)\"; echo \"$out\"; test -z \"$out\""
  audit: go run golang.org/x/vuln/cmd/govulncheck@latest ./...
---

# Go

Checked against go1.27.0, golangci-lint 2.9.0, staticcheck 2026.2.1, govulncheck 1.8.0.

## Toolchain

- Marker: `go.mod`; `go.work` joins modules into a workspace. `go env GOMOD` prints the active one (`/dev/null` if none). List modules with `git ls-files '*go.mod'` and run every command in each module's directory.
- A `Makefile` or `magefile.go` holds CI's tags and flags; run its targets as CI does.
- Honour go.mod's `go` line (minimum supported Go; a fix never raises it) and `toolchain` line, `GOTOOLCHAIN`, `.go-version`, `.tool-versions`, `mise.toml`, and the Go and linter versions in `.github/workflows/*`.
- go.mod `tool` lines (Go 1.24+) run as `go tool <name>`; older repos use `tools.go` behind `//go:build tools`. Run unpinned tools as `go run pkg@version` so go.mod is untouched.
- `vendor/modules.txt` means `-mod=vendor`; a dependency change reruns `go mod vendor` in the same commit.
- Lint config: `.golangci.{yml,yaml,toml,json}` (`version: "2"` is v2), `staticcheck.conf`. golangci-lint refuses a `go` line newer than the Go that built it.

## Commands

Each exits non-zero on failure unless noted.

```sh
go build ./...  # every non-test package
go run ./cmd/<name>  # flags from README or Makefile
go test -count=1 ./...  # unit tests, cache off
go test -count=1 -v -run '^TestX$/^case$' ./pkg  # one test or subtest
go test -race -count=1 ./...  # race detector; off macOS needs cgo and a C compiler
go test -race -count=200 -failfast -run '^TestX$' ./pkg  # flake hunt
go vet ./...  # vet analyzers, tests included
staticcheck ./...  # when the project runs it standalone
golangci-lint run ./...  # the repo's config
test -z "$(gofmt -l $(git ls-files '*.go' ':!vendor'))"  # format check
gofmt -d <file>  # what the format check would change
go env GOOS GOARCH GOVERSION  # platform and toolchain for the baseline
golangci-lint fmt -d  # format check when the config lists goimports or gofumpt
go test -c -o /dev/null ./...  # typecheck tests; -run '^$' still runs TestMain
go test -coverprofile=c.out ./... && go tool cover -func=c.out  # coverage
go list -m -u -f '{{if .Update}}{{.Path}} {{.Version}} -> {{.Update.Version}}{{end}}' all  # outdated; exits 0
go mod tidy -diff  # go.mod or go.sum drift
go run golang.org/x/vuln/cmd/govulncheck@latest ./...  # reachable vulns; -format json exits 0
```

## Idioms a maintainer expects

- Error is the last result, checked at once. Wrap with `%w` only to add context the caller lacks; compare with `errors.Is`/`errors.As`, never `==` or string matching. Messages are lower-case, no final period.
- Handle an error once: return or log, not both. No `panic` across a package boundary.
- `ctx context.Context` is the first parameter, never a struct field, and its cancellation is honoured.
- Early return keeps the happy path left; no `else` after `return`.
- MixedCaps; initialisms in one case (`ID`, `URL`); short consistent receivers, never `self`; no stutter (`http.Server`, not `http.HTTPServer`); no package named `util` or `common`.
- Small interfaces declared by the consumer; accept interfaces, return concrete types.
- Layout is upstream's (`internal/`, `cmd/<name>`); a fix moves no files.
- Exports are API for the life of a v1+ module. Add none the issue does not need and change no exported signature; check with `go run golang.org/x/exp/cmd/gorelease@latest -base=<last tag>` (clean tree; base from the proxy).
- Tests beside the code in `_test.go`, table-driven with `t.Run`, failing as `Foo(%v) = %v, want %v`; helpers call `t.Helper()`, fixtures live in `testdata/`, setup uses `t.TempDir` and `t.Cleanup`. No assertion library the project lacks.
- Each goroutine has an exit its owner waits on; the sender closes a channel; locks are never copied (vet `copylocks`).
- Stay under the `go` line: vet's `stdversion` flags newer standard library symbols, and `go test` runs it too.

## Comments

- Syntax: `//` line, `/* */` block; a doc comment is the `//` group directly above the package clause or a top-level declaration, opening with the declared name.
- Not prose: directives (`//go:build`, `//nolint:x`, `//line`), license headers, and files marked `// Code generated ... DO NOT EDIT.`.
- Finding them: parse with `parser.ParseComments`, skip files where `ast.IsGenerated` holds, walk `file.Comments`; `CommentGroup.Text()` drops directives but not license headers; its line count is the prose length.
- Rule: at most two lines, one where possible. No history ("was", "now", "fixed", issue numbers); that goes in the commit message. Nothing that restates the code, no TODO. An exported name gets a one-line doc comment; `// Deprecated: Use X.` is one line.

## Size limits

These bind what the change adds; an upstream file already over is not split inside a fix.

- File: 500 lines without comments and blanks; past that a file usually holds two concerns. revive `file-length-limit` `[{max: 500, skip-comments: true, skip-blank-lines: true}]` (off by default).
- Function: 60 lines, 40 statements; explicit error checks cost lines. `funlen` `lines: 60, statements: 40`, its defaults.
- Parameters: 5 counting `ctx`; results 3 counting error; past that a struct is missing. revive `argument-limit` `[5]` (default 8), `function-result-limit` (default 3).
- Nesting: 3 levels, cognitive complexity 15; depth in Go means tangled error paths. revive `max-control-nesting` `[3]` (default 5), `nestif` `min-complexity: 4` (default 5), `gocognit` `min-complexity: 15` (default 30).
- Diff: 150 changed lines of non-test, non-generated Go per PR, one concern; tests may exceed it. No linter counts it: `git diff --numstat --merge-base origin/main -- '*.go' ':!*_test.go' ':!vendor'` plus a `:!` per generated file; `--merge-base` keeps upstream's later commits out.

Run these from a crew config outside the repo, reporting only our lines: `golangci-lint run -c <crew>/src/developercrew/config/lint/go-size.yml --new-from-merge-base=origin/main --uniq-by-line=false --max-same-issues=0 --max-issues-per-linter=0 ./...`, with `linters: default: none` plus the linters above. The defaults keep one finding per line and 3 per identical message; `argument-limit`'s names no function.

## Duplication and bloat

- Detect: golangci-lint `dupl` (`threshold: 100` tokens, default 150), `goconst`, `unparam`, `unused`, `iface`. `go run golang.org/x/tools/cmd/deadcode@latest -test ./...` lists functions nothing reaches (exits 0). Before writing a helper, grep the module and `slices`, `maps`, `strings`, `cmp` for one.
- `go fix -diff ./...` shows code the standard library replaces (`slices.Contains`, `min`, `strings.Cut`). Apply it only to touched lines.
- Strip: nil checks on what cannot be nil (receiver, fresh value, `ctx`); `New` returning `&T{}` with no invariant; getters and setters on plain fields; an interface with one implementation beside it; functional options or config structs with one caller; goroutines, channels or mutexes around sequential work; `recover` wrappers; an error both logged and returned; stacked `"failed to"` wraps; `context.Background()` where a ctx was passed in.
- Tests: each new test fails on the parent commit and passes with the fix; run both and keep the failing output. Drop tests asserting only `err == nil`, mocks checked for what the test fed them, one-row tables, and `time.Sleep` as synchronisation (use channels or `testing/synctest`).

## Dependencies

- go.mod holds chosen versions, go.sum their hashes; under minimal version selection nothing moves until go.mod does. Commit both, and `vendor/` if present.
- One module: `go get example.com/mod@vX.Y.Z && go mod tidy`. All patches: `go get -u=patch ./...`; `-u` alone goes to latest minor. Neither crosses a major.
- Breaking: a major bump (new `/vN` import path); any minor bump below v1; `+incompatible`; retracted or deprecated versions (`go list -m -u` shows them); a bump that raises our `go` or `toolchain` line. If `git diff go.mod` shows those lines moved, choose an older release.
- Read release notes for every module that moved, indirect ones included.
- Prove: on one machine, before and after, run build, vet, `go test -race -count=1 ./...` and govulncheck, citing the GO-YYYY-NNNN a security bump clears; then `GOTOOLCHAIN=go1.N.0 go test ./...` at the `go` line's version.

## Soak and load

- Fixed-rate load: `echo 'GET http://127.0.0.1:8080/x' | vegeta attack -rate=200/1s -duration=1h | tee run.bin | vegeta report`; `k6 run --vus 50 --duration 1h s.js` for multi-step flows. A `-race` build (2 to 20 times slower, 5 to 10 times the memory) soaks briefly; the long soak uses a normal build.
- Expose `net/http/pprof` on localhost, via a local-only `import _ "net/http/pprof"` if missing, and sample on an interval:
  - Goroutines: first line of `/debug/pprof/goroutine?debug=1`; Go 1.27 serves `/debug/pprof/goroutineleak` for goroutines blocked forever (1.26: `GOEXPERIMENT=goroutineleakprofile`).
  - Heap: save `/debug/pprof/heap` early and late; `go tool pprof -top -sample_index=inuse_space -base early.pb.gz late.pb.gz` shows growth.
  - GC: `GODEBUG=gctrace=1` prints `A->B->C MB` per cycle; C is live heap and must plateau. `runtime/metrics`: `/sched/goroutines:goroutines`, `/memory/classes/heap/objects:bytes`, `/sched/pauses/total/gc:seconds`, `/sched/threads/total:threads`.
  - Process: `ps -o rss= -p $PID`; `lsof -p $PID | wc -l` for handles.
- Record `GOGC`, `GOMEMLIMIT`, `GOMAXPROCS`. Pass: after warm-up, goroutines, live heap, handles and threads stay flat, p99 holds, the race build reported nothing.
- Performance claims: `go test -run '^$' -bench . -benchmem -count=10` before and after, compared with `go run golang.org/x/perf/cmd/benchstat@latest old.txt new.txt`.
