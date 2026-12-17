"""Exercise the standalone oracle without importing smoke scripts' installation entry points."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class JsonEnvelopeTests(unittest.TestCase):
    def comparators(self):
        paths = [ROOT / 'scripts/smoke-python.py', ROOT / 'python/tests/test_report.py',
                 ROOT.parent / 'llmserde/scripts/verify-acceptance-parity.py']
        for path in paths:
            tree = ast.parse(path.read_text(encoding='utf-8'))
            function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'same_json')
            namespace = {}
            exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), 'exec'), namespace)
            yield namespace['same_json']

    def test_changed_kinds_missing_fields_and_nonfinite_numbers_refuse(self):
        for compare in self.comparators():
            for actual, expected in [(True,1), (1,True), (False,0), ({}, {'x':None}), ([],{}), ((1,),[1]), ({'a':[True]}, {'a':[1]}), ({1:'x'}, {'1':'x'}), (float('nan'),float('nan')), (float('inf'),float('inf'))]:
                self.assertFalse(compare(actual,expected), (actual,expected))

    def test_equivalent_json_values_and_numeric_representations_agree(self):
        for compare in self.comparators():
            for actual, expected in [(None,None), (True,True), ('é','é'), ({'b':None,'a':[1,False]}, {'a':[1.0,False],'b':None}), (0.5,0.5)]:
                self.assertTrue(compare(actual,expected), (actual,expected))

if __name__ == '__main__': unittest.main()
