import { deepStrictEqual, strictEqual } from 'node:assert';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve, join } from 'node:path';
import { createRequire } from 'node:module';
for (const name of ['NAPI_RS_NATIVE_LIBRARY_PATH', 'NODE_PATH', 'NODE_OPTIONS']) {
  if (process.env[name]) throw new Error(`remove module-loading override before artifact verification: ${name}`);
}
const artifacts = resolve('dist');
const index = JSON.parse(readFileSync(`${artifacts}/packages.json`, 'utf8'));
const suffix = process.platform === 'linux' ? '-gnu' : process.platform === 'win32' ? '-msvc' : '';
const platformPackage = `llmserde-${process.platform}-${process.arch}${suffix}`;
if (!index[platformPackage] || !index.llmserde) throw new Error(`missing packed artifact: ${platformPackage}`);
const work = mkdtempSync(join(tmpdir(), 'llmserde-install-'));
writeFileSync(join(work, 'package.json'), '{"private":true}');
const auto = process.argv[3] === '--auto-platform';
const inputs = auto ? [resolve(artifacts, index.llmserde)]
  : ['--omit=optional', resolve(artifacts, index[platformPackage]), resolve(artifacts, index.llmserde)];
const install = spawnSync('npm', ['install', '--ignore-scripts', '--no-audit', ...inputs],
  { cwd: work, stdio: 'inherit', shell: process.platform === 'win32' });
if (install.status !== 0) throw new Error('packed npm artifact installation failed');
const require = createRequire(join(work, 'package.json'));
if (auto) {
  const pins = JSON.parse(readFileSync('release/npm-platforms-0.1.0.json'));
  const root = require('llmserde/package.json');
  deepStrictEqual(root.optionalDependencies, Object.fromEntries(Object.keys(pins).map(k => [k, '0.1.0'])));
  const lock = require('./package-lock.json').packages;
  strictEqual(lock['node_modules/' + platformPackage].integrity, pins[platformPackage]);
  strictEqual(require(platformPackage + '/package.json').version, '0.1.0');
  // Simulate the unsupported architecture with the packed loader. It must
  // explain the limitation before attempting to resolve any native package.
  const { runInNewContext } = await import('node:vm');
  const { throws } = await import('node:assert/strict');
  const loader = readFileSync(require.resolve('llmserde'), 'utf8');
  throws(() => runInNewContext(loader, { process: { platform: 'win32', arch: 'x64' } }),
    /no Windows x64 npm binary/);
}
const llmserde = require('llmserde');
if (llmserde.parseLlmJson('{"ok":true}').ok !== true) throw new Error('parse failed');
if (typeof llmserde.sanitize('{"a":1}') !== 'string') throw new Error('sanitize failed');
const { parseWithReport } = require('llmserde/report');
const boundaryCases = createRequire(import.meta.url)('./check-node-boundary.cjs')(llmserde, {parseWithReport});
const numericCases = createRequire(import.meta.url)('./check-node-numbers.cjs')(llmserde, {parseWithReport});
const decoderCases = createRequire(import.meta.url)('./check-node-decoders.cjs')({parseWithReport});
strictEqual(parseWithReport('42', async function* () { throw new Error('deferred validation'); }).status, 'rejected');
const accepted = parseWithReport('{"a":1,}', value => value.a);
if (accepted.status !== 'accepted' || accepted.value !== 1 || accepted.report.preservation.status !== 'unknown') throw new Error('acceptance report failed');
const rejected = parseWithReport('{"a":"x');
if (rejected.status !== 'rejected' || rejected.error.code !== 'extraction_failed') throw new Error('structured rejection failed');
const recovered = parseWithReport('{"a":"x', undefined, { repairTruncation: true });
if (recovered.status !== 'accepted' || recovered.report.disposition !== 'recovered' || !JSON.parse(JSON.stringify(recovered)).report.outcome.was_repaired) throw new Error('serialized recovery report failed');
const invalidType = parseWithReport('42', () => { throw new Error('type rejected'); });
if (invalidType.status !== 'rejected' || invalidType.report.checks.deserialization !== 'passed' || invalidType.report.checks.application_type !== 'failed') throw new Error('decoder rejection lost parse evidence');

const reference = resolve(process.argv[2] || 'acceptance-reference');
const identity = JSON.parse(readFileSync(join(reference, 'identity.json'), 'utf8'));
for (const [name, digest] of Object.entries(identity.sha256)) {
  strictEqual(createHash('sha256').update(readFileSync(join(reference, name))).digest('hex'), digest);
}
const cases = JSON.parse(readFileSync(join(reference, 'acceptance-cases.json'), 'utf8'));
const expected = JSON.parse(readFileSync(join(reference, 'expected-envelopes.json'), 'utf8'));
if (!cases.length || new Set(cases.map(c => c.id)).size !== cases.length) throw new Error('empty or duplicate contract cases');
deepStrictEqual(Object.keys(expected).sort(), cases.map(c => c.id).sort());
for (const c of cases) {
  const result = parseWithReport(c.raw, undefined, {repairTruncation: c.repair || false, salvageNested: c.salvage || false, candidateSelection: c.selection || 'reject_ambiguous'});
  deepStrictEqual(result, expected[c.id], c.id);
  deepStrictEqual(JSON.parse(JSON.stringify(result)), result);
}
const refused = parseWithReport('[1', () => { throw new Error('consumer refuses recovery'); }, {repairTruncation: true});
strictEqual(refused.error.upstream_disposition, 'recovered');
strictEqual(refused.report.outcome.was_repaired, true);
strictEqual(parseWithReport('42', () => undefined).status, 'rejected');
strictEqual(parseWithReport('null', () => null).value, null);
strictEqual(parseWithReport('42', value => ({default: value})).report.preservation.status, 'unknown');
console.log(JSON.stringify({platform: process.platform, arch: process.arch, node: process.version, consumer: work, contract: identity, complete_envelopes: cases.length, runtime_decoder_checks: 5, native_boundary_cases: boundaryCases, numeric_boundary_cases: numericCases, decoder_boundary_cases: decoderCases}));
