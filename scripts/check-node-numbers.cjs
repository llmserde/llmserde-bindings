'use strict'
const assert = require('node:assert/strict')

// Independent oracle: native JSON numbers have JavaScript Number semantics.
// Do not derive expected values from another llmserde conversion path.
module.exports = function checkNumbers(native, report) {
  const safe = [
    '0', '-0', '4294967295', '4294967296', '4294967296.0', '4.294967296e9',
    '9007199254740991', '-4294967296', '-9007199254740991', '1.25', '1e-100',
    '{"count":4294967296,"nested":[9007199254740991,-4294967296]}',
    '{"__proto__":{"count":4294967296},"constructor":9007199254740991}',
  ]
  for (const raw of safe) {
    const expected = JSON.parse(raw)
    function decode(value) {
      assert.deepStrictEqual(value, expected, raw)
      if (typeof expected === 'number') {
        assert.strictEqual(typeof value, 'number', raw)
        if (Number.isInteger(expected)) assert.ok(Number.isSafeInteger(value), raw)
      }
      return value
    }
    decode(native.parseLlmJson(raw))
    for (const envelope of [
      native.parseWithReport(raw),
      report.parseWithReport(raw, decode),
    ]) {
      assert.strictEqual(envelope.status, 'accepted', raw)
      decode(envelope.value)
      assert.deepStrictEqual(
        JSON.parse(JSON.stringify(envelope)).value,
        JSON.parse(JSON.stringify(expected)),
        raw,
      )
    }
  }
  const unsafe = [
    '9007199254740992', '-9007199254740992',
    '{"count":9007199254740992}', '[-9007199254740992]',
  ]
  for (const raw of unsafe) {
    assert.throws(() => native.parseLlmJson(raw), /unsafe_integer/)
    let calls = 0
    const result = report.parseWithReport(raw, () => { calls++; return 0 })
    assert.strictEqual(calls, 0, raw)
    assert.strictEqual(result.status, 'rejected', raw)
    assert.strictEqual(result.error.code, 'unsafe_integer', raw)
    assert.strictEqual(Object.hasOwn(result, 'value'), false)
  }
  assert.strictEqual(report.parseWithReport('{"x":1,"x":2}').error.code, 'duplicate_key')
  return safe.length + unsafe.length
}
