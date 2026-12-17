#!/usr/bin/env python3
"""Bundle original notice texts for the locked normal/build dependency closure.

This is a conservative all-target inventory, not a claim every listed crate or
Rust-toolchain component is linked into the native library. No licence grants
are inferred from SPDX strings. Unknown missing texts stop packaging.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def notice_files(root):
    files = []
    for directory, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d not in {'.git', 'target', 'node_modules', '.build-tools', 'dist', 'THIRD_PARTY_NOTICES'})
        for name in sorted(names):
            if name.upper().startswith(('LICENSE', 'LICENCE', 'COPYING', 'NOTICE', 'COPYRIGHT')) or any(part.upper().startswith(('LICENSE', 'LICENCE')) for part in Path(directory).relative_to(root).parts):
                path = Path(directory) / name
                if path.is_file():
                    files.append(path)
    return files


def original_texts(package, upstream):
    root = Path(package['manifest_path']).parent
    files = notice_files(root)
    if package.get('license_file'):
        explicit = root / package['license_file']
        if not explicit.is_file():
            raise ValueError('missing declared license_file: ' + package['name'])
        if explicit not in files:
            files.append(explicit)
    if files:
        return [(p.relative_to(root).as_posix(), p.read_bytes(), {'origin': 'package', 'source_path': p.relative_to(root).as_posix()}) for p in files]
    key = package['name'] + '@' + package['version']
    entry = upstream.get(key)
    vcs = root / '.cargo_vcs_info.json'
    if not entry or not vcs.is_file():
        raise ValueError('unresolved original licence texts: ' + key)
    if json.loads(vcs.read_text(encoding='utf-8'))['git']['sha1'] != entry['git_sha'] or package.get('repository') != entry['repository']:
        raise ValueError('upstream notice revision does not match locked package: ' + key)
    result = []
    for record in entry['files']:
        data = (ROOT / 'notices' / record['path']).read_bytes()
        if digest(data) != record['sha256']:
            raise ValueError('vendored notice hash mismatch: ' + key)
        result.append((record['upstream_path'], data, {'origin': 'pinned_upstream', 'url': record['url'], 'git_sha': entry['git_sha']}))
    return result


def generate(manifest, output, surface, target):
    command = ['cargo', 'metadata', '--locked', '--format-version', '1', '--manifest-path', str(manifest)]
    metadata = json.loads(subprocess.check_output(command))
    nodes = {n['id']: n for n in metadata['resolve']['nodes']}
    pending = [metadata['resolve']['root']]
    selected = set()
    while pending:
        package = pending.pop()
        if package in selected:
            continue
        selected.add(package)
        for dependency in nodes[package]['deps']:
            if any(k['kind'] in (None, 'build') for k in dependency['dep_kinds']):
                pending.append(dependency['pkg'])
    upstream = json.loads((ROOT / 'notices/upstream.json').read_text(encoding='utf-8'))
    # Remove stale files: a prior bundle must not conceal a removed/missing text.
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    index = {'format_version': 1, 'surface': surface, 'target_label': target,
             'scope': 'all_target_resolved_normal_and_build_dependencies_plus_rust_toolchain_notices',
             'cargo_lock_sha256': digest(manifest.with_name('Cargo.lock').read_bytes()),
             'rustc': subprocess.check_output(['rustc', '--version', '--verbose'], text=True).strip(),
             'packages': [], 'files': []}
    def emit(relative, data, provenance):
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        index['files'].append({'path': relative, 'sha256': digest(data), **provenance})
    for package in sorted(metadata['packages'], key=lambda p: (p['name'], p['version'])):
        if package['id'] not in selected:
            continue
        key = package['name'] + '@' + package['version']
        index['packages'].append({'name': package['name'], 'version': package['version'], 'license': package['license'], 'source': package['source'], 'repository': package.get('repository')})
        for name, data, provenance in original_texts(package, upstream):
            emit('crates/' + key + '/' + name, data, provenance)
    sysroot = Path(subprocess.check_output(['rustc', '--print', 'sysroot'], text=True).strip())
    rust_docs = sysroot / 'share/doc/rust'
    copyright_file = rust_docs / 'COPYRIGHT-library.html'
    licenses = rust_docs / 'licenses'
    if not copyright_file.is_file() or not licenses.is_dir():
        raise ValueError('installed Rust distribution lacks library copyright/licence texts')
    emit('rust/COPYRIGHT-library.html', copyright_file.read_bytes(), {'origin': 'installed_rust_toolchain'})
    for path in sorted(licenses.rglob('*')):
        if path.is_file():
            emit('rust/licenses/' + path.relative_to(licenses).as_posix(), path.read_bytes(), {'origin': 'installed_rust_toolchain'})
    index['files'].sort(key=lambda entry: entry['path'])
    (output / 'index.json').write_text(json.dumps(index, indent=2, sort_keys=True, ensure_ascii=True) + '\n', encoding='utf-8')
    (output / 'README.txt').write_text('Original third-party notices for this build. SPDX metadata is an inventory, not legal clearance.\nThe resolved normal/build closure and Rust toolchain notices intentionally include more than necessarily linked code.\nProject MIT OR Apache-2.0 licensing does not relicense third-party material. See index.json for exact versions, origins and SHA-256 hashes.\n', encoding='utf-8')
    print(json.dumps({'packages': len(index['packages']), 'notice_files': len(index['files']), 'target_label': target, 'output': str(output)}))
    return index


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest-path', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--surface', choices=['node', 'python'], required=True)
    parser.add_argument('--target', default='host')
    args = parser.parse_args()
    try:
        generate(args.manifest_path.resolve(), args.out.resolve(), args.surface, args.target)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit('notice bundle: ' + str(error)) from error
