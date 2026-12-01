"""Structural tests for the experimental arithmetic projection."""
import itertools
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'bench'))
from infix import format_predicate, parse_predicate
from handoff import MAX, expression

TYPES = {'a': 'nat', 'b': 'pos', 'sum': 'nat', 'items': 'nats', 'count': 'nats1'}
A = ['var', 'a']


class Notation(unittest.TestCase):
    def check_tree(self, tree):
        text = format_predicate(tree, TYPES)
        self.assertEqual(parse_predicate(text, TYPES), tree)
        return text

    def test_grouping_and_checked_overflow(self):
        for parent, child, right in itertools.product(('add', 'mul'), ('add', 'mul'), (False, True)):
            subtree = [child, A, A]
            operands = [A, subtree] if right else [subtree, A]
            self.check_tree(['le', [parent, *operands], A])
        exceeds = ['mul', ['lit', MAX], ['lit', 2]]
        expr = ['le', ['mul', ['lit', 0], exceeds], A]
        text = self.check_tree(expr)
        self.assertEqual(text, '0 * (2147483647 * 2) <= a')
        with self.assertRaises(ValueError):
            expression(parse_predicate(text, TYPES), TYPES, {'a': 0})
        self.assertTrue(expression(parse_predicate('0 * 2147483647 * 2 <= a', TYPES), TYPES, {'a': 0})[1])

    def test_generated_trees_and_identifier_collisions(self):
        rng = random.Random(61876)

        def numeric(depth):
            leaves = [A, ['var', 'sum'], ['lit', 0], ['lit', MAX], ['sum', 'items'], ['count', 'count']]
            if depth == 0 or rng.randrange(3) == 0:
                return rng.choice(leaves)
            return [rng.choice(('add', 'mul')), numeric(depth - 1), numeric(depth - 1)]
        for _ in range(512):
            self.check_tree(['le', numeric(4), numeric(4)])
        self.assertEqual(parse_predicate('sum + sum(count) <= count(items)', TYPES),
                         ['le', ['add', ['var', 'sum'], ['sum', 'count']], ['count', 'items']])
        self.assertEqual(parse_predicate(' a\t* (2\n+3) <= b ', TYPES),
                         ['le', ['mul', A, ['add', ['lit', 2], ['lit', 3]]], ['var', 'b']])

    def test_versioned_strict_comparison(self):
        types = {'age':'nat','ttl':'pos'}
        tree = ['lt', ['var','age'], ['var','ttl']]
        self.assertEqual(format_predicate(tree,types,'handoff/0.2'),'age < ttl')
        self.assertEqual(parse_predicate('age < ttl',types,'handoff/0.2'),tree)
        with self.assertRaises(ValueError):
            parse_predicate('age < ttl',types)
        with self.assertRaises(ValueError):
            format_predicate(tree,types,'handoff/0.1')

    def test_invalid_text_domains_and_depth(self):
        for source in ('', 'a', 'a <= a <= a', '1 < 2', '00 <= 2', '-1 <= 0', '1.5 <= b',
                       '2147483648 <= a', 'unknown <= 2', 'sum(a) <= 2', 'sum(items + 1) <= 5',
                       'items <= 1', '1 <= a +', '1 <= a)', '1 <= (a', 'a <= b()', 'a <= b # hi',
                       'A <= b', '１ <= b', '1\u00a0<= b', 'a <= ' + '(' * 25 + 'a' + ')' * 25):
            with self.subTest(source=source), self.assertRaises(ValueError):
                parse_predicate(source, TYPES)
        tree = A
        for _ in range(23):
            tree = ['add', A, tree]
        self.check_tree(['le', A, tree])
        with self.assertRaises(ValueError):
            parse_predicate('1 <= ' + '+'.join(['1'] * 25), TYPES)


if __name__ == '__main__':
    unittest.main()
