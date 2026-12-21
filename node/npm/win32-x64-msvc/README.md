# `llmserde-win32-x64-msvc`

LLMSerde parses untrusted LLM output into typed objects with an audit report.

This directory contains the npm packaging for the `x86_64-pc-windows-msvc` native addon.

The npm release of `llmserde@0.1.0` excludes this target.
From the `node` directory in the [source checkout](https://github.com/llmserde/llmserde-bindings#build-and-verify),
build with the pinned sibling repositories and a Windows x64 Rust toolchain.

```sh
node ../scripts/node-tools.mjs install
node ../scripts/node-tools.mjs napi build --platform --release
```

Save this as `example.cjs` in the same directory and run `node example.cjs`.

```javascript
const { parseWithReport } = require('./report');
function count(value) {
  if (!Number.isInteger(value?.count)) throw new Error('expected integer count');
  return value.count;
}
const result = parseWithReport('prefix {"count":2,}', count);
if (result.status !== 'accepted') throw new Error(result.error.code);
console.log(result.value, result.report.checks);
```
