"""Verify reciprocal note transfers and compare every receiver against its no-note control."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from local_transfer import CASES, FIELDS, FORMS, HERE, MODELS, SOURCES, options, reader_prompt, source_text, writer_prompt
from receiver import digest, read_lines, unique_object

WORDS = re.compile(r'\w+',re.UNICODE)


def note_stats(raw, form):
    valid = None
    content = raw
    if form=='json':
        try:
            decoded = json.loads(raw,object_pairs_hook=unique_object)
        except ValueError:
            decoded = None
        valid = (isinstance(decoded,dict) and set(decoded)==set(FIELDS) and
                 all(isinstance(x,str) for x in decoded.values()))
        if valid:
            content = ' '.join(decoded[key] for key in FIELDS)
    count = len(WORDS.findall(content))
    return {'words':count,'within_budget':count<=55,'valid_four_field_json':valid}


def choice(raw):
    try:
        value = json.loads(raw)
    except (TypeError,ValueError):
        return None
    return value if type(value) is str and value in ('A','B','C') else None


def score(path, source_dir=None):
    rows = read_lines(path)
    cases = {c['issue']:c for c in json.loads(CASES.read_text(encoding='utf-8'))}
    sources = {}
    if source_dir:
        sources = {m['issue']:source_text(source_dir,m) for m in json.loads(SOURCES.read_text(encoding='utf-8'))}
    notes = {}
    answers = {}
    writer_metrics = {m:{f:Counter(dict(written=0,within_budget=0,words=0,truncated=0,
                                         input_tokens=0,output_tokens=0,latency_ms=0)) for f in FORMS} for m in MODELS}
    reader_metrics = {m:{f:Counter(dict(answered=0,valid=0,correct=0,truncated=0,input_tokens=0,
                                         output_tokens=0,latency_ms=0)) for f in ('no_note',*FORMS)} for m in MODELS}
    for model in MODELS:
        writer_metrics[model]['json']['valid_four_field_json'] = 0
    expected_order = ([('writer',m,i,f) for m in MODELS for i in cases for f in FORMS] +
                      [('reader',m,i,f) for m in MODELS for i in cases for f in ('no_note',*FORMS)])
    if [(r['stage'],r['model'],r['issue'],r['form']) for r in rows] != expected_order:
        raise ValueError('missing, duplicated or out-of-sequence trial')
    for row in rows:
        issue,model,form = row['issue'],row['model'],row['form']
        case = cases[issue]
        if row['stage']=='writer':
            if sources and row['prompt_sha256'] != digest(writer_prompt(case['sender_instruction'],sources[issue],form)):
                raise ValueError('writer prompt differs from frozen source')
            if 'text' in row:
                if digest(row['text'])!=row['note_sha256']:
                    raise ValueError('writer note digest mismatch')
                meta = note_stats(row['text'],form)
            else:
                if row.get('withheld')!='upstream quotation' or not re.fullmatch(r'[a-f0-9]{64}',row['note_sha256']):
                    raise ValueError('missing writer note without a disclosure')
                meta = row['note_metrics']
            notes[model,issue,form] = row
            tally = writer_metrics[model][form]
            tally.update(written=1,words=meta['words'],within_budget=int(meta['within_budget']))
            if form=='json':
                tally['valid_four_field_json'] += int(meta['valid_four_field_json'])
        else:
            from_model = next(m for m in MODELS if m!=model)
            writer_row = None if form=='no_note' else notes[from_model,issue,form]
            if row['writer'] != (None if writer_row is None else from_model):
                raise ValueError('reader received from unexpected sender')
            if row['note_sha256'] != (None if writer_row is None else writer_row['note_sha256']):
                raise ValueError('transferred note differs from writer output')
            if writer_row is None or 'text' in writer_row:
                text = reader_prompt(case,None if writer_row is None else writer_row['text'])
                if row['prompt_sha256'] != digest(text):
                    raise ValueError('receiver prompt differs from its prescribed note and probe')
            target = 'ABC'[options(case).index(case['key'])]
            prediction = choice(row['text'])
            correct = prediction == target
            answers[model,issue,form] = correct
            tally = reader_metrics[model][form]
            tally.update(answered=1,valid=int(prediction is not None),correct=int(correct))
        tally.update(input_tokens=row['usage']['prompt_tokens'],output_tokens=row['usage']['completion_tokens'],
                     latency_ms=row['latency_ms'],truncated=int(row['stop']=='length'))
    for model in MODELS:
        for form in FORMS:
            tally = reader_metrics[model][form]
            tally['gained_vs_no_note'] = sum(answers[model,i,form] and not answers[model,i,'no_note'] for i in cases)
            tally['lost_vs_no_note'] = sum(answers[model,i,'no_note'] and not answers[model,i,form] for i in cases)
    return {'writers':writer_metrics,'receivers':reader_metrics,'strict_correct_by_issue':{
        str(i):{m:{f:answers[m,i,f] for f in ('no_note',*FORMS)} for m in MODELS} for i in cases},
        'withheld_writer_texts':sum('text' not in r for r in notes.values()),
        'log_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path,nargs='?',default=HERE/'local-responses.jsonl')
    parser.add_argument('--sources',type=Path,help='verify writer prompt hashes against the frozen original threads')
    args=parser.parse_args()
    print(json.dumps(score(args.log,args.sources),indent=2))
