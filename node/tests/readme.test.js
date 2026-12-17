/**
 * The README's own examples, executed.
 *
 * The quick-start told first-time users to `JSON.parse` the result of
 * `parseLlmJson`, which returns a native value -- so the very first snippet a
 * new user copies threw `"[object Object]" is not valid JSON`. Prose about an
 * API is not a test of it; these are.
 */

'use strict'

const fs = require('node:fs')
const path = require('node:path')
const llmserde = require('../index.js')

const README = fs.readFileSync(path.join(__dirname, '..', 'README.md'), 'utf8')

describe('README quick-start', () => {
  const messyOutput = `Sure! Here is your config:
\`\`\`json
{
  "server": "localhost", // the host
  "port": 8080,
  "features": ["logging", "auth"],
}
\`\`\`
Enjoy!
`

  test('sanitize() returns a string you parse yourself', () => {
    const cleanJsonStr = llmserde.sanitize(messyOutput)
    expect(typeof cleanJsonStr).toBe('string')
    expect(JSON.parse(cleanJsonStr)).toEqual({
      server: 'localhost',
      port: 8080,
      features: ['logging', 'auth'],
    })
  })

  test('parseLlmJson() returns the value, already parsed', () => {
    const data = llmserde.parseLlmJson(messyOutput, { repairTruncation: true })
    expect(typeof data).toBe('object')
    expect(data.server).toBe('localhost')
    expect(data.features).toEqual(['logging', 'auth'])
    // The mistake the README used to teach.
    expect(() => JSON.parse(data)).toThrow()
  })

  test('the truncation-repair snippet produces the documented output', () => {
    const truncatedStream = '{"key": "value", "list": [1, 2, 3'
    const data = llmserde.parseLlmJson(truncatedStream, { repairTruncation: true })
    expect(data).toEqual({ key: 'value', list: [1, 2, 3] })
  })

  test('validate() takes the schema as a JSON string', () => {
    const schema = JSON.stringify({
      type: 'object',
      properties: { key: { type: 'string' } },
      required: ['key'],
    })
    const result = llmserde.validate('{"key": "value"}', schema)
    expect(typeof result).toBe('string')
    expect(JSON.parse(result)).toEqual({ key: 'value' })
  })
})

describe('README claims', () => {
  test('does not tell anyone to JSON.parse a parseLlmJson result', () => {
    // Per code fence: bind the names assigned from `parseLlmJson`, then look
    // for any of them being handed to `JSON.parse`. Matching a fixed variable
    // name would only catch the one spelling that was wrong last time.
    const offenders = []
    for (const fence of README.match(/```[\s\S]*?```/g) ?? []) {
      const bound = [...fence.matchAll(/(?:const|let|var)\s+(\w+)\s*=\s*(?:await\s+)?parseLlmJson\s*\(/g)]
        .map((match) => match[1])
      for (const name of bound) {
        if (new RegExp(`JSON\\.parse\\(\\s*${name}\\b`).test(fence)) {
          offenders.push(`${name} is parsed again after parseLlmJson`)
        }
      }
    }
    expect(offenders).toEqual([])
  })

  test('every exported name the README documents exists', () => {
    const imports = [...README.matchAll(/import \{([^}]+)\} from 'llmserde\/report'/g)]
    expect(imports.length).toBeGreaterThan(0)
    const report = require('../report.js')
    for (const match of imports) {
      for (const name of match[1].split(',').map(name => name.trim())) {
        expect(typeof report[name]).toBe('function')
      }
    }
  })
})
