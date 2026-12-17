'use strict'
const { spawnSync } = require('node:child_process')

for (const kind of ['numbers', 'decoders']) {
  test(kind + ' preserve the native application boundary', () => {
    // The native addon and JSON.parse use one ordinary Node realm, not Jest's
    // VM prototypes. Strict rejection mode also observes the microtask drain.
    const script = [
      'const native = require(' + JSON.stringify(require.resolve('../index')) + ');',
      'const report = require(' + JSON.stringify(require.resolve('../report')) + ');',
      'const check = require(' + JSON.stringify(require.resolve('../../scripts/check-node-' + kind + '.cjs')) + ');',
      'const count = ' + (kind === 'numbers' ? 'check(native, report)' : 'check(report)') + ';',
      'if (count !== 17) throw Error("incomplete boundary controls");',
    ].join('\n')
    const child = spawnSync(process.execPath, ['--unhandled-rejections=strict', '-e', script], { encoding: 'utf8' })
    expect(child.stderr).toBe('')
    expect(child.status).toBe(0)
  })
}
