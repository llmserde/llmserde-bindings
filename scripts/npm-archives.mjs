// The same reviewed, ordered set of archives is used for signing and publication.
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';

const read = file => JSON.parse(readFileSync(file, 'utf8'));
const manifest = read('node/package.json');
const index = read('dist/packages.json');
const version = manifest.version;
const mode = process.argv[2];
const rootOnly = mode === '--sign-npm-root';
const dependencies = rootOnly ? read('release/npm-platforms-0.1.0.json') : manifest.optionalDependencies;
const names = [...Object.keys(dependencies), manifest.name];
assert.equal(manifest.name, 'llmserde');
assert.deepEqual(Object.keys(index).sort(), [...names].sort());
const subjects = names.map(name => {
  assert.match(name, /^llmserde(?:-[a-z0-9-]+)?$/);
  const filename = name + '-' + version + '.tgz';
  assert.equal(index[name], filename);
  // A bare dist/file.tgz may be treated as GitHub owner/repo by npm.
  const path = './dist/' + filename;
  const bytes = readFileSync(path);
  assert.ok(bytes.length);
  const digest = { sha512: createHash('sha512').update(bytes).digest('hex') };
  return { path, filename, subject: { name: 'pkg:npm/' + name + '@' + version, digest } };
});

if (mode === '--list') {
  for (const { path } of subjects) console.log(path);
} else if (mode === '--sign-first-release' || rootOnly) {
  assert.equal(version, '0.1.0');
  assert.equal(process.env.GITHUB_REPOSITORY, 'llmserde/llmserde-bindings');
  assert.equal(process.env.GITHUB_REF, rootOnly ? 'refs/tags/npm-root-0.1.0' : 'refs/tags/v' + version);
  if (rootOnly) assert.equal(subjects.length, 8);
  // Use npm's own GitHub OIDC signer so an owner can publish from a local
  // login with --provenance-file, without copying login credentials into CI.
  const global = execFileSync('npm', ['root', '-g'], { encoding: 'utf8' }).trim();
  const requireNpm = createRequire(resolve(global, 'npm/package.json'));
  const { generateProvenance } = requireNpm('./node_modules/libnpmpublish/lib/provenance.js');
  mkdirSync('provenance', { recursive: true });
  for (const { filename, subject } of rootOnly ? subjects.slice(-1) : subjects) {
    const bundle = await generateProvenance([subject], {});
    writeFileSync('provenance/' + filename + '.sigstore', JSON.stringify(bundle));
  }
} else {
  throw new Error('expected --list, --sign-first-release or --sign-npm-root');
}
