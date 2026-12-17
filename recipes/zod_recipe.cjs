'use strict'
// Run from a fresh consumer with the installed root/native packages and zod 4.5.4.
const assert = require('node:assert/strict')
const { z } = require('zod')
const { parseWithReport } = require('llmserde/report')
// Required property, unknown fields rejected, no coercion or default insertion.
const Count = z.strictObject({ count: z.number().int() })
function accept(raw, repair = false) {
  const upstream = parseWithReport(raw, value => Count.parse(value), { repairTruncation: repair })
  const application_decision = upstream.status === 'rejected' ? 'rejected_upstream'
    : upstream.report.disposition === 'recovered' ? 'rejected_recovery' : 'accepted'
  return { upstream, application_decision }
}
const clean = accept('{"count":2}')
assert.equal(clean.application_decision, 'accepted')
assert.deepEqual(clean.upstream.value, { count: 2 })
assert.equal(clean.upstream.report.checks.application_type, 'passed')
assert.equal(clean.upstream.report.checks.schema, 'not_run')
assert.equal(clean.upstream.report.preservation.status, 'unknown')
for (const raw of ['{"count":"2"}', '{"count":true}', '{}', '{"count":2,"extra":1}']) {
  const result = accept(raw).upstream
  assert.equal(result.status, 'rejected')
  assert.equal(result.error.code, 'application_type_rejected')
  assert.equal(result.error.upstream_disposition, 'accepted')
}
// JavaScript represents 2 and 2.0 as the same Number.
assert.equal(accept('{"count":2.0}').upstream.status, 'accepted')
const ambiguous = accept('{"count":2} {"count":3}')
assert.equal(ambiguous.upstream.status, 'rejected')
assert.equal(ambiguous.upstream.report.checks.application_type, 'not_run')
const recovered = accept('{"count":2', true)
assert.equal(recovered.application_decision, 'rejected_recovery')
assert.equal(recovered.upstream.status, 'accepted')
assert.equal(recovered.upstream.report.disposition, 'recovered')
console.log(JSON.stringify({ clean, ambiguous, recovered }))
