# LLMSerde for Python and Node.js

LLMSerde parses untrusted LLM output into typed objects with an audit report.

Use your existing model SDK and pass its output to the local parser. The
decoder checks the application type. The `acceptance-report/0.1` report
records which checks ran. These bindings do not send HTTP requests to providers.

## Python

Use Python 3.10 or later in a virtual environment.
[PyPI](https://pypi.org/project/llmserde/0.1.0/) · [Python quickstart](https://llmserde.org/getting-started.html#python-compose-a-runtime-decoder)

```sh
python -m pip install llmserde==0.1.0
```

```python
import llmserde

def count(value):
    if not isinstance(value, dict) or type(value.get('count')) is not int:
        raise ValueError('expected integer count')
    return value['count']

result = llmserde.parse_with_report('prefix {"count":2,}', decoder=count)
assert result['status'] == 'accepted' and result['value'] == 2
print(result['report']['checks'])
```

Supply `decoder=` for application type checks. A decoder's internal coercions,
defaults and field loss are opaque; successful conversion does not prove schema
validation, application correctness or authority. Decoder rejection retains the
upstream disposition in `error.upstream_disposition`.

## Node.js / TypeScript

Keep optional dependencies enabled so npm can select the native binary.
[npm](https://www.npmjs.com/package/llmserde) · [TypeScript quickstart](https://llmserde.org/getting-started.html#typescript-infer-from-runtime-validation)

```sh
npm install --save-exact llmserde@0.1.0
```

Save this as `example.cjs` and run `node example.cjs`.

```javascript
const { parseWithReport } = require('llmserde/report');
function count(value) {
  if (!Number.isInteger(value?.count)) throw new Error('expected integer count');
  return value.count;
}
const result = parseWithReport('prefix {"count":2,}', count);
if (result.status !== 'accepted') throw new Error(result.error.code);
console.log(result.value, result.report.checks);
```

The npm release supports Linux x64 and arm64 with glibc or musl, macOS x64 and
arm64, and Windows ARM64. For an x64 Node.js executable on Windows,
[build from source](https://github.com/llmserde/llmserde-bindings#build-and-verify).

TypeScript inference follows the supplied runtime decoder. A type assertion does
not validate a value. Returning `undefined` or a Promise is rejected; `null` is a
valid result. Custom decoder results must remain serializable if the caller needs
to serialize the envelope.

## Contract and scope

The report APIs reject ambiguous candidates by default. Explicit first/last
selection follows source order before type validation. Truncation repair and
nested salvage require separate options; recovered values retain their status.
Duplicate keys and integers outside the interoperable safe range are rejected
before language conversion, including by the value-only helpers. Unicode, null
and container roots are covered by shared envelopes. Value-only helpers discard
acceptance evidence; use the report path for portable
acceptance decisions. Unknown preservation never means verified absence of loss.

[Python API](python/README.md) · [Node API](node/README.md) ·
[Core contract](https://github.com/llmserde/llmserde/blob/main/docs/rfcs/0004-acceptance-report.md)

## Build and verify

Use the sibling revisions in `release/manifest.json`, Rust 1.88 or later, and the
locked build dependencies. In `python`, build with `maturin build --release
--locked`. In `node`, run `node ../scripts/node-tools.mjs install`, then
`node ../scripts/node-tools.mjs napi build --platform --release`.

The packaging rehearsal builds eight Node targets and five Python targets.
Build success is distinct from installation and execution: smoke jobs execute
only their actual host architecture. Other targets remain build-only until run.
The rehearsal installs artifacts outside the checkout and compares every complete
reviewed acceptance envelope from the pinned core revision. It has no publishing
capability. No universal performance or zero-overhead claim is made.

## Ownership of Python integration code

Python is a language, not a repository boundary:

| Code | Authority | Runtime dependency |
|---|---|---|
| Native parsing, reports, Python/Node conversion and runtime-decoder callbacks | This bindings repository | Parsing core; local schema validator for the separate validation API |
| Provider payload types and conversion | `llmserde-providers` | No HTTP client required |
| Endpoint profiles, credentials and model requests | `llmserde-client`; CLI delegates to it | Optional Rust transport |
| Optional Python SDK evaluation bridge | Authoritative providers corpus, exported to `llmserde-conformance` | Separately installed SDK in its own test environment |

The OpenAI Python SDK bridge tests an external implementation. It is neither the
llmserde Python package nor a Python model-client API. Installing the llmserde
wheel does not install OpenAI, Hugging Face, or the corpus runner. Keep an existing
model SDK in the application and pass its output text to `parse_with_report`.
Provider completion/refusal evidence stays with that SDK response: the parser
continues to report provider evidence as unavailable. Application authorization
remains with the caller.

Both native manifests explicitly disable core default features. Run
`python3 scripts/check-dependency-boundary.py` to inspect the actual normal/build
graphs and reject known provider, HTTP and TLS dependencies. This guard checks the
resolved host graph; it is not an audit of every possible networking mechanism.
Sibling manifests present for Cargo resolution are not proof that those crates
are linked. The SDK replay's dependency lock is independent of these packages.

`python3 scripts/check-dependency-boundary.py` checks the compiled normal/build
dependency graph for both bindings against the forbidden provider/transport
list; installed-artifact hashes and limits for a given build are recorded
when that check and the platform smoke jobs run, not in this repository.

[Executable Pydantic/Zod recipes](recipes/README.md) compose installed bindings
with strict application decoders. Callback success or failure is recorded as
`checks.application_type` in the returned envelope; the recipe keeps that
envelope intact when recording its separate final application decision.

For a full worked example of what happens on the far side of that decoder —
schema validation before decoding, then a typed value — see the Rust MCP host
recipe in `llmserde-client`:
[`recipes/mcp-host`](https://github.com/llmserde/llmserde-client/tree/main/recipes/mcp-host).
It is the reference flow for a typed model-output boundary. These bindings
expose parsing, completeness checks and runtime-decoder composition. The
consumer supplies the type check (Pydantic, Zod or equivalent); the binding
records its outcome inside the report. Original-schema validation, application
rules and execution authorization remain separate caller-owned steps.
Nothing in this repository implements MCP.

## Contributing and security

Patches, fixtures and provider reports are welcome — see
[CONTRIBUTING.md](CONTRIBUTING.md).

[SECURITY.md](SECURITY.md) explains how we handle vulnerability reports.

## Contact

General questions go to [hello@llmserde.org](mailto:hello@llmserde.org).
Report suspected vulnerabilities privately to [security@llmserde.org](mailto:security@llmserde.org).

## License

Dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE).
