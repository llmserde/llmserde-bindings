'use strict'

const { execFileSync } = require('node:child_process')
const fs = require('node:fs')
const { tmpdir } = require('node:os')
const path = require('node:path')
const llmserde = require('../index.js')

const README = fs.readFileSync(path.join(__dirname, '..', 'README.md'), 'utf8')

describe('Value-only helpers', () => {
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
    expect(() => JSON.parse(data)).toThrow()
  })

  test('explicit truncation repair closes a nested list', () => {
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
    // Match the variable name used in each example.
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

  test('CommonJS and native TypeScript examples resolve the public package', () => {
    const work = fs.mkdtempSync(path.join(tmpdir(), 'llmserde-readme-'))
    try {
      // Resolve package subpaths as a consumer would. Jest can resolve paths
      // that Node's ESM loader rejects, including missing .js extensions.
      const root = path.resolve(__dirname, '..')
      fs.mkdirSync(path.join(work, 'node_modules'))
      fs.symlinkSync(root, path.join(work, 'node_modules/llmserde'), 'junction')
      const run = (...args) => execFileSync(process.execPath, args, { cwd: work, encoding: 'utf8' })
      for (const [language, file] of [['javascript', 'example.cjs'], ['typescript', 'example.mts']]) {
        const snippet = README.match(new RegExp('^```' + language + '\\r?\\n([^]*?)^```', 'm'))
        expect(snippet).not.toBeNull()
        fs.writeFileSync(path.join(work, file), snippet[1])
        if (file.endsWith('.mts')) {
          const tsc = require.resolve('typescript/bin/tsc', { paths: [path.join(root, '.build-tools'), root] })
          run(tsc, '--noEmit', '--strict', '--module', 'nodenext', '--target', 'ES2022', file)
        }
        const output = run(file)
        expect(output).toMatch(/^2 /)
        expect(output).toContain("application_type: 'passed'")
      }
    } finally {
      fs.rmSync(work, { recursive: true, force: true })
    }
  }, 30000)
})
