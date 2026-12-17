# Changelog

Covers both bindings in this repository: `node/` (napi-rs) and `python/`
(PyO3 + maturin). The Rust engine's changes are in the
[family changelog](https://github.com/llmserde/llmserde/blob/main/docs/CHANGELOG.md).

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## 0.1.0 — unreleased

### Added

- Node bindings on napi 3, with per-platform packages for eight targets and
  an install smoke test that resolves the published package from npm.
- Python bindings on PyO3 with abi3 wheels for Python ≥ 3.10.
- `parse_with_report` / `parseWithReport` — the `acceptance-report/0.1`
  envelope, with independent `repair_truncation`/`repairTruncation` and
  `salvage_nested`/`salvageNested` options (both off by default) and
  `candidate_selection`/`candidateSelection` (`reject_ambiguous`, `first`,
  `last`).
- `find_incomplete_reason` / `findIncompleteReason` — returns
  `"unclosed_string"`, `"unclosed_delimiters"`, or `None`/`null`; display or
  flow-control evidence only, never a repair or acceptance signal.
- `validate` — a native value or JSON text after local schema validation
  against a caller-supplied schema, independent of the report API.
- Partial reports, runtime-decoder composition, independent recovery
  controls, and a typed TypeScript report entry point.

### Contracts

- The report profile rejects ambiguous candidates, duplicate keys, and
  integers outside the interoperable safe range before language conversion.
- Native/platform package descriptions describe explicit acceptance evidence
  rather than presenting repair as the primary contract.
- Docs point the runtime-decoder sections in the root, Python and Node
  READMEs at the Rust MCP host recipe in `llmserde-client`
  (`recipes/mcp-host`) as the reference flow for a typed model-output
  boundary. The bindings expose the parser, the acceptance report and the
  completeness check; typed admission stays the consumer's own runtime
  decoder. No MCP support is implemented or claimed here.

### Fixed

- **Node: the quick-start told you to `JSON.parse` a value that is already
  parsed.** `parseLlmJson` returns a native JavaScript value — that is the
  point of it, and `index.d.ts` said so — but the README's first snippet fed
  the result to `JSON.parse`, which throws `"[object Object]" is not valid
  JSON`. `tests/readme.test.js` now executes the README's examples and fails
  on the pattern rather than on one variable name.
- **Python: the type stub contradicted the extension.** `llmserde.pyi` typed
  `validate`'s `schema` as `str`; the PyO3 boundary takes a `dict`.
  `tests/test_stub_matches_runtime.py` now calls every stubbed function with
  arguments of exactly the declared types.
- **Node: three of the four Linux release targets could not build.**
  `aarch64-unknown-linux-gnu`, `x86_64-unknown-linux-musl` and
  `aarch64-unknown-linux-musl` now build with `cargo-zigbuild` via napi's
  `-x`, pinned to `0.23.0 --locked`; the emitted binary's architecture is
  checked before upload.
- **Node: `npm publish` no longer tries to compile Rust.** The root
  package's `prepublishOnly` hook that ran `napi build` on publish is
  removed; the release matrix is what produces binaries.

### Tooling

- Pin workflow actions and the release SBOM generator to immutable
  references; CI rejects movable action references.
- Pin the PEP 517 backend to Maturin 1.15.0; a fail-closed local installer
  (`scripts/install-minimal-maturin.py`) uses `--locked
  --no-default-features`, excluding upload, scaffolding, cross-compilation
  and SBOM tooling from native wheel packaging rehearsals.
- The npm artifact packer can assemble one named native platform package
  plus the root package, for a reproducible local packaging rehearsal;
  omitting the option still packages the complete release matrix.
- Hash-lock the Linux cross-build Zig distribution.
