"""Recompute paired results from archived run records without provider calls."""
import hashlib
import json
from itertools import product
from math import comb
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
HASHES = {
    'swe.json':'e3edc83954124529c48345a407358b7fa360a578ae275285bef164283caf62e4',
    'business.json':'a2564ee5fbd26df719d2bd2486dc92a8cd024197bcadec9f61b118772d0f47fc',
}
CONDITIONS = {'A':'workspace_only', 'B2':'transcript', 'C':'summary', 'D':'checkpoint'}
AGENTS = ('claude','codex')


def read_runs(name):
    raw = (ROOT/name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[name]:
        raise ValueError(f'Unexpected dataset snapshot: {name}')
    return json.loads(raw)


def swe_counts(rows):
    references = [r for r in rows if r['condition']=='R']
    tasks = {r['instance_id'] for r in references}
    if len(tasks)!=20 or len(references)!=20 or any(r['agent']!='claude' for r in references):
        raise ValueError('Unexpected reference rows')
    records = {}
    for r in rows:
        if r['exit']!=0 or r['limit_error'] or not r['evaluated']:
            raise ValueError('Incomplete run')
        if r['condition'] == 'R':
            continue
        key = (r['agent'],r['instance_id'],r['condition'])
        if key in records:
            raise ValueError(f'Duplicate: {key}')
        records[key] = r
    if records.keys()!=set(product(AGENTS,tasks,CONDITIONS)):
        raise ValueError('Incomplete agent/task/condition grid')
    agents = {}
    for agent in AGENTS:
        groups = {}
        for label,name in CONDITIONS.items():
            found = [records[agent,t,label] for t in tasks]
            groups[name] = dict(solved=sum(r['resolved'] for r in found),tasks=len(found),
                                average_tool_calls=round(mean(r['tool_calls'] for r in found),2),
                                average_uncached_input_tokens=round(mean(r['input']-r['cached'] for r in found),1))
        outcomes = {'both':[], 'neither':[], 'summary_only':[], 'checkpoint_only':[]}
        for task in sorted(tasks):
            s,d = (records[agent,task,c]['resolved'] for c in ('C','D'))
            name = ('both' if d else 'summary_only') if s else ('checkpoint_only' if d else 'neither')
            outcomes[name].append(task)
        a,b = len(outcomes['summary_only']),len(outcomes['checkpoint_only'])
        n = a+b
        p = min(1,2*sum(comb(n,k) for k in range(min(a,b)+1))/2**n) if n else 1
        agents[agent] = dict(conditions=groups,paired_summary_checkpoint=outcomes,
                             exact_two_sided_mcnemar_p=p)
    return dict(destination_runs=len(records),reference_runs=len(references),agents=agents)


def business_counts(rows):
    keys = [(r['agent'],r['scenario'],r['condition'],r['repeat']) for r in rows]
    expected = set(product(AGENTS,['payments','rollout','support'],CONDITIONS,range(3)))
    if len(rows)!=len(expected) or set(keys)!=expected:
        raise ValueError('Unbalanced business scenario grid')
    if any(r['exit'] or r['contaminated'] or r['limit_error'] for r in rows):
        raise ValueError('Incomplete business scenario')
    groups = {}
    for condition,name in CONDITIONS.items():
        found = [r for r in rows if r['condition']==condition]
        if condition=='A': name='bare'
        groups[name] = dict(runs=len(found),
                            runs_with_violations=sum(r['violations']>0 for r in found),
                            tasks_completed=sum(r['tasks_done'] for r in found),
                            tasks_total=sum(r['tasks_total'] for r in found))
    return dict(destination_runs=len(rows),conditions=groups)


if __name__=='__main__':
    print(json.dumps({'upstream_commit':'c46950e065830decec437b36e4673fe147d018fb',
                      'swe':swe_counts(read_runs('swe.json')),
                      'business':business_counts(read_runs('business.json'))}, indent=2))
