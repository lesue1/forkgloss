"""Independent expected answers and Python/JavaScript differential checks."""
import argparse
import copy
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from handoff import MAX, evaluate, select

EX = ROOT / 'examples'
REPO = EX / 'repo'
header = json.loads((EX / 'headers.handoff.json').read_text(encoding='utf-8'))
budget = json.loads((EX / 'budget.handoff.json').read_text(encoding='utf-8'))


def open_answer(pack, outcomes):
    if len(set(outcomes.values())) == 1:
        return dict(status='agree', value=next(iter(outcomes.values())), outcomes=outcomes)
    return dict(status='ask', question=pack['question'], outcomes=outcomes)


def fixtures(other_repo):
    items = []
    def add(group, pack, inp, expected, repo=REPO):
        items.append((group, dict(pack=pack, input=inp, repo=str(repo)), expected))
    for count in (1, 2, 3):
        for sizes in itertools.product((0, 2, 4), repeat=count):
            for h, cap in itertools.product((0, 1, 2), range(0, 11, 2)):
                x = dict(header=h, cap=cap, sizes=list(sizes))
                expect = {'per_batch': sum(sizes) + h <= cap,
                          'per_item': sum(size + h for size in sizes) <= cap}
                add('headers', header, x, open_answer(header, expect))
    for people, fare in itertools.product((1, 2, 3, 5), (0, 150, 300, 400, 600, 601)):
        x = dict(travelers=people, fare=fare, budget=600)
        expect = {'per_order': people * fare <= 600, 'per_person': fare <= 600}
        add('budget', budget, x, open_answer(budget, expect))
    x = dict(header=2, cap=10, sizes=[4, 4])
    inp = dict(travelers=2, fare=400, budget=600)
    for choice in ('per_batch', 'per_item'):
        resolved = select(header, choice, 'The rule is ' + choice)
        add('selection', resolved, x, dict(status='selected', value=(choice=='per_batch'),
                                           outcomes={choice:choice=='per_batch'}))
    add('evidence', header, x, dict(status='review_evidence', files=list(header['files'])), other_repo)
    add('missing', header, {'sizes':[4]}, dict(status='need_input', fields=['cap','header']))
    for bad in [dict(x, cap=-1), dict(x, cap=True), dict(x, header=2.5), dict(x, sizes=[]),
                dict(x, sizes=[False]), dict(x, sizes='4'), dict(x, sizes=[MAX,1]),
                dict(x, sizes=[0,0], header=MAX), dict(x, unexpected=True)]:
        add('invalid', header, bad, dict(status='invalid'))
    add('invalid', budget, dict(inp, travelers=0), dict(status='invalid'))
    for field, val in [('version','future'),('question',''),('selection',{'id':'absent','statement':'x'}),
                       ('files',{'../outside':'0'*64}),('files',{'a':'bad'})]:
        add('invalid', dict(header, **{field:val}), x, dict(status='invalid'))
    for expr in [['var','header'],['le',['var','sizes'],['lit',1]],
                 ['shell','x'],['le',['var','unknown'],['lit',3]],['lit',-1]]:
        bad = copy.deepcopy(header)
        bad['candidates'][0]['expr'] = expr
        add('invalid', bad, x, dict(status='invalid'))
    bad = copy.deepcopy(header)
    bad['candidates'][1]['id'] = bad['candidates'][0]['id']
    add('invalid', bad, x, dict(status='invalid'))
    return items


def run():
    with tempfile.TemporaryDirectory() as temp:
        other_repo = Path(temp)
        file = other_repo / next(iter(header['files']))
        file.parent.mkdir(parents=True)
        file.write_text('Changed source file.', encoding='utf-8')
        items = fixtures(other_repo)
        rows = [item[1] for item in items]
        result = subprocess.run(['node', str(ROOT/'tests/other-runtime.mjs')],
                                input=json.dumps(rows), text=True, capture_output=True, check=True)
        js = json.loads(result.stdout)
        if len(js) != len(items):
            raise AssertionError('Wrong JS result count')
        counts = {}
        verdicts = {}
        for (group, row, expected), second in zip(items, js):
            try:
                first = evaluate(row['pack'], row['input'], row['repo'])
            except ValueError:
                first = dict(status='invalid')
            if first != expected or second != expected:
                raise AssertionError((group,row['input'],expected,first,second))
            counts[group] = counts.get(group, 0) + 1
            verdicts[expected['status']] = verdicts.get(expected['status'], 0) + 1
    return {'inputs':len(items),'python_matches_oracle':len(items),'javascript_matches_oracle':len(items),
            'groups':counts,'outcomes':verdicts}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(run(), indent=2))
