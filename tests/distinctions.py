"""Check sample coverage against an independent pair-set oracle and the Node implementation."""
from copy import deepcopy
from itertools import combinations, product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from handoff import distinguish, select, witness

EX = ROOT / 'examples'
REPO = EX / 'repo'


def load(name):
    return json.loads((EX / name).read_text(encoding='utf-8'))


def run_node(cases):
    code = """
        import fs from 'node:fs';
        import {distinguishRepository} from './repo.mjs';
        const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
        const results = cases.map(([pack, rows, repo]) => {
          try { return distinguishRepository(pack, rows, repo); }
          catch { return 'invalid'; }
        });
        process.stdout.write(JSON.stringify(results));
    """
    proc = subprocess.run(['node', '--input-type=module', '-e', code], cwd=ROOT,
                          input=json.dumps(cases), capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)


def check_oracle(test, result, rows, names):
    pairs = set(combinations(names, 2))
    separated_by = [{(a, b) for a, b in pairs if row[a] != row[b]} for row in rows]
    expected = set.union(*separated_by)
    covered = set()
    for entry in result['witnesses']:
        gains = [len(diffs - covered) for diffs in separated_by]
        index = gains.index(max(gains))
        test.assertGreater(gains[index], 0)
        test.assertEqual(entry['index'], index)
        test.assertEqual(entry['inputs'], rows[index])
        test.assertEqual(entry['outcomes'], {k: bool(v) for k, v in rows[index].items()})
        covered |= separated_by[index]
    test.assertEqual(covered, expected)
    test.assertEqual(result['separated_pairs'], len(expected))
    test.assertEqual(result['total_pairs'], len(pairs))
    test.assertEqual(result['checked'], len(rows))
    test.assertEqual(result['status'], 'sample_coverage')
    groups = {}
    for name in names:
        signature = tuple(row[name] for row in rows)
        groups.setdefault(signature, []).append(name)
    test.assertEqual(result['unresolved_groups'], [g for g in groups.values() if len(g) > 1])


class Distinctions(unittest.TestCase):
    def test_all_ordered_three_candidate_three_row_tables(self):
        names = ['z', 'a', 'constructor']
        pack = load('budget.handoff.json')
        pack['inputs'] = dict.fromkeys(names, 'nat')
        pack['candidates'] = [
            dict(id=name, label=name, expr=['le', ['lit', 1], ['var', name]]) for name in names
        ]
        possible_rows = [dict(zip(names, values)) for values in product((0, 1), repeat=3)]
        tables = list(product(possible_rows, repeat=3))
        node = run_node([[pack, table, str(REPO)] for table in tables])
        self.assertEqual(len(node), 512)
        for table, other in zip(tables, node):
            rows = list(table)
            actual = distinguish(pack, rows, REPO)
            check_oracle(self, actual, rows, names)
            self.assertEqual(other, actual)

    def test_prefers_larger_split_and_preserves_group_order(self):
        names = ['d', 'c', 'b', 'a']
        pack = load('cache.handoff.json')
        pack['inputs'] = dict.fromkeys(names, 'nat')
        pack['candidates'] = [dict(id=n, label=n, expr=['le', ['lit', 1], ['var', n]]) for n in names]
        rows = [dict(zip(names, bits)) for bits in [(1,0,0,0), (1,0,1,0)]]
        for sample in [rows, rows[1:]]:
            result = distinguish(pack, sample, REPO)
            check_oracle(self, result, sample, names)
            self.assertEqual(run_node([[pack, sample, str(REPO)]])[0], result)
        self.assertEqual(distinguish(pack, rows, REPO)['witnesses'][0]['index'], 1)

    def test_boundaries_and_evidence_precedence(self):
        pack = load('cache.handoff.json')
        samples = load('cache.scenarios.json')
        complete = distinguish(pack, samples, REPO)
        self.assertEqual([w['index'] for w in complete['witnesses']], [1, 2])
        partial = distinguish(pack, samples[:2], REPO)
        self.assertEqual(partial['unresolved_groups'], [['fixed_strict','sliding_strict']])
        missing = {'status': 'need_input', 'fields': ['age','idle','ttl'], 'index': 2}
        pinned = load('headers.handoff.json')
        with tempfile.TemporaryDirectory() as temp:
            stale = {'status': 'review_evidence', 'files': list(pinned['files'])}
            rows = [(pack, samples[:2] + [{}], str(REPO), missing), (pinned, [{}], temp, stale),
                    (pack, [], str(REPO), 'invalid'), (pack, samples[:1] * 4097, str(REPO), 'invalid'),
                    (select(pack, 'fixed_strict', 'At the boundary.'), samples, str(REPO), 'invalid'),
                    (pack, samples + [{'age': -1}], str(REPO), 'invalid')]
            expected = []
            for doc, inputs, repo, answer in rows:
                expected.append(answer)
                if answer == 'invalid':
                    with self.assertRaises(ValueError):
                        distinguish(doc, inputs, repo)
                else:
                    self.assertEqual(distinguish(doc, inputs, repo), answer)
            self.assertEqual(run_node([row[:3] for row in rows]), expected)
        self.assertEqual(distinguish(pack, samples[:1] * 4096, REPO)['checked'], 4096)

    def test_one_evidence_read_per_file_per_invocation(self):
        pack = load('headers.handoff.json')
        neutral, different = load('scenarios.json')
        sample = [neutral] * 100 + [different]
        original = Path.open
        for operation in (witness, distinguish):
            with patch.object(Path, 'open', autospec=True, side_effect=original) as reads:
                operation(pack, sample, REPO)
                reads.assert_called_once_with((REPO / 'more_itertools/more.py').resolve(), 'rb')
                operation(pack, sample, REPO)
                self.assertEqual(reads.call_count, 2)

    def test_cli_parity_and_unchanged_handoff(self):
        pack_path = EX / 'cache.handoff.json'
        rows_path = EX / 'cache.scenarios.json'
        original = load(pack_path)
        before = deepcopy(original)
        expected = distinguish(original, load(rows_path), REPO)
        self.assertEqual(before, original)
        for cmd in [[sys.executable, 'handoff.py', 'distinguish', pack_path, rows_path, '--repo', REPO],
                    ['node', 'cli.mjs', 'distinguish', pack_path, rows_path, REPO]]:
            self.assertEqual(json.loads(subprocess.check_output(cmd, cwd=ROOT)), expected)


if __name__ == '__main__':
    unittest.main()
