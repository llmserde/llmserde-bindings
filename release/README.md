# Frozen release inputs

`manifest.json` records the exact sibling commits selected for this build.
These are pinned inputs, not proof that verification has passed. A null
sibling SHA deliberately blocks publishing. After any
dependency changes, record its reviewed full 40-character commit ID and package
version here and rerun verification before tagging with `v<version>`. Do not substitute moving branches or old commits
that omit the changes being released. Mutually referencing source manifests
need not point back to one another: each records the exact dependency inputs
used for its own build, without requiring a circular set of commit hashes.

Run `python3 scripts/test_release.py` to test the validator. On the release tag,
`python3 scripts/verify-release.py --check-siblings` verifies checked-out sibling
commits and versions. Branch dispatch and incomplete plans fail. The workflow
uploads `release-resolved.json`, recording the actual tagged source commit.

Public sibling checkouts use the default read-only job token. Publishing credentials belong only to publishing
jobs in the release environment. Configure registry identities and run all
substantive CI gates before tagging. Running these checks locally does not
substitute for the remote CI run.

The bindings workflows install assembled wheels and npm archives in fresh
consumer directories. Host smoke tests cover only the architectures they run on.
The repository must be public for the configured npm provenance workflow.

## Packaging rehearsal

Run the **Packaging rehearsal** workflow manually on a reviewed branch or commit.
It validates the same frozen sibling revisions, builds the same platform matrix,
and installs the same wheel/npm archives as release. It has only `contents: read`,
no release environment, no registry credentials, no identity-token permission,
and no publishing jobs.
Public-source and tag checks remain mandatory in `release.yml`.

`rehearsal.yml` is generated from the release preparation, build, pack and artifact
smoke jobs by `python scripts/build-rehearsal-workflow.py`. Workflow lint checks
that it has not drifted. Only preparation's public-source check and the tag
requirement are omitted. Manifest SHA/version checks remain enforced.

The run uploads the resolved source manifest, wheels, native addons and npm
archives. Record its URL and artifact digests before considering this gate met.
The resolved manifest explicitly marks rehearsal evidence `verification_only`.

## Minimal local Maturin profile

Native wheel rehearsals do not need Maturin's upload, scaffolding, SBOM, Zig or
Windows cross-compilation features. Install the exact release tool into a new
temporary directory with:

```console
python3 scripts/install-minimal-maturin.py --root /tmp/llmserde-maturin-tools
/tmp/llmserde-maturin-tools/bin/maturin build --release --locked \
  --manifest-path python/Cargo.toml --out /tmp/llmserde-wheel-dist
```

The installer uses Cargo's locked registry package and disables every default
Maturin feature. The broader prebuilt tool used by the optional multi-platform
workflow is not evidence for the locally built release artifact.

Node builds install their locked development dependencies using
`scripts/node-tools.mjs install`. The helper stages a tools-only manifest and
lock under ignored `node/.build-tools`, preserving resolved versions and
integrities from the committed lock. It excludes the optional native llmserde
packages being built, which cannot exist in the registry before first release.
The published package retains its exact-version native optional dependencies.
Invoke the installed tools with `node scripts/node-tools.mjs napi ...` or
`node scripts/node-tools.mjs jest --runInBand` from the repository root.

## npm publication

The [0.1.0 npm root build](../MAINTAINING.md#npm-010) uses the seven published
native packages. The original eight-target archive set includes Windows x64
and does not match the published release. Keep the two sets separate.

For later versions, the [release workflow](../.github/workflows/release.yml)
publishes the tested packages with npm provenance from the protected job.
Check the artifact digests, source manifest and signed identities before
approval. Never publish artifacts from a rehearsal.

## Python publication

A tag push builds and tests the five wheels without uploading to PyPI.
When the project owner has configured the PyPI GitHub publisher, dispatch
the Release workflow on the matching tag with `publish_python` checked.
That run verifies the same immutable sources, builds and tests each platform,
and requests the protected release review. It skips npm signing and publishing.
Review that run's wheel checksums and test results before approval.

The macOS builds target each native CPU. The arm64 install job verifies
Node.js, Python 3.10 and Python 3.13 on one host. Each smoke test still
installs the downloaded archives into a separate temporary consumer.
