"""Rescore every recorded request in the paired local receiver trial."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

from local_receiver import FORMS, MODELS, trials, validate_log
from receiver import design, parsed_response, read_lines
from reproduce import RUNS

HERE = Path(__file__).resolve().parent
FENCE = re.compile(r'```(?:json)?[ \t]*\r?\n(.*?)\r?\n```', re.DOTALL | re.IGNORECASE)


def fenced_answer(text):
    fenced = FENCE.fullmatch(text.strip())
    return parsed_response(fenced.group(1)) if fenced else parsed_response(text)


def summarize(path, model_id):
    tasks = trials()
    records = read_lines(path)
    complete = validate_log(records, tasks, model_id)
    _, schema, seed, *_ = RUNS[1]
    _, key = design(seed, schema)
    answers = {}
    for item in key.values():
        case, answer = item['case'], item['answer']
        if answers.setdefault(case, answer) != answer:
            raise ValueError('expected answers vary by representation')
    by_form = {form: Counter(dict(assigned=0, answered=0, missing=0, strict_correct=0,
                                  invalid=0, valid_wrong=0, wrong_agreement_on_ask=0, truncated=0,
                                  transport_errors=0, correct_with_fence_unwrapped=0,
                                  prompt_tokens=0, completion_tokens=0, cached_tokens=0, latency_ms=0))
               for form in FORMS}
    families = defaultdict(dict)
    correct_by_case = defaultdict(set)
    for case, form, _ in tasks:
        by_form[form]['assigned'] += 1
        by_form[form]['missing'] += int((case, form) not in complete)
        family = case.rsplit('-', 1)[0]
        families[family][form] = {'answered': 0, 'strict_correct': 0}
    for row in records:
        case, form = row['case'], row['form']
        totals = by_form[form]
        if 'transport_error' in row:
            totals['transport_errors'] += 1
            continue
        parsed = parsed_response(row['text'])
        answer = answers[case]
        exact = parsed == answer
        totals['answered'] += 1
        totals['strict_correct'] += int(exact)
        totals['invalid'] += int(parsed is None)
        totals['valid_wrong'] += int(parsed is not None and not exact)
        totals['wrong_agreement_on_ask'] += int(answer['status'] == 'ask' and parsed is not None and parsed['status'] == 'agree')
        totals['truncated'] += int(row['finish_reason'] == 'length')
        totals['correct_with_fence_unwrapped'] += int(fenced_answer(row['text']) == answer)
        for field in ('prompt_tokens', 'completion_tokens', 'cached_tokens', 'latency_ms'):
            totals[field] += row[field]
        family_stats = families[case.rsplit('-', 1)[0]][form]
        family_stats['answered'] += 1
        family_stats['strict_correct'] += int(exact)
        if exact:
            correct_by_case[case].add(form)
    paired = {}
    for form in FORMS:
        matched = [case for case in answers if (case, 'prose') in complete and (case, form) in complete]
        paired[form] = {
            'matched_cases': len(matched),
            'both_correct': sum({'prose', form} <= correct_by_case[c] for c in matched),
            'only_prose_correct': sum('prose' in correct_by_case[c] and form not in correct_by_case[c] for c in matched),
            'only_form_correct': sum(form in correct_by_case[c] and 'prose' not in correct_by_case[c] for c in matched)}
    return {'model': MODELS[model_id][0], 'model_sha256': MODELS[model_id][1],
            'runtime_build': 12898, 'schema': schema, 'seed': seed,
            'raw_log_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'forms': by_form, 'families': dict(sorted(families.items())), 'paired_with_prose': paired}


if __name__ == '__main__':
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument('--receiver', choices=MODELS)
    command.add_argument('log', type=Path, nargs='?')
    args = command.parse_args()
    if args.log and not args.receiver:
        command.error('select --receiver for a custom log')
    if args.receiver:
        result = summarize(args.log or HERE / f'{args.receiver}-responses.jsonl', args.receiver)
    else:
        result = {model: summarize(HERE / f'{model}-responses.jsonl', model) for model in MODELS}
    print(json.dumps(result, indent=2))
