'use strict'
const native = require('./index.js')
const { isPromise } = require('node:util').types
const promiseThen = Promise.prototype.then
const discard = () => {}
/** A decoder must perform runtime validation and throw on rejection. */
function parseWithReport(raw, decoder, options) {
  const result = native.parseWithReport(raw, options)
  if (result.status === 'accepted' && decoder !== undefined) {
    if (typeof decoder !== 'function') throw new TypeError('decoder must be a runtime validation function')
    try {
      const value = decoder(result.value)
      if (value === undefined) throw new TypeError("decoder must return a value; use null for JSON null")
      if (isPromise(value)) {
        // Do not consult caller-shadowed .then/.catch properties. Discard both
        // settlement values so observing fulfillment cannot create a rejected
        // child by assimilating a subsequently modified thenable payload.
        promiseThen.call(value, discard, discard)
        throw new TypeError('decoder must be synchronous')
      }
      if (value && typeof value.then === 'function') {
        // Observe rejection without accepting or awaiting the asynchronous result.
        Promise.resolve(value).catch(() => {})
        throw new TypeError('decoder must be synchronous')
      }
      if (value && typeof value[Symbol.asyncIterator] === 'function') throw new TypeError('decoder must return a synchronous value')
      result.value = value
      result.report.checks.application_type = 'passed'
    } catch (_) {
      const upstreamDisposition = result.report.disposition
      delete result.value
      result.status = 'rejected'
      result.report.disposition = 'rejected'
      result.report.checks.application_type = 'failed'
      result.error = { stage: 'application_type', code: 'application_type_rejected', input_span: result.report.selection.input_span, path: null, upstream_disposition: upstreamDisposition }
    }
  }
  return result
}
module.exports = { parseWithReport }
