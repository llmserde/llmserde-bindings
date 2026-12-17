"""Negative controls for original licence collection and provenance."""
import importlib.util
import json
from pathlib import Path
import tempfile
import shutil
import subprocess
import unittest

spec = importlib.util.spec_from_file_location('notices', Path(__file__).with_name('generate-notices.py'))
notices = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notices)

class NoticeTests(unittest.TestCase):
    def test_missing_text_is_not_replaced_by_spdx(self):
        with tempfile.TemporaryDirectory() as temp:
            package = {'name': 'missing', 'version': '1', 'license': 'MIT', 'manifest_path': str(Path(temp) / 'Cargo.toml')}
            with self.assertRaisesRegex(ValueError, 'unresolved'):
                notices.original_texts(package, {})

    def test_nested_original_bytes_and_source_path(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'legal').mkdir()
            (root / 'legal/LICENSE').write_bytes(b'Copyright original\npermission text\n')
            package = {'name': 'example', 'version': '1', 'manifest_path': str(root / 'Cargo.toml')}
            [(name, data, origin)] = notices.original_texts(package, {})
            self.assertEqual(name, 'legal/LICENSE')
            self.assertEqual(data, b'Copyright original\npermission text\n')
            self.assertEqual(origin, {'origin': 'package', 'source_path': 'legal/LICENSE'})
            self.assertNotIn('path', origin)  # must not overwrite bundle-relative path

    def test_wrong_revision_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / '.cargo_vcs_info.json').write_text(json.dumps({'git': {'sha1': 'wrong'}}))
            package = {'name': 'example', 'version': '1', 'repository': 'https://example.invalid', 'manifest_path': str(root / 'Cargo.toml')}
            with self.assertRaisesRegex(ValueError, 'revision'):
                notices.original_texts(package, {'example@1': {'git_sha': 'expected', 'repository': package['repository']}})

    def test_windows_checkout_preserves_vendored_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            subprocess.run(['git', '-C', str(root), 'config', 'core.autocrlf', 'true'], check=True)
            shutil.copyfile(notices.ROOT / '.gitattributes', root / '.gitattributes')
            shutil.copytree(notices.ROOT / 'notices/upstream', root / 'notices/upstream')
            subprocess.run(['git', '-C', str(root), 'add', '.'], check=True, capture_output=True)
            shutil.rmtree(root / 'notices/upstream')
            subprocess.run(['git', '-C', str(root), 'checkout-index', '-a'], check=True)
            manifest = json.loads((notices.ROOT / 'notices/upstream.json').read_text())
            for entry in manifest.values():
                for record in entry['files']:
                    self.assertEqual(notices.digest((root / 'notices' / record['path']).read_bytes()), record['sha256'])

    def test_vendored_hashes(self):
        manifest = json.loads((notices.ROOT / 'notices/upstream.json').read_text())
        for entry in manifest.values():
            for record in entry['files']:
                self.assertEqual(notices.digest((notices.ROOT / 'notices' / record['path']).read_bytes()), record['sha256'])
                self.assertIn(entry['git_sha'], record['url'])

if __name__ == '__main__': unittest.main()
