const { parseWithReport } = require('../report')
const cases = require('../../../llmserde/contract/acceptance-cases.json')
// Resolve the portable corpus from the same sibling layout as Cargo.
for (const c of cases) {
  test(`partial report: ${c.id}`, () => {
    const r = parseWithReport(c.raw, undefined, { repairTruncation: c.repair, salvageNested: c.salvage, candidateSelection: c.selection })
    const schema = require('../../../llmserde/contract/acceptance-report.schema.json')
    require('../index').validate(JSON.stringify(r), JSON.stringify(schema))
    expect(r).toEqual(require('../../../llmserde/contract/expected-envelopes.json')[c.id])
    expect(r.status).toBe(c.status)
    if (r.status === 'accepted') {
      expect(r.value).toEqual(c.value)
      for (const [field, expected] of [['was_repaired','repaired'],['was_salvaged','salvaged'],['was_extracted','extracted']])
        expect(r.report.outcome[field]).toBe(c[expected])
    } else expect(r.error.code).toBe(c.code)
    expect(r.report.preservation.status).toBe('unknown')
  })
}
test('runtime decoder rejects without discarding parse evidence', () => {
  const decode = value => { if (!Number.isInteger(value.a)) throw new Error('integer a required'); return value.a }
  expect(parseWithReport('{"a":1,}', decode).value).toBe(1)
  const r = parseWithReport('{"a":"x"}', decode)
  expect(r.status).toBe('rejected')
  expect(r.error.stage).toBe('application_type')
  expect(r.report.checks.deserialization).toBe('passed')
  expect(r.value).toBeUndefined()
})
test('a rejecting asynchronous decoder cannot leak an unhandled rejection', () => {
  const { spawnSync } = require('node:child_process')
  const entry = require.resolve('../report')
  const child = spawnSync(process.execPath, ['--unhandled-rejections=strict', '-e', `
    const {parseWithReport}=require(${JSON.stringify(entry)});
    const result=parseWithReport('42', async () => { throw new Error('async failure') });
    if(result.status!=='rejected'||result.report.checks.deserialization!=='passed')process.exit(2);
    setImmediate(()=>process.exit(0));
  `], { encoding: 'utf8' })
  expect(child.status).toBe(0)
})

test('selection precedes application decoding and preserves rejection span', () => {
  const called = []
  const decode = v => { called.push(v); if (!Number.isInteger(v.workspace)) throw new Error('integer required'); return v.workspace }
  const raw = '{"workspace":"x"} {"workspace":7}'
  expect(parseWithReport(raw, decode).error.code).toBe('ambiguous_candidates')
  expect(called).toEqual([])
  const r = parseWithReport(raw, decode, {candidateSelection:'first'})
  expect(r.error.stage).toBe('application_type')
  expect(r.error.input_span).toEqual([0,17])
  expect(called).toHaveLength(1)
  expect(parseWithReport(raw, decode, {candidateSelection:'last'}).value).toBe(7)
})
test('repair does not implicitly enable nested salvage', () => {
  expect(require('../index').parseLlmJson('{"args":[1,2]', {repairTruncation:true})).toEqual({args:[1,2]})
})

test('consumer refusal retains upstream recovery disposition', () => {
  const r = parseWithReport('[1', () => { throw new Error('recovery refused') }, {repairTruncation:true})
  expect(r.status).toBe('rejected')
  expect(r.error.upstream_disposition).toBe('recovered')
  expect(r.report.outcome.was_repaired).toBe(true)
})
test('undefined decoder result cannot serialize as an accepted envelope without a value', () => {
  expect(parseWithReport('42', () => undefined).status).toBe('rejected')
  expect(parseWithReport('null', () => null).value).toBeNull()
})

test('async generators are refused without executing their deferred body', () => {
  let entered = false
  const r = parseWithReport('42', async function* () { entered = true; throw Error('deferred rejection') })
  expect(r.status).toBe('rejected')
  expect(r.report.checks.application_type).toBe('failed')
  expect(entered).toBe(false)
})

test('a synchronous generator is a caller-owned value, not executed validation', () => {
  let entered = false
  const r = parseWithReport('42', function* () { entered = true; yield 42 })
  expect(r.status).toBe('accepted')
  expect(r.report.preservation.status).toBe('unknown')
  expect(entered).toBe(false)
  r.value.return()
})
test('spans are UTF-8 byte offsets, not UTF-16 string indices', () => {
  const raw = 'é 😀 {"a":1}'
  const span = parseWithReport(raw).report.selection.input_span
  expect(span).toEqual([8, Buffer.byteLength(raw, 'utf8')])
  expect(Buffer.from(raw, 'utf8').subarray(span[0], span[1]).toString()).toBe('{"a":1}')
  expect(raw.slice(span[0], span[1])).not.toBe('{"a":1}')
})
test('confidential diagnostics cover parsing, validation and decoder refusal', () => {
  const native = require('../index')
  const { parseWithReport } = require('../report')
  const marker = 'PRIVATE_JOURNAL_FIXTURE'
  const options = { captureErrorInput: false }
  const raw = JSON.stringify(marker)
  const invalid = '{"' + marker + '": !}'
  for (const parse of [native.sanitize, native.parseLlmJson]) {
    expect(() => parse(invalid, options)).toThrow()
    try { parse(invalid, options) } catch (error) { expect(error.message).not.toContain(marker) }
  }
  const schema = '{"type":"integer"}'
  expect(() => native.validate(raw, schema)).toThrow(marker)
  expect(() => native.validate(raw, schema, options)).toThrow(/^validation failed$/)
  expect(native.validate('1', schema, options)).toBe('1')
  const result = parseWithReport(raw, value => { throw new Error(value) }, options)
  expect(result.error.code).toBe('application_type_rejected')
  expect(JSON.stringify(result)).not.toContain(marker)
  expect(parseWithReport(invalid, undefined, options).status).toBe('rejected')
})
