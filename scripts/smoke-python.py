#!/usr/bin/env python3
"""Install a wheel in a fresh environment, then compare complete reviewed envelopes."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import venv

def same_json(actual, expected):
    """Compare JSON kinds; booleans never equal numbers. Int/float may agree."""
    if expected is None:
        return actual is None
    if type(expected) is bool:
        return type(actual) is bool and actual is expected
    if type(expected) in (int, float):
        if type(actual) not in (int, float):
            return False
        # Non-finite floats are not JSON numbers. Reflexive NaN/Infinity must
        # never create a successful envelope comparison.
        return actual == expected and actual not in (float('inf'), float('-inf'))
    if type(expected) is str:
        return type(actual) is str and actual == expected
    if type(expected) is list:
        return type(actual) is list and len(actual) == len(expected) and all(
            same_json(a, e) for a, e in zip(actual, expected))
    if type(expected) is dict:
        return type(actual) is dict and all(type(k) is str for k in actual) and all(
            type(k) is str for k in expected) and actual.keys() == expected.keys() and all(
            same_json(actual[k], expected[k]) for k in expected)
    return False


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--dist', type=Path, default=Path('dist'))
parser.add_argument('--reference', type=Path, default=Path('acceptance-reference'))
parser.add_argument('--pip-runner', type=Path)
parser.add_argument('--installed', action='store_true')
args = parser.parse_args()
reference = args.reference.resolve()
identity = json.loads((reference / 'identity.json').read_text(encoding='utf-8'))
for name, expected_hash in identity['sha256'].items():
    assert hashlib.sha256((reference / name).read_bytes()).hexdigest() == expected_hash, name
if not args.installed:
    work = Path(tempfile.mkdtemp(prefix='llmserde-wheel-consumer-'))
    venv.EnvBuilder(with_pip=False).create(work / 'venv')
    python = work / 'venv' / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
    pip = [sys.executable, str(args.pip_runner)] if args.pip_runner else [sys.executable, '-m', 'pip']
    subprocess.run(pip + ['--python', str(python), 'install', '--no-index', '--find-links', str(args.dist.resolve()), 'llmserde'], check=True, cwd=work)
    subprocess.run([str(python), '-I', str(Path(__file__).resolve()), '--installed', '--reference', str(reference)], check=True, cwd=work)
    raise SystemExit(0)
import llmserde
from importlib.metadata import distribution
installed = distribution('llmserde')

# Exercise the value-only API on the same fixtures before and after upload.
assert llmserde.parse('{"ok": true}') == {'ok': True}
assert llmserde.parse('42') == 42
assert isinstance(llmserde.sanitize('{"a":1}'), str)
safe = llmserde.parse('{"big": 9007199254740991}')['big']
assert type(safe) is int and safe == 2**53 - 1
for unsafe in (2**53, 2**64 - 1):
    try:
        llmserde.parse(json.dumps({'big': unsafe}))
    except llmserde.LlmSerdeError as error:
        assert 'unsafe_integer' in str(error), error
    else:
        raise AssertionError(f'accepted unsafe integer {unsafe}')

notice_indices = [p for p in installed.files if str(p).replace('\\', '/').endswith('THIRD_PARTY_NOTICES/index.json')]
assert len(notice_indices) == 1, 'wheel must contain its notice inventory'
notice_root = Path(installed.locate_file(notice_indices[0])).parent
notices = json.loads((notice_root / 'index.json').read_text(encoding='utf-8'))
assert notices['packages'] and notices['files']
for record in notices['files']:
    assert hashlib.sha256((notice_root / record['path']).read_bytes()).hexdigest() == record['sha256'], record['path']
cases = json.loads((reference / 'acceptance-cases.json').read_text(encoding='utf-8'))
expected = json.loads((reference / 'expected-envelopes.json').read_text(encoding='utf-8'))
assert cases and len({case['id'] for case in cases}) == len(cases)
assert set(expected) == {case['id'] for case in cases}
for case in cases:
    result = llmserde.parse_with_report(case['raw'], repair_truncation=case.get('repair', False), salvage_nested=case.get('salvage', False), candidate_selection=case.get('selection', 'reject_ambiguous'))
    assert same_json(result, expected[case['id']]), (case['id'], result)
    assert same_json(json.loads(json.dumps(result)), result)

def refuse(value):
    raise ValueError('consumer refuses recovery')
result = llmserde.parse_with_report('[1', decoder=refuse, repair_truncation=True)
assert result['error']['upstream_disposition'] == 'recovered'
assert result['report']['outcome']['was_repaired']
assert result['report']['checks']['application_type'] == 'failed'
assert llmserde.parse_with_report('null', decoder=lambda value: None)['value'] is None
assert llmserde.parse_with_report('42', decoder=lambda value: {'default': value})['report']['preservation']['status'] == 'unknown'
print(json.dumps({'version': installed.version, 'platform': platform.platform(), 'machine': platform.machine(), 'python': platform.python_version(), 'module': llmserde.__file__, 'contract': identity, 'complete_envelopes': len(cases), 'runtime_decoder_checks': 3, 'notice_files': len(notices['files'])}))
