"""Prepare counterbalanced receiver packets and score frozen responses offline."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import secrets
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from handoff import evaluate

FORMATS = ('prose', 'json', 'executable')
ARMS = tuple(style + suffix for suffix in ('', '+witness') for style in FORMATS)
PILOT_SCHEMA = 'receiver-trial/1'
SCHEMA = 'receiver-trial/2'
METRICS = ('input_tokens', 'output_tokens', 'latency_ms', 'cost_usd_micros')
GUIDE = ('You are resuming a coding task. The given repository evidence was verified when the handoff was made. '
         'Predict the judgment for the new input and the Boolean result for every applicable candidate, using its ID. '
         'An open decision is agree if every candidate returns the same result, otherwise ask. '
         'An explicit choice is selected; return only the chosen candidate in that case. '
         'Return one JSON object with keys status and outcomes. Use JSON booleans.')
LANGUAGE = ('Rules use prefix arrays. lit is a number, var reads a scalar, sum adds an array, count gives its length. '
            'add and mul perform arithmetic; le means less than or equal. All inputs here are nonnegative integers.')
SOURCE = {
    'batch': ('headers.handoff.json', {
        'per_batch': 'The sum of all sizes plus one header must be at most cap.',
        'per_item': 'The sum of all sizes plus a header for each record must be at most cap.'}),
    'cache': ('cache.v1.handoff.json', {
        'fixed_strict': 'An entry hits when age is strictly less than ttl.',
        'fixed_inclusive': 'An entry hits when age is at most ttl.',
        'sliding_strict': 'An entry hits when idle is strictly less than ttl.'}),
    'stagger': ('stagger/handoff.json', {
        'first_column': 'The numbered row exists if row is at most first_length.',
        'all_columns': 'The numbered row exists if row is at most longest_length.'}),
}


def compact(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'), sort_keys=True)


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def probe(family, mode, rng):
    """Construct a feasible maintenance input and its independent reference predictions."""
    n = rng.randint(3, 24)
    if family == 'batch':
        sizes = [rng.randint(1, 15) for _ in range(rng.randint(2, 5))]
        header = rng.randint(1, 6)
        lower, upper = sum(sizes) + header, sum(sizes) + header * len(sizes)
        cap = [upper + n, rng.randrange(lower, upper), lower - 1, lower][mode]
        return {'cap': cap, 'sizes': sizes, 'header': header}, {'per_batch': lower <= cap, 'per_item': upper <= cap}
    if family == 'cache':
        ttl = n
        age, idle = [(ttl - 1, ttl - 2), (ttl + 2, ttl - 1), (ttl, ttl), (ttl + 1, ttl)][mode]
        return {'ttl': ttl, 'age': age, 'idle': idle}, {
            'fixed_strict': age < ttl, 'fixed_inclusive': age <= ttl, 'sliding_strict': idle < ttl}
    first, longest = n, n + rng.randint(2, 6)
    row = [first, rng.randint(first + 1, longest), longest + 1, first + 1][mode]
    return {'row': row, 'first_length': first, 'longest_length': longest}, {
        'first_column': row <= first, 'all_columns': row <= longest}


def answer(values, chosen):
    if chosen is not None:
        return {'status': 'selected', 'outcomes': {chosen: values[chosen]}}
    return {'status': 'agree' if len(set(values.values())) == 1 else 'ask', 'outcomes': values}


def handoff_text(pack, descriptions, style):
    intro = f"Goal: {pack['goal']}\nOriginal excerpt: {pack['quote']}\nQuestion: {pack['question']}"
    choice = pack['selection']
    state = 'Open.' if choice is None else f"Chosen: {choice['id']}. Clarification: {choice['statement']}"
    if style == 'prose':
        rules = '\n'.join(f"{c['id']} — {descriptions[c['id']]}" for c in pack['candidates'])
        return f"{intro}\nDecision: {state}\n{rules}"
    # The descriptive JSON arm preserves the same rules as prose. The replay arm also supplies executable rules.
    data = {'goal': pack['goal'], 'quote': pack['quote'], 'question': pack['question'],
            'selection': choice, 'rules': descriptions}
    if style == 'json':
        return compact(data)
    data['expressions'] = {c['id']: c['expr'] for c in pack['candidates']}
    return LANGUAGE + '\n' + compact(data)


def conditions(family, schema):
    if schema == PILOT_SCHEMA:
        return [(i, 'random' if i >= 2 else 'open') for i in range(4)]
    all_false = 3 if family == 'cache' else 2
    boundary = 2 if family == 'cache' else 3
    return [(0, 'open'), (all_false, 'open'), (1, 'open'), (boundary, 'open'),
            (1, 'true'), (boundary, 'false')]


def design(seed, schema=SCHEMA):
    if schema not in (SCHEMA, PILOT_SCHEMA):
        raise ValueError('unsupported trial version')
    rng = random.Random(seed)
    packets = [[] for _ in ARMS]
    key = {}
    families = list(SOURCE)
    shifts = list(range(len(ARMS)))
    rng.shuffle(shifts)
    for family_idx, family in enumerate(families):
        filename, descriptions = SOURCE[family]
        base = json.loads((ROOT / 'examples' / filename).read_text(encoding='utf-8'))
        plan = conditions(family, schema)
        offsets = list(range(len(plan)))
        if schema == SCHEMA:
            rng.shuffle(offsets)
        for index, (mode, selection) in enumerate(plan):
            values, outcomes = probe(family, mode, rng)
            choice = None
            if selection == 'random':
                choice = rng.choice(list(descriptions))
            elif selection != 'open':
                choice = rng.choice([key for key, value in outcomes.items() if value == (selection == 'true')])
            chosen = {'id': choice, 'statement': 'Use the ' + choice + ' interpretation.'} if choice else None
            pack = {**base, 'selection': chosen}
            case_id = f'{family}-{index}'
            # Observations are historical, distinct from the continuation, and never include its answer.
            observed = []
            for old_mode in (0, 1):
                while True:
                    old_values, old_outcomes = probe(family, old_mode, rng)
                    if old_values != values and all(old_values != x['input'] for x in observed):
                        break
                observed.append({'input': old_values, 'outcomes': old_outcomes})
            target = answer(outcomes, choice)
            actual = evaluate(pack, values, ROOT / 'examples/repo')
            if target != {field: actual[field] for field in target}:
                raise ValueError('independent reference and interpreter disagree')
            for session_idx, shift in enumerate(shifts):
                arm = ARMS[(shift + family_idx * len(plan) + offsets[index]) % len(ARMS)]
                text = handoff_text(pack, descriptions, arm.split('+')[0])
                if arm.endswith('+witness'):
                    text += '\nPrior observations of the open alternatives: ' + compact(observed)
                prompt = f'{GUIDE}\n\nHandoff\n{text}\n\nNew input\n{compact(values)}'
                ticket = f'{rng.getrandbits(96):024x}'
                if ticket in key:
                    raise ValueError('ticket collision')
                packets[session_idx].append({'ticket': ticket, 'prompt': prompt})
                key[ticket] = {'case': case_id, 'arm': arm, 'session': session_idx + 1, 'answer': target,
                               'prompt_sha256': digest(prompt), 'prompt_bytes': len(prompt.encode('utf-8'))}
    for session in packets:
        rng.shuffle(session)
    return packets, key


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate JSON member')
    return result


def read_lines(path):
    with Path(path).open(encoding='utf-8-sig') as stream:
        rows = []
        for number, line in enumerate(stream, 1):
            if line.strip():
                try:
                    rows.append(json.loads(line, object_pairs_hook=unique_object))
                except ValueError as exc:
                    raise ValueError(f'{path}, line {number}: {exc}') from exc
        return rows


def jsonlines(rows):
    return ''.join(compact(row) + '\n' for row in rows)


def prepare(directory, seed, schema=SCHEMA):
    out = Path(directory)
    if out.exists():
        raise ValueError('choose a new output directory')
    out.parent.mkdir(parents=True, exist_ok=True)
    packets, key = design(seed, schema)
    temp = Path(tempfile.mkdtemp(prefix='.receiver-', dir=out.parent))
    try:
        for num, rows in enumerate(packets, 1):
            (temp / f'receiver-{num}.jsonl').write_bytes(jsonlines(rows).encode())
        (temp / 'organizer.json').write_bytes((compact({'schema': schema, 'seed': seed, 'tickets': key})+'\n').encode())
        temp.rename(out)
    finally:
        if temp.exists():
            shutil.rmtree(temp)


def parsed_response(raw):
    try:
        obj = json.loads(raw, object_pairs_hook=unique_object)
        if type(obj) is dict and set(obj) == {'status', 'outcomes'} and obj['status'] in ('ask','agree','selected'):
            if type(obj['outcomes']) is dict and all(type(v) is bool for v in obj['outcomes'].values()):
                return obj
    except (ValueError, TypeError, RecursionError):
        pass
    return None


def score(key, rows, sessions, schema=SCHEMA):
    assigned = {k: v for k,v in key.items() if v['session'] in sessions}
    received = {}
    for row in rows:
        if type(row) is not dict or set(row) not in ({'ticket','attempts'}, {'ticket','attempts','metrics'}):
            raise ValueError('response records require ticket and attempts')
        ticket, attempts = row['ticket'], row['attempts']
        if type(ticket) is not str or ticket not in assigned or ticket in received:
            raise ValueError('duplicate or unassigned ticket')
        if type(attempts) is not list or not all(isinstance(x, str) for x in attempts):
            raise ValueError('attempts must be an ordered array of raw response strings')
        metrics = row.get('metrics', [{} for _ in attempts])
        if type(metrics) is not list or len(metrics) != len(attempts):
            raise ValueError('metrics must have one entry per attempt')
        for measured in metrics:
            if type(measured) is not dict or not set(measured).issubset(METRICS):
                raise ValueError('unknown attempt metric')
            if any(v is not None and (type(v) is not int or v < 0) for v in measured.values()):
                raise ValueError('metrics must be nonnegative integers or null')
        received[ticket] = attempts, metrics
    counts = {arm: Counter(dict(assigned=0,answered=0,missing=0,invalid_first=0,first_correct=0,
                                final_correct=0,attempts=0,retries=0,assigned_prompt_bytes=0,
                                prompt_bytes_if_resent=0,output_bytes=0)) for arm in ARMS}
    measured_totals = {arm: {m: [] for m in METRICS} for arm in ARMS}
    details = []
    for ticket, item in assigned.items():
        stats = counts[item['arm']]
        tries, metrics = received.get(ticket, ([], []))
        for measured in metrics:
            for metric in METRICS:
                measured_totals[item['arm']][metric].append(measured.get(metric))
        stats.update(assigned=1, assigned_prompt_bytes=item['prompt_bytes'], attempts=len(tries),
                     prompt_bytes_if_resent=item['prompt_bytes']*len(tries),
                     retries=max(0,len(tries)-1), output_bytes=sum(len(t.encode()) for t in tries))
        status = 'missing'
        first = last = False
        if tries:
            start, end = parsed_response(tries[0]), parsed_response(tries[-1])
            first, last = start == item['answer'], end == item['answer']
            stats.update(answered=1, invalid_first=int(start is None), first_correct=int(first), final_correct=int(last))
            status = 'correct' if last else ('invalid' if end is None else 'wrong')
        else:
            stats['missing'] += 1
        details.append({'case':item['case'],'session':item['session'],'arm':item['arm'],'ticket':ticket,
                        'first_correct':first,'final':status})
    for arm, totals in measured_totals.items():
        for metric, entries in totals.items():
            counts[arm][metric] = sum(entries) if entries and None not in entries else None
    return {'schema':schema, 'arms':counts, 'tickets':details}


def get_key(path):
    organizer = json.loads(Path(path).read_text(encoding='utf-8-sig'), object_pairs_hook=unique_object)
    if organizer['schema'] not in (SCHEMA, PILOT_SCHEMA) or type(organizer['seed']) is not int:
        raise ValueError('invalid organizer file')
    _, expected = design(organizer['seed'], organizer['schema'])
    if compact(organizer['tickets']) != compact(expected):
        raise ValueError('organizer key differs from the reproducible design')
    return organizer['schema'], expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    start = sub.add_parser('prepare')
    start.add_argument('directory')
    start.add_argument('--seed',type=int)
    start.add_argument('--version', choices=(SCHEMA, PILOT_SCHEMA), default=SCHEMA)
    finish = sub.add_parser('score')
    finish.add_argument('organizer')
    finish.add_argument('responses')
    finish.add_argument('--session', choices=range(1, len(ARMS) + 1), action='append', type=int)
    args = parser.parse_args()
    if args.command == 'prepare':
        prepare(args.directory, args.seed if args.seed is not None else secrets.randbits(64), args.version)
    else:
        schema, key = get_key(args.organizer)
        result = score(key, read_lines(args.responses), set(args.session or range(1, len(ARMS) + 1)), schema)
        print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError) as exc:
        sys.exit(str(exc))
