"""Compare three offline ways to forward inputs from the constructed cache fixture."""
from itertools import combinations
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from handoff import distinguish, evaluate, witness


def wire_size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))


def measure():
    def load(path):
        return json.loads((ROOT / 'examples' / path).read_text(encoding='utf-8'))

    pack = load('cache.handoff.json')
    sample = load('cache.scenarios.json')
    first = witness(pack, sample, ROOT)
    report = distinguish(pack, sample, ROOT)
    strategies = {
        'all_observations': sample,
        'first_disagreement': [first['inputs']],
        'pair_coverage': [item['inputs'] for item in report['witnesses']],
    }
    pairs = list(combinations([c['id'] for c in pack['candidates']], 2))
    scores = {}
    for strategy, inputs in strategies.items():
        results = [evaluate(pack, row, ROOT)['outcomes'] for row in inputs]
        separated = sum(any(row[a] != row[b] for row in results) for a, b in pairs)
        scores[strategy] = {'sent_inputs': len(inputs), 'separated_pairs': separated,
                            'input_json_bytes': wire_size(inputs),
                            'handoff_plus_input_bytes': wire_size(pack) + wire_size(inputs)}
    return {'fixture': 'authored cache expiry example', 'available_inputs': len(sample),
            'total_pairs': len(pairs), 'shared_handoff_json_bytes': wire_size(pack), 'strategies': scores}


if __name__ == '__main__':
    print(json.dumps(measure(), indent=2))
