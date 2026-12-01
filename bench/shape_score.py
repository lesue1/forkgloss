"""Rescore the paired prose-only decoding follow-up for both local receivers."""
import hashlib
import json
from pathlib import Path

from local_receiver import MODELS, RESPONSE_FORMAT, trials, validate_log
from receiver import compact, design, digest, parsed_response, read_lines
from reproduce import RUNS

HERE = Path(__file__).resolve().parent


def condition(rows, answers):
    correct = set()
    counts = dict(answered=0, valid=0, exact=0, exact_candidate_ids=0, truncated=0,
                  prompt_tokens=0, completion_tokens=0, cached_tokens=0, transport_errors=0)
    for row in rows:
        if 'transport_error' in row:
            counts['transport_errors'] += 1
            continue
        case = row['case']
        answer = answers[case]
        parsed = parsed_response(row['text'])
        counts['answered'] += 1
        counts['truncated'] += int(row['finish_reason'] == 'length')
        for key in ('prompt_tokens','completion_tokens','cached_tokens'):
            counts[key] += row[key]
        if parsed is None:
            continue
        counts['valid'] += 1
        counts['exact_candidate_ids'] += int(parsed['outcomes'].keys() == answer['outcomes'].keys())
        if parsed == answer:
            counts['exact'] += 1
            correct.add(case)
    return counts, correct


def report():
    tasks = [t for t in trials() if t[1] == 'prose']
    _, schema, seed, *_ = RUNS[1]
    _, key = design(seed, schema)
    answers = {v['case']:v['answer'] for v in key.values()}
    results = {'response_format_sha256': digest(compact(RESPONSE_FORMAT)), 'models': {}}
    for model in MODELS:
        baseline_path = HERE / f'{model}-responses.jsonl'
        followup_path = HERE / f'{model}-schema.jsonl'
        baseline = [row for row in read_lines(baseline_path) if row['form'] == 'prose']
        followup = read_lines(followup_path)
        old = validate_log(baseline, tasks, model)
        new = validate_log(followup, tasks, model, constrained=True)
        if old != new or len(new) != len(tasks):
            raise ValueError(f'{model}: incomplete matched study')
        order = [(case, form) for case, form, _ in tasks]
        for rows in (baseline, followup):
            if [(r['case'],r['form']) for r in rows if 'transport_error' not in r] != order:
                raise ValueError(f'{model}: unexpected completion order')
        a, old_correct = condition(baseline, answers)
        b, new_correct = condition(followup, answers)
        results['models'][model] = {
            'free': a, 'constrained': b, 'gained': sorted(new_correct-old_correct),
            'regressed': sorted(old_correct-new_correct),
            'raw_sha256': hashlib.sha256(followup_path.read_bytes()).hexdigest()}
    return results


if __name__ == '__main__':
    print(json.dumps(report(),indent=2))
