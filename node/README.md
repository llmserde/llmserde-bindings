# LLMSerde for Node.js and TypeScript

LLMSerde parses untrusted LLM output into typed objects with an audit report.

Use your existing model SDK and pass its output to the local parser. The
decoder checks the application type. The `acceptance-report/0.1` report
records which checks ran. These bindings do not send HTTP requests to providers.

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

## TypeScript

Only Node.js is in the tested runtime scope; Bun, Deno and browser execution are
not certified by the Node addon build.

```typescript
import { parseWithReport } from 'llmserde/report'
function count(value: unknown): number {
  if (typeof value !== 'object' || value === null || !('count' in value)
      || typeof value.count !== 'number' || !Number.isInteger(value.count)) {
    throw new Error('expected integer count')
  }
  return value.count
}
const result = parseWithReport('prefix {"count":2,}', count)
if (result.status === 'accepted') console.log(result.value, result.report)
```

The decoder supplies runtime type checking. Its defaults, coercions and discarded
fields remain opaque, and preservation stays `unknown`. Decoder rejection keeps
`error.upstream_disposition`; recovery evidence is not erased. Returning
`undefined`, a Promise or an asynchronous iterable (including an async generator) is refused, while `null` is valid. An ordinary synchronous generator remains a caller-owned custom value; its body is not executed by this API. A passed application-type check records that the callback returned an allowed value, not that deferred code or application rules ran. Callers own custom result serialization.

The reference flow for a typed model-output boundary is the Rust MCP host
recipe in `llmserde-client`
([`recipes/mcp-host`](https://github.com/llmserde/llmserde-client/tree/main/recipes/mcp-host)):
it parses a model's proposed tool arguments, validates the accepted value
against the original schema, and only then builds a typed Rust value. This
package composes parsing with a caller-supplied runtime decoder — Zod, or the
`count` function above — and records its outcome as `checks.application_type`
inside the returned report. Original-schema validation and the application's
final acceptance/dispatch decision remain separate. The Node package does not
implement MCP.

JSON keys, including `__proto__`, `constructor` and `prototype`, are defined as own writable/enumerable/configurable data properties at the native boundary. They never invoke inherited setters during conversion.

Options `repairTruncation` and `salvageNested` are independent and default to false.
`candidateSelection` defaults to `reject_ambiguous`; explicit `first` and `last`
select in source order before type checking. The report profile rejects duplicate
keys and integers outside the safe interoperable range before JavaScript
conversion; the value-only API enforces the same numeric limit. Accepted JSON
numbers become JavaScript Numbers, including positive integers above 2^32.
Missing fields remain absent; JSON null becomes JavaScript null.

Report spans (`selection.input_span`, `error.input_span`, operation spans) are
zero-based, half-open **UTF-8 byte** offsets into the original input, not
UTF-16 string indices. Use `Buffer.from(raw, 'utf8').subarray(start, end)` to
recover the text; `raw.slice(start, end)` is wrong for non-ASCII input.

`findIncompleteReason(raw)` returns `"unclosed_string"`, `"unclosed_delimiters"`,
or `null`. It never repairs anything and is evidence for display or flow control
(e.g. deciding whether to keep waiting on a stream), not an acceptance signal.

The root entry point's `parseLlmJson` returns a value without the report.
`sanitize` returns JSON text. `validate(raw, schemaJsonString)` returns JSON text
following a separate local schema check; it does not add schema evidence to the
report API or establish application rules. See [signatures](https://github.com/llmserde/llmserde-bindings/blob/main/node/index.d.ts) and
[report types](https://github.com/llmserde/llmserde-bindings/blob/main/node/report.d.ts). These synchronous functions occupy the calling
thread; use a worker when that matters for large inputs. No universal speed or
zero-copy guarantee is made.

Build with `node ../scripts/node-tools.mjs install`, then
`node ../scripts/node-tools.mjs napi build --platform --release`. For an artifact
rehearsal, install the packed root and matching platform tarballs together in a
fresh consumer. Only actual installation and execution establishes runtime
support; cross-compiled platform packages are build evidence only.

Native Promises are refused even if a decoder shadows their `then` or `catch`
properties. Rejections are observed without awaiting them when the Promise's
constructor/species machinery permits handler registration. Hostile constructor
or `Symbol.species` hooks can prevent that observation; this callback API does
not sandbox caller code or guarantee process safety against such hooks.

## Confidential diagnostics

For confidential input, set `captureErrorInput: false` in the options to
`parseLlmJson`, `sanitize`, `validate` or `parseWithReport`. For the
`llmserde/report` wrapper, options follow the decoder argument. This omits core
parser snapshots and value-bearing validation diagnostics. Successful results
contain the application value. Decoders control their own logging.
