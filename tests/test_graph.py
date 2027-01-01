import tempfile
import unittest
from pathlib import Path

from repograph.index import build, impact


class GraphTests(unittest.TestCase):
    def sample(self, files):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        for name, code in files.items():
            (root / name).write_text(code)
        return build(root)

    def test_demo_evidence(self):
        root = Path(__file__).resolve().parents[1] / 'examples/checkout'
        symbols, edges, warnings = build(root)
        self.assertFalse(warnings)
        paths = impact(edges, 'pricing.calculate_tax')
        self.assertEqual(len(paths), 7)
        self.assertEqual(paths['api.create_order'],
                         [('api.create_order', 5), ('orders.checkout', 6), ('pricing.order_total', 7)])
        self.assertEqual(paths['accounting.list_of_taxes'], [('accounting.list_of_taxes', 11)])
        for caller, _, line in edges:
            s = symbols[caller]
            self.assertEqual(s['code'][line - s['line']],
                             (root / s['file']).read_text().splitlines()[line - 1])

    def test_cycles_and_shortest_path(self):
        edges = [('a','b',1), ('b','a',2), ('c','b',3), ('c','a',4)]
        self.assertEqual(impact(edges, 'a'), {'b':[('b',2)], 'c':[('c',4)]})

    def test_distinct_names_and_shadowed_parameter(self):
        _, edges, _ = self.sample({
            'a.py':'def f(): pass',
            'b.py':'def f(): pass\ndef g(): f()\ndef h(f): f()'})
        self.assertEqual(edges, [('b.g','b.f',2)])

    def test_bad_file_and_no_execution(self):
        symbols, _, warnings = self.sample({
            'bad.py':'def',
            'good.py':'raise RuntimeError()\nasync def f(): pass'})
        self.assertIn('good.f', symbols)
        self.assertEqual(warnings, ['bad.py (SyntaxError)'])

    def test_nested_call_is_not_outer_call(self):
        _, edges, _ = self.sample({'a.py':'def f(): pass\ndef g():\n    def h(): f()'})
        self.assertEqual(edges, [])
