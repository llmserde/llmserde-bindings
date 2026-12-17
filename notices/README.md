# Native dependency notices

`../scripts/generate-notices.py` collects original licence, copyright and notice texts from the locked Cargo normal/build dependency closure and installed Rust library distribution. The inventory deliberately includes all target-specific dependencies and a superset of Rust components; it is not a link map. Development-only edges are excluded.

Packages omitting their original texts use the files in `upstream/`. `upstream.json` records each package version, its published `.cargo_vcs_info.json` revision, repository, original URL and SHA-256. The generator requires matching package provenance and hashes. These original third-party texts retain their own terms and copyright notices; the project licence does not relicense them. This inventory is not legal clearance.

Missing original texts or changed provenance stop packaging. Review an updated dependency's original source before adding an entry; an SPDX identifier alone is insufficient. Generated bundles include exact lock identity, compiler version and file hashes without machine-specific paths or timestamps. Build with the same Rust toolchain used to generate the bundle.

Node builds upload their bundle beside each addon. Packaging verifies every recorded hash and includes the platform bundle in both the platform tarball and root npm package. Python generates the bundle in the build environment before maturin includes it in the wheel. For Linux, that is inside the maturin container after installing the pinned compiler. No registry publication is needed to rehearse these checks.

Run `python3 scripts/test_notices.py` and, with a built Linux x64 addon and npm available, `python3 scripts/test_package_licenses.py` from the repository root. The latter executes npm pack and checks original archive bytes, then corrupts a notice and requires packaging failure.
