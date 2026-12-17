"""Regression tests for the minimal, pinned local Maturin profile."""

import importlib.util
from pathlib import Path
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "install_minimal_maturin", ROOT / "scripts/install-minimal-maturin.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class MaturinProfileTests(unittest.TestCase):
    def test_install_is_exact_locked_and_has_no_default_features(self):
        command = MODULE.install_command(Path("/isolated/tools"))
        self.assertEqual(command[:3], ["cargo", "install", "maturin"])
        self.assertIn("--locked", command)
        self.assertIn("--no-default-features", command)
        self.assertNotIn("--features", command)
        version = command[command.index("--version") + 1]
        self.assertEqual(version, MODULE.MATURIN_VERSION)

    def test_pep517_backend_uses_the_same_exact_version(self):
        project = tomllib.loads((ROOT / "python/pyproject.toml").read_text())
        expected = f"maturin=={MODULE.MATURIN_VERSION}"
        self.assertEqual(project["build-system"]["requires"], [expected])
        self.assertIn(expected, project["project"]["optional-dependencies"]["dev"])


if __name__ == "__main__":
    unittest.main()
