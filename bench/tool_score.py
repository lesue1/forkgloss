"""Rescore the small tool-routing study against the actual vendored iterators."""
import argparse
from collections import Counter
from itertools import islice
import hashlib
import json
from pathlib import Path
import sys

from local_receiver import MODELS
from handoff import evaluate
from receiver import compact, digest, parsed_response, read_lines
from tool_replay import CASES, HANDOFF, REPO, inputs, prompt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
from more_itertools import padded


def reference(values):
    cells = range(values['source_length'])
    width = values['width']
    minimum = list(padded(cells, n=width))
    exact = list(islice(padded(cells,n=width),width))
    outcomes = {'minimum_width':len(minimum) > width,'exact_width':len(exact) > width}
    return {'status':'agree' if len(set(outcomes.values())) == 1 else 'ask','outcomes':outcomes}


def judgment(result):
    return {k: result.get(k) for k in ('status','outcomes')}


def score(path=HERE/'tool-responses.jsonl'):
    pack = json.loads(HANDOFF.read_text(encoding='utf-8'))
    rows = read_lines(path)
    manifest = rows[0]
    if (manifest['kind'] != 'manifest' or manifest['pack_sha256'] != digest(compact(pack)) or
            compact(manifest['models']) != compact(MODELS) or manifest['tool']['function']['name'] != 'evaluate_handoff'):
        raise ValueError('study manifest differs')
    known = {(model,i,offered) for model in MODELS for i in range(len(CASES)) for offered in (False,True)}
    controls = set()
    counts = {model:{arm:Counter(dict(requested=0,completed=0,request_errors=0,calls_generated=0,
                                      requests_with_calls=0,rejected_calls=0,mcp_errors=0,mcp_results=0,
                                      matching_tool_inputs=0,matching_tool_judgments=0,verified_tool_exact=0,
                                      direct_valid=0,direct_exact=0,relayed_exact=0,input_tokens=0,
                                      output_tokens=0,truncated=0)) for arm in ('text','tool_offered')} for model in MODELS}
    for row in rows[1:]:
        idx = row['case']
        if type(idx) is not int or not 0 <= idx < len(CASES):
            raise ValueError('unexpected study case')
        values = inputs(idx)
        expected = reference(values)
        if row['kind'] == 'control':
            if idx in controls or judgment(row['result']) != expected:
                raise ValueError('MCP control disagreed with actual iterators')
            controls.add(idx)
            continue
        model, offered = row['receiver'], row['offered']
        ticket = (model,idx,offered)
        if row['kind'] != 'model' or type(offered) is not bool or ticket not in known or row['prompt_sha256'] != digest(prompt(pack,idx)):
            raise ValueError('duplicate, unknown or changed model ticket')
        known.remove(ticket)
        stats = counts[model]['tool_offered' if offered else 'text']
        stats['requested'] += 1
        route = row['route']
        if route == 'request_error':
            stats['request_errors'] += 1
            continue
        message = row['message']
        stats.update(completed=1,input_tokens=row['usage']['prompt_tokens'],output_tokens=row['usage']['completion_tokens'],
                     truncated=int(row['finish_reason']=='length'))
        calls = message.get('tool_calls') or []
        stats.update(calls_generated=len(calls),requests_with_calls=int(bool(calls)))
        if route == 'text':
            if calls:
                raise ValueError('tool call misclassified as text')
            answer = parsed_response(message.get('content'))
            stats.update(direct_valid=int(answer is not None),direct_exact=int(answer == expected),
                         relayed_exact=int(answer == expected))
            continue
        if not offered or not calls:
            raise ValueError('MCP route has no offered and generated tool')
        if route == 'rejected_call':
            stats['rejected_calls'] += 1
            continue
        fn = calls[0]['function']
        args = json.loads(fn['arguments'])
        if len(calls)!=1 or fn['name'] != 'evaluate_handoff' or compact(row['arguments']) != compact(args):
            raise ValueError('MCP arguments differ from the generated call')
        matches = compact(args) == compact({'inputs':values})
        stats['matching_tool_inputs'] += int(matches)
        if route == 'mcp_error':
            stats['mcp_errors'] += 1
            continue
        if route != 'mcp' or row['result'] != evaluate(pack,args['inputs'],REPO):
            raise ValueError('recorded MCP result differs from offline execution')
        correct = judgment(row['result']) == expected
        stats.update(mcp_results=1,matching_tool_judgments=int(correct),verified_tool_exact=int(matches and correct),
                     relayed_exact=int(matches and correct))
    if known or len(controls)!=len(CASES):
        raise ValueError('incomplete recorded study')
    return {'controls_matching_real_iterators': len(controls),'cases': len(CASES),'models':counts,
            'log_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}


if __name__ == '__main__':
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument('log', type=Path, nargs='?', default=HERE/'tool-responses.jsonl')
    print(json.dumps(score(command.parse_args().log),indent=2))
