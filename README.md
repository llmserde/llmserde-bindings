# LLMSerde for Python and Node.js

LLMSerde parses untrusted LLM output into typed objects with an audit report.

Pass your SDK’s original reply text to the local parser. You get a value
or a rejection, plus a report showing which checks ran. Supply a decoder
to check the type your application expects. [Try a reply in the browser](https://llmserde.org/#try).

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

The integer passes. Changing the input to `{"count":"two"}` makes the decoder
reject it with `application_type_rejected`. The report still shows that the
JSON parsed. [Try the document tagger tests](recipes/tests/test_tags.py).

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

In a TypeScript ES module, use `import { parseWithReport } from 'llmserde/report.js'`.
The decoder determines the inferred result type. See the [complete TypeScript example](node/README.md#typescript).

## Reading the result

Check `status` before using `value`. In the examples above, the parser selects
the object from the surrounding text and removes a trailing comma. The report
lists both operations. Your decoder checks the integer and returns `2`.

| Input | Default decision | What to inspect |
| --- | --- | --- |
| `prefix {"count":2,}` | Accepted | `report.transformations.operations` lists extraction and normalization |
| `{"count":"two"}` | Rejected by the decoder | `report.checks.application_type` is `failed` |
| `{"count":1,"count":2}` | Duplicate key | `error.code` is `duplicate_key` |
| `{"count":1} {"count":2}` | Competing objects | `error.code` is `ambiguous_candidates` |

The parser rejects duplicate keys, ambiguous candidates and integers outside
the interoperable safe range before decoding. If you opt into first or last
candidate selection, order in the original text decides. Truncation repair
and nested salvage are independent options, both off by default.

The [Pydantic and Zod recipes](recipes/README.md) show how to use existing
validators. The report records whether the callback accepted the value.
Coercions and discarded fields inside a callback stay opaque. Your code owns
schema checks, application rules and permission to act. For a separate Rust
example that validates tool arguments before dispatch, see the
[MCP host recipe](https://github.com/llmserde/llmserde-client/tree/main/recipes/mcp-host).

[Python API](python/README.md) · [Node API](node/README.md) ·
[Report contract](https://github.com/llmserde/llmserde/blob/main/docs/rfcs/0004-acceptance-report.md)

## Build and verify

The [contributor guide](CONTRIBUTING.md) covers the three sibling checkouts,
Python and Node builds, and tests. The [release guide](release/README.md)
explains how to verify installed artifacts against the pinned core fixtures.

The bindings depend on the parsing core and a local schema validator. Keep
your model SDK for HTTP requests and provider completion or refusal signals.
The [SDK evaluation bridge](https://github.com/llmserde/llmserde-conformance/tree/main/examples/openai_sdk)
runs separately from the bindings. Neither package installs a provider SDK.

## Contributing and security

[Report an issue or contribute a test](CONTRIBUTING.md) ·
[Compatibility policy](COMPATIBILITY_POLICY.md) · [Security policy](SECURITY.md)

General questions go to [hello@llmserde.org](mailto:hello@llmserde.org).
Report suspected vulnerabilities privately to [security@llmserde.org](mailto:security@llmserde.org).

## License

Dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE).
