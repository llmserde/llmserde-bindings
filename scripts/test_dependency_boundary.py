"""Negative controls for the release dependency guard."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('boundary', Path(__file__).with_name('check-dependency-boundary.py'))
boundary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boundary)


class BoundaryTests(unittest.TestCase):
    def test_normal_build_graph(self):
        self.assertEqual(boundary.check_graph(
            'llmserde-python v0.1.0\nllmserde v0.1.0 (/some path)\nserde v1\nserde v1 (*)',
            'llmserde-python'), ['llmserde', 'llmserde-python', 'serde'])

    def test_each_forbidden_dependency_fails(self):
        for name in boundary.FORBIDDEN:
            with self.subTest(name=name), self.assertRaises(ValueError):
                boundary.check_graph(f'llmserde-python v1\nllmserde v1\n{name} v1', 'llmserde-python')

    def test_empty_and_wrong_scope_fail(self):
        for output in ('', 'serde v1', 'llmserde v1', 'llmserde-node v1\nllmserde v1'):
            with self.subTest(output=output), self.assertRaises(ValueError):
                boundary.check_graph(output, 'llmserde-python')


if __name__ == '__main__':
    unittest.main()
