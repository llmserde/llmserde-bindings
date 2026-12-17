const { spawnSync } = require('node:child_process')
test('JSON object keys are own data properties at every native return boundary', () => {
  // Jest's VM has different built-in prototypes from the native addon's realm.
  // Run the full identity/descriptor checks in one ordinary Node realm.
  const script = `
    const check = require(${JSON.stringify(require.resolve('../../scripts/check-node-boundary.cjs'))});
    const count = check(require(${JSON.stringify(require.resolve('../index'))}), require(${JSON.stringify(require.resolve('../report'))}));
    // Six object-boundary cases plus five strict-JSON whitespace controls.
    if (count !== 11) throw Error('incomplete boundary cases');
  `
  const child = spawnSync(process.execPath, ['-e', script], {encoding: 'utf8'})
  expect(child.stderr).toBe('')
  expect(child.status).toBe(0)
})
