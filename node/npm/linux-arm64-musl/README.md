# `llmserde-linux-arm64-musl`

LLMSerde parses untrusted LLM output into typed objects with an audit report.

This directory contains the npm packaging for the `aarch64-unknown-linux-musl` native addon.

Install the public `llmserde` package to use the JavaScript API and TypeScript declarations.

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
