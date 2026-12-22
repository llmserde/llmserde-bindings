# Contributing to the bindings

For a documentation fix, include the command or example you checked. For
unexpected behavior, include your package version, runtime, operating system,
a minimal synthetic input, the expected result and the actual status or
error code. Keep private prompts and credentials out of issues. Follow
[SECURITY.md](SECURITY.md) for suspected vulnerabilities.

The [Python](python/README.md) and [Node](node/README.md) examples use
published packages. You can try them without compiling Rust or contacting
a model provider.

## Native builds

Use Rust 1.88 or later and Git. The two bindings are separate Cargo projects.
Start in a new directory and clone the repositories side by side. These
commands select the three sibling commits CI uses. Python 3.11 or later is
needed for the CI helpers.

```sh
git clone https://github.com/llmserde/llmserde-bindings.git
cd llmserde-bindings
for name in llmserde llmserde-providers llmserde-jsonschema; do
  git clone "https://github.com/llmserde/$name.git" "../$name"
  sha=$(python3 -c 'import json, sys; print(json.load(open("release/manifest.json"))["siblings"][sys.argv[1]]["sha"])' "$name")
  git -C "../$name" checkout --detach "$sha"
done
python3 scripts/ci-siblings.py --check-siblings
```

Cargo resolves the sibling manifests even though the bindings disable the
core’s default features. Run the following commands from `llmserde-bindings`
for the language you changed.

## Python

The recipe lock targets CPython 3.12 on Linux x86_64. These commands use a POSIX shell.

```sh
python3 -m venv python/.venv
. python/.venv/bin/activate
python -m pip install maturin pytest
python -m pip install --require-hashes -r recipes/requirements.txt
(cd python && maturin develop --release --locked)
python -m pytest -q python/tests recipes/tests
python recipes/pydantic_recipe.py
cargo clippy --locked --manifest-path python/Cargo.toml --all-targets -- -D warnings
```

## Node.js

Use Node.js 24 and npm. The helper installs locked development tools in
`node/.build-tools` without fetching an existing native llmserde binary.

```sh
node scripts/node-tools.mjs install
node scripts/node-tools.mjs napi build --platform --release
git diff --exit-code -- node/index.js node/index.d.ts node/Cargo.lock node/package-lock.json
node scripts/node-tools.mjs jest --runInBand
node scripts/node-tools.mjs tsc --strict --noEmit --target es2020 --moduleResolution node tests/report-types.ts
cargo clippy --locked --manifest-path node/Cargo.toml --all-targets -- -D warnings
```

The helper runs TypeScript from the `node` directory. Jest runs the README
examples through the real CommonJS and ES module loaders and checks TypeScript
in strict NodeNext mode. If an intentional API change updates generated files,
review and include the matching changes.

## Reviewing a change

- Add a failing case and a nearby passing case. Check the value or error and
  the report fields that distinguish them. Keep recovery opt-in and observable.
- Keep size limits, candidate selection and normalization in the parsing core.
  Test language conversion and callback behavior in the binding.
- Run `python3 scripts/check-dependency-boundary.py` for dependency changes.
  The check covers the normal and build graphs on the host.
- Link related pull requests when a fix spans repositories. See the
  [release inputs](release/README.md) for how CI selects sibling versions.

Contributions are dual-licensed under MIT OR Apache-2.0.
