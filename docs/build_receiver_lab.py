"""Build an offline browser for the two preregistered local receiver logs."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'bench'))
from local_receiver import FORMS, MODELS, RESPONSE_FORMAT, trials, validate_log
from local_score import fenced_answer
from receiver import design, parsed_response, read_lines
from reproduce import RUNS


def dataset():
    tasks = trials()
    _, schema, seed, *_ = RUNS[1]
    _, keys = design(seed, schema)
    answers = {meta['case']: meta['answer'] for meta in keys.values()}
    cases = {}
    for case, form, prompt in tasks:
        item = cases.setdefault(case, {'expected': answers[case], 'prompts': {}, 'replies': {}})
        item['prompts'][form] = prompt
    count = 0
    for model in MODELS:
        for constrained in (False, True):
            suffix = 'schema' if constrained else 'responses'
            records = read_lines(ROOT / 'bench' / f'{model}-{suffix}.jsonl')
            assigned = [t for t in tasks if not constrained or t[1] == 'prose']
            if len(validate_log(records, assigned, model, constrained)) != len(assigned):
                raise ValueError(f'{model}: incomplete {suffix} archive')
            for row in records:
                if 'transport_error' in row:
                    continue
                case = row['case']
                parsed = parsed_response(row['text'])
                if parsed == answers[case]:
                    status = 'correct'
                elif parsed is not None:
                    status = 'wrong'
                elif fenced_answer(row['text']) == answers[case]:
                    status = 'fenced'
                else:
                    status = 'invalid'
                form = 'prose-schema' if constrained else row['form']
                cases[case]['replies'].setdefault(model, {})[form] = {
                    'status': status, 'text': row['text'], 'stop': row['finish_reason'],
                    'input': row['prompt_tokens'], 'output': row['completion_tokens']}
                count += 1
    return {'models': {k: v[0] for k, v in MODELS.items()}, 'forms': [*FORMS, 'prose-schema'],
            'cases': cases, 'response_format': RESPONSE_FORMAT, 'count': count}


def main():
    template = (ROOT / 'docs/receiver.template').read_text(encoding='utf-8')
    archive = json.dumps(dataset(), sort_keys=True, ensure_ascii=True, separators=(',', ':')).replace('<', r'\u003c')
    page = template.replace('__ARCHIVE__', archive)
    (ROOT / 'receiver-lab.html').write_bytes(page.encode('utf-8'))


if __name__ == '__main__':
    main()
