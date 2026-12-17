'use strict'
const assert = require('node:assert/strict')
const vm = require('node:vm')

// Run under --unhandled-rejections=strict. The caller must let Node drain its
// microtasks: a swallowed decoder result must not create a rejected child.
module.exports = function checkDecoders({ parseWithReport }) {
  let nativeGetterReads = 0
  function shadow(promise, field, descriptor) {
    Object.defineProperty(promise, field, descriptor)
    return promise
  }
  const throwingGetter = { get() { nativeGetterReads++; throw Error('must not read native override') } }
  class OrdinaryPromise extends Promise {}
  const factories = [
    () => Promise.resolve(42),
    () => Promise.reject(Error('ordinary rejection')),
    () => shadow(Promise.resolve(42), 'then', { value: undefined }),
    () => shadow(Promise.reject(Error('masked rejection')), 'then', { value: 0 }),
    () => shadow(Promise.resolve(42), 'then', throwingGetter),
    () => shadow(Promise.reject(Error('masked getter rejection')), 'then', throwingGetter),
    () => shadow(Promise.reject(Error('masked catch rejection')), 'catch', throwingGetter),
    () => shadow(OrdinaryPromise.reject(Error('subclass')), 'then', { value: null }),
    () => shadow(vm.runInNewContext('Promise.reject(new Error("other realm"))'), 'then', { value: false }),
    () => {
      const payload = {}
      const promise = Promise.resolve(payload)
      // Fulfillment passthrough would assimilate this now-poisoned payload and
      // create an unobserved rejected child. Both intrinsic handlers must discard.
      Object.defineProperty(payload, 'then', { get() { throw Error('do not forward fulfillment') } })
      return promise
    },
    () => ({ then(_resolve, reject) { reject(Error('ordinary thenable')) } }),
    () => undefined,
    () => (async function* () { throw Error('must not execute async generator') })(),
  ]
  const raw = '[1'
  const options = { repairTruncation: true }
  const upstream = parseWithReport(raw, undefined, options)
  assert.strictEqual(upstream.report.disposition, 'recovered')
  for (const factory of factories) {
    const result = parseWithReport(raw, factory, options)
    assert.strictEqual(result.status, 'rejected')
    assert.strictEqual(Object.hasOwn(result, 'value'), false)
    assert.deepStrictEqual(result.report, {
      ...upstream.report,
      disposition: 'rejected',
      checks: { ...upstream.report.checks, application_type: 'failed' },
    })
    assert.strictEqual(result.error.upstream_disposition, 'recovered')
    assert.strictEqual(result.error.code, 'application_type_rejected')
    assert.deepStrictEqual(result.error.input_span, upstream.report.selection.input_span)
  }
  assert.strictEqual(nativeGetterReads, 0)
  const custom = [
    null, { then: 0 }, { [Symbol.toStringTag]: 'Promise' },
    (function* () { throw Error('must not execute synchronous generator') })(),
  ]
  for (const value of custom) {
    const result = parseWithReport('42', () => value)
    assert.strictEqual(result.status, 'accepted')
    assert.strictEqual(result.value, value)
    assert.strictEqual(result.report.checks.application_type, 'passed')
    assert.strictEqual(result.report.preservation.status, 'unknown')
  }
  return factories.length + custom.length
}
