#!/usr/bin/env python3
"""Bundle reviewed contract inputs, not generated implementation outputs."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

core, output = map(Path, sys.argv[1:])
output.mkdir(parents=True, exist_ok=True)
files = ['acceptance-cases.json', 'expected-envelopes.json']
hashes = {}
for name in files:
    data = (core / 'contract' / name).read_bytes()
    (output / name).write_bytes(data)
    hashes[name] = hashlib.sha256(data).hexdigest()
source = subprocess.check_output(['git', '-C', str(core), 'rev-parse', 'HEAD'], text=True).strip()
if subprocess.check_output(['git', '-C', str(core), 'status', '--porcelain', '--', 'contract'], text=True):
    raise SystemExit('contract inputs must be committed')
(output / 'identity.json').write_text(json.dumps({'source': source, 'sha256': hashes}, indent=2) + '\n')
shutil.copyfile(Path(__file__).with_name('smoke-python.py'), output / 'smoke-python.py')
