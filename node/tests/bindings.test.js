/**
 * Tests for the llmserde Node.js bindings.
 *
 * Prerequisites:
 *   cd llmserde-bindings/node
 *   npm install
 *   napi build --platform          # or: cargo build && cp target/debug/libllmserde.so llmserde.linux-x64-gnu.node
 *   npx jest
 */

'use strict'

// After `napi build --platform` the .node file sits next to index.js.
// We require index.js which performs the platform-aware load.
const llmserde = require('../index.js')

// ---------------------------------------------------------------------------
// sanitize()
// ---------------------------------------------------------------------------

describe('sanitize()', () => {
  test('cleans a basic object', () => {
    const result = llmserde.sanitize('{"key": "value"}')
    expect(JSON.parse(result)).toEqual({ key: 'value' })
  })

  test('strips trailing comma and comment from markdown fence', () => {
    const raw = `Here is your config:
\`\`\`json
{
  "server": "localhost",
  "port": 8080,
  "features": ["logging", "auth",], // trailing comma
}
\`\`\`
Enjoy!`
    const data = JSON.parse(llmserde.sanitize(raw))
    expect(data.server).toBe('localhost')
    expect(data.port).toBe(8080)
    expect(data.features).toEqual(['logging', 'auth'])
  })

  test('strips conversational preamble', () => {
    const raw = 'Sure! Here is the JSON: {"key": "value"}'
    expect(JSON.parse(llmserde.sanitize(raw))).toEqual({ key: 'value' })
  })

  test('extracts from markdown fence', () => {
    const raw = '```json\n{"x": 1}\n```'
    expect(JSON.parse(llmserde.sanitize(raw))).toEqual({ x: 1 })
  })

  test('returns a string', () => {
    expect(typeof llmserde.sanitize('{"a": 1}')).toBe('string')
  })

  test('throws when no JSON is present', () => {
    expect(() => llmserde.sanitize('There is no JSON here.')).toThrow()
  })
})

// ---------------------------------------------------------------------------
// parseLLMJson()
// ---------------------------------------------------------------------------

describe('parseLlmJson()', () => {
  // parseLlmJson returns a native value. sanitize() is the string variant.
  test('returns a native object, not a string', () => {
    const value = llmserde.parseLlmJson('{"name": "Alice", "age": 30}')
    expect(typeof value).toBe('object')
    expect(value).toEqual({ name: 'Alice', age: 30 })
  })

  test('handles markdown fence', () => {
    expect(llmserde.parseLlmJson('```json\n{"x": 99}\n```')).toEqual({ x: 99 })
  })

  test('repairTruncation: true closes truncated object', () => {
    const truncated = '{"key": "value", "list": [1, 2, 3'
    const data = llmserde.parseLlmJson(truncated, { repairTruncation: true })
    expect(data.key).toBe('value')
    expect(data.list.slice(0, 3)).toEqual([1, 2, 3])
  })

  test('repairTruncation defaults to false — throws on truncated input', () => {
    expect(() => llmserde.parseLlmJson('{"name": "Bob", "val": ')).toThrow()
  })

  test('handles nested types', () => {
    const data = llmserde.parseLlmJson(
      '{"flag": true, "score": 3.14, "nada": null, "tags": ["a", "b"]}'
    )
    expect(data.flag).toBe(true)
    expect(data.score).toBeCloseTo(3.14)
    expect(data.nada).toBeNull()
    expect(data.tags).toEqual(['a', 'b'])
  })

  test('handles top-level array', () => {
    expect(llmserde.parseLlmJson('[1, 2, 3]')).toEqual([1, 2, 3])
  })

  test('handles a scalar root', () => {
    expect(llmserde.parseLlmJson('42')).toBe(42)
  })

  test('throws when no JSON present', () => {
    expect(() => llmserde.parseLlmJson('nothing here')).toThrow()
  })

  test('accepts undefined options', () => {
    expect(llmserde.parseLlmJson('{"ok": true}', undefined)).toEqual({ ok: true })
  })

  test('sanitize() still returns a string', () => {
    const text = llmserde.sanitize('{"ok": true}')
    expect(typeof text).toBe('string')
    expect(JSON.parse(text)).toEqual({ ok: true })
  })
})

// ---------------------------------------------------------------------------
// sanitize() with options
// ---------------------------------------------------------------------------

describe('sanitize() with options', () => {
  test('repairTruncation: true closes truncated object', () => {
    const truncated = '{"name": "Alice", "scores": [1, 2, 3'
    const data = JSON.parse(llmserde.sanitize(truncated, { repairTruncation: true }))
    expect(data.name).toBe('Alice')
  })

  test('repairTruncation: false throws on truncated input', () => {
    const truncated = '{"name": "Bob", "val": '
    expect(() => llmserde.sanitize(truncated, { repairTruncation: false })).toThrow()
  })

  test('no options still works (backward compat)', () => {
    const result = llmserde.sanitize('{"x": 1}')
    expect(JSON.parse(result)).toEqual({ x: 1 })
  })

  test('undefined options still works', () => {
    const result = llmserde.sanitize('{"x": 2}', undefined)
    expect(JSON.parse(result)).toEqual({ x: 2 })
  })
})

// ---------------------------------------------------------------------------
// validate()
// ---------------------------------------------------------------------------

const PERSON_SCHEMA = JSON.stringify({
  type: 'object',
  properties: {
    name: { type: 'string' },
    age: { type: 'integer' },
  },
  required: ['name', 'age'],
})

describe('validate()', () => {
  test('valid data passes and returns clean JSON string', () => {
    const raw = '{"name": "Alice", "age": 30}'
    const result = llmserde.validate(raw, PERSON_SCHEMA)
    expect(JSON.parse(result)).toEqual({ name: 'Alice', age: 30 })
  })

  test('valid data inside markdown fence', () => {
    const raw = '```json\n{"name": "Bob", "age": 25}\n```'
    const result = llmserde.validate(raw, PERSON_SCHEMA)
    expect(JSON.parse(result).name).toBe('Bob')
  })

  test('schema mismatch throws', () => {
    const raw = '{"name": 42, "age": 30}'  // name should be string
    expect(() => llmserde.validate(raw, PERSON_SCHEMA)).toThrow()
  })

  test('missing required field throws', () => {
    const raw = '{"name": "Alice"}'  // age required
    expect(() => llmserde.validate(raw, PERSON_SCHEMA)).toThrow()
  })

  test('no JSON throws', () => {
    expect(() => llmserde.validate('no json', PERSON_SCHEMA)).toThrow()
  })

  test('repairTruncation: true repairs then validates', () => {
    const truncated = '{"name": "Alice", "age": 30'
    const result = llmserde.validate(truncated, PERSON_SCHEMA, { repairTruncation: true })
    const data = JSON.parse(result)
    expect(data.name).toBe('Alice')
    expect(data.age).toBe(30)
  })

  test('invalid JSON schema throws', () => {
    expect(() => llmserde.validate('{"x": 1}', 'not json at all')).toThrow()
  })
})

// ---------------------------------------------------------------------------
// findIncompleteReason()
// ---------------------------------------------------------------------------

describe('findIncompleteReason()', () => {
  test('complete input returns null', () => {
    expect(llmserde.findIncompleteReason('{"a": 1}')).toBeNull()
  })

  test('unclosed string', () => {
    expect(llmserde.findIncompleteReason('{"a": "hello')).toBe('unclosed_string')
  })

  test('unclosed delimiters', () => {
    expect(llmserde.findIncompleteReason('{"a": [1, 2, 3]')).toBe('unclosed_delimiters')
  })

  test('empty input returns null', () => {
    expect(llmserde.findIncompleteReason('')).toBeNull()
  })
})
