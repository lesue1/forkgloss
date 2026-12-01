"""Compare two executable notations inside the frozen, balanced receiver prompts."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

from infix import format_predicate, parse_predicate
from receiver import GUIDE, LANGUAGE, ROOT, SOURCE, compact, design
from reproduce import RUNS

GUIDE_PREFIX = GUIDE + '\n\nHandoff\n'
INFIX_GUIDE = ('Rules use arithmetic with +, *, and <=. Multiplication binds before addition; parentheses group terms. '
               'sum(name) adds an array and count(name) gives its length. Names read inputs. '
               'All inputs here are nonnegative integers.')
RESULTS = Path(__file__).with_name('notation-results.json')
TOKENIZER_VERSION = '0.12.0'


def project(prompt, types):
    prefix = GUIDE_PREFIX + LANGUAGE + '\n'
    if not prompt.startswith(prefix):
        raise ValueError('unexpected executable prompt')
    data, end = json.JSONDecoder().raw_decode(prompt[len(prefix):])
    tail = prompt[len(prefix) + end:]
    data['expressions'] = {cid: format_predicate(tree, types) for cid, tree in data['expressions'].items()}
    transformed = GUIDE_PREFIX + INFIX_GUIDE + '\n' + compact(data) + tail

    # Re-read the emitted prompt so that escaping and unrelated field changes are checked too.
    header = GUIDE_PREFIX + INFIX_GUIDE + '\n'
    restored, end = json.JSONDecoder().raw_decode(transformed[len(header):])
    restored['expressions'] = {cid: parse_predicate(text, types) for cid, text in restored['expressions'].items()}
    if prefix + compact(restored) + transformed[len(header) + end:] != prompt:
        raise ValueError('prompt did not round-trip exactly')
    return transformed


def tokenizer_pair():
    from importlib.metadata import version
    import tiktoken
    if version('tiktoken') != TOKENIZER_VERSION:
        raise ValueError('install tiktoken==' + TOKENIZER_VERSION + ' to verify the published counts')
    return {name: tiktoken.get_encoding(name) for name in ('cl100k_base', 'o200k_base')}


def corpus():
    _, version, seed, *_ = RUNS[1]
    packets, key = design(seed, version)
    types = {}
    for family, (filename, _) in SOURCE.items():
        path = ROOT / 'examples' / filename
        types[family] = json.loads(path.read_text(encoding='utf-8'))['inputs']
    arms = defaultdict(dict)
    roundtrips = 0
    for packet in packets:
        for row in packet:
            ticket, prompt = row['ticket'], row['prompt']
            case = key[ticket]['case']
            arm = key[ticket]['arm']
            arms[arm][case] = prompt
            if arm.startswith('executable'):
                projected = project(prompt, types[case.rsplit('-', 1)[0]])
                arms[arm.replace('executable', 'infix')][case] = projected
                roundtrips += 1

    return arms, roundtrips


def measure(encodings=None):
    arms, roundtrips = corpus()
    _, version, seed, *_ = RUNS[1]
    return {'schema': version, 'seed': seed, 'exact_prompt_roundtrips': roundtrips,
            'arms': summarize(arms, encodings)}


def summarize(arms, encodings=None):
    rows = {}
    for arm, prompts in sorted(arms.items()):
        # Hash a sorted case-to-prompt map, including JSON framing. Size and token
        # columns instead measure the complete strings given to independent receivers.
        row = {'cases': len(prompts), 'prompt_set_sha256': hashlib.sha256(compact(prompts).encode()).hexdigest(),
               'utf8_bytes': sum(len(p.encode()) for p in prompts.values())}
        for name, encoding in (encodings or {}).items():
            row[name] = sum(len(encoding.encode_ordinary(p)) for p in prompts.values())
        rows[arm] = row
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tokens', action='store_true', help='measure ordinary text tokens with the optional pinned tokenizer')
    parser.add_argument('--check', action='store_true', help='compare every computed field with the published record')
    args = parser.parse_args()
    result = measure(tokenizer_pair() if args.tokens else None)
    if args.check:
        expected = json.loads(RESULTS.read_text(encoding='utf-8'))
        if not args.tokens:
            for row in expected['arms'].values():
                del row['cl100k_base'], row['o200k_base']
        if result != expected:
            raise ValueError('notation measurements differ from the published record')
        print('Verified the notation report' + (' including both tokenizers.' if args.tokens else ' (offline bytes and prompt receipts).'))
    else:
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ImportError, ValueError, OSError) as exc:
        sys.exit(str(exc))
