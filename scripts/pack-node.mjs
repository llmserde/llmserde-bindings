import { execFileSync } from 'node:child_process';
import { copyFileSync, cpSync, existsSync, mkdirSync, mkdtempSync, rmSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { createHash } from 'node:crypto';
const destination = resolve('dist');
mkdirSync(destination, { recursive: true });
const platformDirectories = readdirSync('node/npm').map(name => `node/npm/${name}`);
const args = process.argv.slice(2);
let selectedPlatforms = platformDirectories;
if (args.length) {
  if (args.length !== 2 || args[0] !== '--platform-package') {
    throw new Error('usage: node scripts/pack-node.mjs [--platform-package PACKAGE_NAME]');
  }
  selectedPlatforms = platformDirectories.filter(directory => {
    const metadata = JSON.parse(readFileSync(`${directory}/package.json`, 'utf8'));
    return metadata.name === args[1];
  });
  if (selectedPlatforms.length !== 1) throw new Error(`unknown platform package: ${args[1]}`);
}
const packages = [...selectedPlatforms, 'node'];
const index = {};
const targets = {
  'llmserde-linux-x64-gnu': 'x86_64-unknown-linux-gnu',
  'llmserde-linux-arm64-gnu': 'aarch64-unknown-linux-gnu',
  'llmserde-linux-x64-musl': 'x86_64-unknown-linux-musl',
  'llmserde-linux-arm64-musl': 'aarch64-unknown-linux-musl',
  'llmserde-darwin-x64': 'x86_64-apple-darwin',
  'llmserde-darwin-arm64': 'aarch64-apple-darwin',
  'llmserde-win32-x64-msvc': 'x86_64-pc-windows-msvc',
  'llmserde-win32-arm64-msvc': 'aarch64-pc-windows-msvc',
};
function copyNotices(packageName, staged) {
  const selected = packageName === 'llmserde' ? Object.keys(index) : [packageName];
  if (!selected.length) throw new Error('root package requires packed platform notice bundles');
  for (const name of selected) {
    const source = `artifacts/node-${targets[name]}/THIRD_PARTY_NOTICES`;
    const metadata = JSON.parse(readFileSync(`${source}/index.json`, 'utf8'));
    if (metadata.target_label !== targets[name] || !metadata.files?.length || !metadata.packages?.length) throw new Error(`missing or mismatched notice identity: ${name}`);
    for (const file of metadata.files) {
      if (createHash('sha256').update(readFileSync(`${source}/${file.path}`)).digest('hex') !== file.sha256) throw new Error(`notice hash mismatch: ${name}/${file.path}`);
    }
    cpSync(source, `${staged}/THIRD_PARTY_NOTICES/${name}`, {recursive: true});
  }
}
for (const directory of packages) {
  const metadata = JSON.parse(readFileSync(`${directory}/package.json`, 'utf8'));
  if (!existsSync(`${directory}/${metadata.main}`)) throw new Error(`missing native artifact or entry point: ${directory}/${metadata.main}`);
  // Stage the declared package contents; don't modify checked-out manifests
  // or let an npm files allowlist exclude the actual project licence texts.
  const staged = mkdtempSync(resolve(tmpdir(), 'llmserde-pack-'));
  let packed;
  try {
    for (const name of new Set([...(metadata.files || []), metadata.main, 'README.md'])) {
      if (existsSync(`${directory}/${name}`)) cpSync(`${directory}/${name}`, `${staged}/${name}`, { recursive: true });
    }
    for (const name of ['LICENSE-MIT', 'LICENSE-APACHE']) copyFileSync(name, `${staged}/${name}`);
    copyNotices(metadata.name, staged);
    metadata.files = [...new Set([...(metadata.files || []), 'LICENSE-MIT', 'LICENSE-APACHE', 'THIRD_PARTY_NOTICES'])];
    writeFileSync(`${staged}/package.json`, JSON.stringify(metadata, null, 2));
    [packed] = JSON.parse(execFileSync('npm', ['pack', staged, '--json', '--pack-destination', destination], { encoding: 'utf8' }));
  } finally {
    rmSync(staged, { recursive: true, force: true });
  }
  const shipped = new Set(packed.files.map(file => file.path));
  for (const name of ['LICENSE-MIT', 'LICENSE-APACHE']) {
    if (!shipped.has(name)) throw new Error(`packed archive ${packed.filename} omits ${name}`);
  }
  if (![...shipped].some(name => name.startsWith('THIRD_PARTY_NOTICES/'))) throw new Error(`packed archive ${packed.filename} omits dependency notices`);
  index[packed.name] = packed.filename;
}
writeFileSync(`${destination}/packages.json`, JSON.stringify(index, null, 2));
