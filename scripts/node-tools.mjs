// Install build/test tools independently of the native packages being built.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { spawnSync } from 'node:child_process';

const root = resolve(import.meta.dirname, '../node');
const tooling = join(root, '.build-tools');
const [command, ...args] = process.argv.slice(2);
let result;
if (command === 'install') {
  const source = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8'));
  const lock = JSON.parse(readFileSync(join(root, 'package-lock.json'), 'utf8'));
  const manifest = {
    name: 'llmserde-build-tools', version: source.version, private: true,
    devDependencies: source.devDependencies, overrides: source.overrides,
  };
  lock.name = manifest.name;
  lock.version = manifest.version;
  lock.packages[''] = {
    name: manifest.name, version: manifest.version,
    devDependencies: manifest.devDependencies,
  };
  mkdirSync(tooling, { recursive: true });
  writeFileSync(join(tooling, 'package.json'), JSON.stringify(manifest, null, 2));
  writeFileSync(join(tooling, 'package-lock.json'), JSON.stringify(lock, null, 2));
  result = spawnSync('npm', ['ci', '--ignore-scripts', '--prefix', tooling], {
    stdio: 'inherit', shell: process.platform === 'win32',
  });
} else {
  const packages = { napi: '@napi-rs/cli', jest: 'jest', tsc: 'typescript' };
  if (!Object.hasOwn(packages, command)) throw new Error('expected install, napi, jest, or tsc');
  const directory = join(tooling, 'node_modules', packages[command]);
  const metadata = JSON.parse(readFileSync(join(directory, 'package.json'), 'utf8'));
  const entry = typeof metadata.bin === 'string' ? metadata.bin : metadata.bin[command];
  result = spawnSync(process.execPath, [join(directory, entry), ...args], {
    cwd: root, stdio: 'inherit',
  });
}
if (result.error) throw result.error;
process.exit(result.status ?? 1);
