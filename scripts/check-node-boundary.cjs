'use strict'
const assert = require('node:assert/strict')
module.exports = function checkBoundary(native, report) {
  for (const ws of [' ', '\t', '\n', '\r', '\r\n']) {
    const raw = `{${ws}"a":1,${ws}"b":2${ws}}`
    const result = report.parseWithReport(raw)
    assert.strictEqual(result.status, 'accepted')
    assert.deepStrictEqual(result.value, {a: 1, b: 2})
    assert.strictEqual(result.report.checks.original_syntax, 'passed')
    assert.deepStrictEqual(result.report.transformations.operations, [])
  }
  const inputs = [
    'null',
    '{"__proto__":{"admin":true}}',
    '{"nested":{"__proto__":{"admin":true}}}',
    '{"__proto__":null,"constructor":{"prototype":{"admin":true}},"prototype":1}',
    '[{"__proto__":{"admin":true}},null,[{"__proto__":3}]]',
    '{"a\\u0000b":1,"__proto__":"text","constructor":null}',
  ]
  function check(value, expected) {
    assert.deepStrictEqual(value, expected)
    assert.strictEqual(JSON.stringify(value), JSON.stringify(expected))
    if (value && typeof value === 'object') {
      assert.strictEqual(Object.getPrototypeOf(value), Array.isArray(value) ? Array.prototype : Object.prototype)
      for (const key of Object.keys(expected)) {
        const descriptor = Object.getOwnPropertyDescriptor(value, key)
        assert.ok(descriptor && 'value' in descriptor)
        assert.strictEqual(descriptor.enumerable, true)
        assert.strictEqual(descriptor.writable, true)
        assert.strictEqual(descriptor.configurable, true)
        check(value[key], expected[key])
      }
    }
  }
  for (const raw of inputs) {
    // Core emits sorted keys; compare object semantics and serialization under
    // the same ordering, without attributing JSON source ordering to parsing.
    const expected = JSON.parse(native.sanitize(raw))
    check(native.parseLlmJson(raw), expected)
    const envelope = native.parseWithReport(raw)
    assert.strictEqual(envelope.status, 'accepted')
    check(envelope.value, expected)
    const wrapped = report.parseWithReport(raw, value => { check(value, expected); return value })
    assert.strictEqual(wrapped.status, 'accepted')
    check(wrapped.value, expected)
  }
  const control = report.parseWithReport('{"__proto__":{"admin":true}}', value => {
    assert.strictEqual(value.admin, undefined)
    assert.strictEqual(Object.hasOwn(value, '__proto__'), true)
    return value
  })
  assert.strictEqual(control.report.checks.application_type, 'passed')
  const name = '__llmserde_json_setter_probe__'
  let setterCalls = 0
  Object.defineProperty(Object.prototype, name, {set() { setterCalls++ }, configurable: true})
  try {
    const value = native.parseLlmJson('{"__llmserde_json_setter_probe__":1}')
    assert.strictEqual(Object.hasOwn(value, name), true)
    assert.strictEqual(value[name], 1)
    assert.strictEqual(setterCalls, 0)
  } finally { delete Object.prototype[name] }
  assert.strictEqual({}.admin, undefined)
  return inputs.length + 5
}
