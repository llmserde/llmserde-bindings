"""Pack real host addon bytes in an isolated npm layout and inspect the archive."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class PackageLicenseTests(unittest.TestCase):
    def test_platform_archive_carries_project_license_texts(self):
        platform = ROOT / 'node/npm/linux-x64-gnu'
        binary = platform / 'llmserde.linux-x64-gnu.node'
        if not binary.exists():
            self.fail('build or download the Linux x64 GNU addon before this packaging test')
        with tempfile.TemporaryDirectory(prefix='llmserde-license-pack-') as temp:
            work = Path(temp)
            (work / 'scripts').mkdir()
            shutil.copyfile(ROOT / 'scripts/pack-node.mjs', work / 'scripts/pack-node.mjs')
            shutil.copytree(platform, work / 'node/npm/linux-x64-gnu')
            for name in ['package.json', 'index.js', 'LICENSE-MIT', 'LICENSE-APACHE']:
                shutil.copyfile(ROOT / 'node' / name, work / 'node' / name)
            for name in ['LICENSE-MIT', 'LICENSE-APACHE']:
                shutil.copyfile(ROOT / name, work / name)
                # Do not accidentally test inherited files from a previous pack.
                (work / 'node/npm/linux-x64-gnu' / name).unlink(missing_ok=True)
            subprocess.run(['python3', str(ROOT / 'scripts/generate-notices.py'), '--manifest-path', str(ROOT / 'node/Cargo.toml'), '--out', str(work / 'artifacts/node-x86_64-unknown-linux-gnu/THIRD_PARTY_NOTICES'), '--surface', 'node', '--target', 'x86_64-unknown-linux-gnu'], check=True, capture_output=True)
            subprocess.run(['node', 'scripts/pack-node.mjs'], cwd=work, check=True)
            index = json.loads((work / 'dist/packages.json').read_text())
            with tarfile.open(work / 'dist' / index['llmserde-linux-x64-gnu']) as archive:
                for name in ['LICENSE-MIT', 'LICENSE-APACHE']:
                    self.assertEqual(archive.extractfile('package/' + name).read(), (ROOT / name).read_bytes())
                self.assertEqual(archive.extractfile('package/' + binary.name).read(), binary.read_bytes())
                prefix = 'package/THIRD_PARTY_NOTICES/llmserde-linux-x64-gnu/'
                notices = json.load(archive.extractfile(prefix + 'index.json'))
                self.assertTrue(notices['packages'])
                for record in notices['files']:
                    self.assertEqual(hashlib.sha256(archive.extractfile(prefix + record['path']).read()).hexdigest(), record['sha256'])
            bundle = work / 'artifacts/node-x86_64-unknown-linux-gnu/THIRD_PARTY_NOTICES'
            (bundle / notices['files'][0]['path']).write_text('altered notice')
            failed = subprocess.run(['node', 'scripts/pack-node.mjs'], cwd=work, capture_output=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn(b'notice', failed.stderr.lower())

if __name__ == '__main__': unittest.main()
