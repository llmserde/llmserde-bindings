# LLMSerde for Node.js and TypeScript

LLMSerde parses untrusted LLM output into typed objects with an audit report.

Pass your SDK’s original reply text to the local parser. You get a value
or a rejection, plus a report showing which checks ran. Supply a decoder
to check the type your application expects. [Try a reply in the browser](https://llmserde.org/#try).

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

Save this as `example.mts` and run `node example.mts` with Node.js 24.
The ES module loader requires the explicit `.js` extension. This native
package targets Node.js. The browser demo uses a separate WebAssembly build.

```typescript
import { parseWithReport } from 'llmserde/report.js'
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

The decoder returns `2`. Change the input to `{"count":"two"}` to see a
rejection with `error.code` set to `application_type_rejected`. Check
`result.report.checks.application_type` for the callback outcome and
`error.upstream_disposition` for the parser’s earlier decision.

## Runtime decoders

Use the [Zod recipe](https://github.com/llmserde/llmserde-bindings/blob/main/recipes/zod_recipe.cjs)
to validate an object with a schema you already own. The report records
callback acceptance. Internal coercions, defaults and discarded fields stay
opaque. Original-schema checks and permission to act remain separate.

Return a synchronous value. `null` is valid. The wrapper rejects `undefined`,
Promises and async iterables. A synchronous generator can pass without running
its body, so perform validation before returning any lazy value. Your code
handles serialization of custom results.

Native Promises are refused even if a decoder shadows their `then` or `catch`
properties. Rejections are observed without awaiting them when the Promise's
constructor/species machinery permits handler registration. Hostile constructor
or `Symbol.species` hooks can prevent that observation; this callback API does
not sandbox caller code or guarantee process safety against such hooks.

## Parsing options and values

The native addon defines JSON keys as own writable, enumerable and configurable
data properties. Even `__proto__`, `constructor` and `prototype` bypass inherited
setters during conversion.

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

## Value-only helpers

The root entry point's `parseLlmJson` returns a value without the report.
`sanitize` returns JSON text. `validate(raw, schemaJsonString)` returns JSON text
following a separate local schema check; it does not add schema evidence to the
report API or establish application rules. See [signatures](https://github.com/llmserde/llmserde-bindings/blob/main/node/index.d.ts) and
[report types](https://github.com/llmserde/llmserde-bindings/blob/main/node/report.d.ts). These synchronous functions occupy the calling
thread. Consider a worker when parsing large inputs.

For local builds and tests see the [contributor guide](https://github.com/llmserde/llmserde-bindings/blob/main/CONTRIBUTING.md#nodejs).

## Confidential diagnostics

For confidential input, set `captureErrorInput: false` in the options to
`parseLlmJson`, `sanitize`, `validate` or `parseWithReport`. For the
`llmserde/report.js` wrapper, options follow the decoder argument. This omits core
parser snapshots and value-bearing validation diagnostics. Successful results
contain the application value. Decoders control their own logging.
