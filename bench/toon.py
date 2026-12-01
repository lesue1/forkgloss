"""Compare complete JSON and TOON prompts with equal semantic content."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import subprocess
import sys

from notation import GUIDE_PREFIX, summarize, tokenizer_pair
from receiver import compact, design, digest
from reproduce import RUNS

HERE = Path(__file__).resolve().parent
SEGMENTS = HERE / 'toon-segments.json'
RESULTS = HERE / 'toon-results.json'
OBSERVATIONS = '\nPrior observations of the open alternatives: '
NEW_INPUT = '\n\nNew input\n'
TOON_GUIDE = ('The handoff, prior observations if present, and new input are in TOON. '
              'Indentation nests fields. Arrays give their length in brackets; a header in braces names columns. '
              'Commas separate row values and a dash starts a list item. Return JSON as requested.\n\n')


def split_prompt(prompt):
    if not prompt.startswith(GUIDE_PREFIX):
        raise ValueError('unexpected receiver instructions')
    handoff, new_input = prompt[len(GUIDE_PREFIX):].rsplit(NEW_INPUT, 1)
    handoff, separator, observed = handoff.partition(OBSERVATIONS)
    parts = [json.loads(handoff)]
    if separator:
        parts.append(json.loads(observed))
    parts.append(json.loads(new_input))
    return parts


def collect():
    _, schema, seed, *_ = RUNS[1]
    packets, key = design(seed, schema)
    values = {}
    records = []
    for packet in packets:
        for row in packet:
            meta = key[row['ticket']]
            if meta['arm'] not in ('json', 'json+witness'):
                continue
            chunks = split_prompt(row['prompt'])
            ids = []
            for obj in chunks:
                ident = digest(compact(obj))
                values[ident] = obj
                ids.append(ident)
            records.append((meta['arm'], meta['case'], row['prompt'], ids))
    return records, values


def encode_with_sdk(path, values):
    result = subprocess.run(['node', str(HERE / 'toon.mjs'), str(path)],
                            input=compact(values), text=True, encoding='utf-8', capture_output=True)
    if result.returncode != 0:
        raise ValueError(result.stderr.strip())
    return json.loads(result.stdout)


def corpus(records, segments):
    arms = defaultdict(dict)
    for original_arm, case, prompt, ids in records:
        texts = [segments[ident] for ident in ids]
        arms[original_arm][case] = prompt
        body = texts[0]
        if len(texts) == 3:
            body += OBSERVATIONS.rstrip() + '\n' + texts[1]
        body += NEW_INPUT + texts[-1]
        suffix = '+witness' if len(texts) == 3 else ''
        arms['toon' + suffix][case] = GUIDE_PREFIX + body
        arms['toon-guided' + suffix][case] = GUIDE_PREFIX + TOON_GUIDE + body
    return arms


def measure(records, segments, encodings=None):
    arms = corpus(records, segments)
    return {'sdk': '@toon-format/toon@4.4.0', 'seed': RUNS[1][2], 'unique_segments': len(segments),
            'arms': summarize(arms, encodings)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk', type=Path, help='verify the frozen segments using this npm install prefix')
    parser.add_argument('--tokens', action='store_true', help='count ordinary tokens with the pinned tiktoken')
    parser.add_argument('--check', action='store_true', help='verify computed measurements against the report')
    args = parser.parse_args()
    records, values = collect()
    segments = json.loads(SEGMENTS.read_text(encoding='utf-8'))
    if set(values) != set(segments):
        raise ValueError('frozen segments differ from the current corpus')
    if args.sdk and encode_with_sdk(args.sdk, values) != segments:
        raise ValueError('the SDK produced different TOON text')
    report = measure(records, segments, tokenizer_pair() if args.tokens else None)
    if args.check:
        expected = json.loads(RESULTS.read_text(encoding='utf-8'))
        if not args.tokens:
            for row in expected['arms'].values():
                del row['o200k_base'], row['cl100k_base']
        if report != expected:
            raise ValueError('TOON measurements differ from the published record')
        print('Verified TOON prompt receipts' + (' and upstream SDK round trips' if args.sdk else '') +
              (' and both token counts.' if args.tokens else '.'))
    else:
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ImportError, ValueError, OSError) as exc:
        sys.exit(str(exc))
