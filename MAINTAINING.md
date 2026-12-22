# Maintaining the Python and Node bindings

[Local builds and tests](CONTRIBUTING.md) · [Compatibility](COMPATIBILITY_POLICY.md) · [Release inputs](release/README.md)

## Reviewing a binding change

The Rust core handles candidate selection, normalization and recovery.
Keep both wrappers on that path so the core’s input limits and error
snapshot bounds still apply when callers enable recovery.

- Compare a successful decode with a nearby rejection. On decoder failure,
  check the original parser disposition and the application type check.
- Keep the Python stub and TypeScript declarations aligned with the native
  return values. Exercise the installed package as a separate consumer.
- Run `python3 scripts/check-dependency-boundary.py` to check that provider,
  HTTP and TLS dependencies stay out of the host build.
- For platform changes, distinguish targets built from targets installed and
  tested. Include the host architecture, runtime versions and archive hashes.

## Release checks

Review [the manifest](release/manifest.json) and each sibling revision before
tagging. Run `python3 scripts/test_release.py` and
`python3 scripts/build-rehearsal-workflow.py --check`. The
[packaging rehearsal](release/README.md#packaging-rehearsal) has no publication
permissions. Use it to compare complete acceptance reports from installed
wheels and npm archives with the pinned core fixtures.

## npm 0.1.0

The first main package uses the separate tag `npm-root-0.1.0`. The seven
native packages come from `v0.1.0` and their npm integrity values are pinned
in `release/npm-platforms-0.1.0.json`. The original eight-target build remains
available for local development. Windows x64 support on npm requires a later
release with a verified native package and a new main package version.

The npm-only workflow checks the tagged commit's CI, verifies the seven
downloads and license files, and packs the main package without Windows x64.
Fresh installations on Linux, macOS and Windows ARM64 fetch their own native
packages from npm. Signing runs only after those checks pass. Publication
uses the resulting tarball and its Sigstore bundle. Do not republish a
native package or use the original eight-target main archive.

To exercise the packaging step locally from this checkout on Linux with
Python 3.12 and Node 24, run `python3 scripts/pack-npm-root.py`. Use a clean
`dist/` directory and the release contract from the pinned core commit.
