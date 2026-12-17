#!/usr/bin/env python3
"""Check compiled normal/build graphs, not every package present in Cargo.lock."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = {
    'llmserde-providers', 'llmserde-client', 'reqwest', 'ureq', 'hyper',
    'hyper-util', 'rustls', 'native-tls', 'openssl', 'openssl-sys',
    'tokio-rustls', 'tokio-native-tls', 'aws-lc-rs', 'aws-lc-sys',
}


def check_graph(output, root):
    packages = {line.split()[0] for line in output.splitlines() if line.strip()}
    if not {root, 'llmserde'} <= packages:
        raise ValueError('missing binding/core: empty or wrong dependency graph')
    forbidden = sorted(packages & FORBIDDEN)
    if forbidden:
        raise ValueError(f'provider/transport dependencies in parsing binding: {forbidden}')
    return sorted(packages)


def main():
    result = {}
    for language in ('python', 'node'):
        output = subprocess.check_output([
            'cargo', 'tree', '--locked', '--manifest-path',
            str(ROOT / language / 'Cargo.toml'), '--edges', 'normal,build',
            '--prefix', 'none', '--format', '{p}',
        ], text=True)
        result[language] = check_graph(output, f'llmserde-{language}')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
