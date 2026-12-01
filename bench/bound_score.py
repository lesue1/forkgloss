"""Verify input-bound MCP receipts and rescore the recorded follow-up offline."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from bound_replay import input_bytes
from local_receiver import MODELS
from receiver import compact, digest, parsed_response, read_lines
from tool_replay import CASES, HANDOFF, inputs, prompt
from tool_score import judgment, reference, score as dynamic_score

HERE = Path(__file__).resolve().parent


def check_receipt(receipt, idx, pack_hash):
    if not isinstance(receipt,dict) or not isinstance(receipt.get('result'),dict):
        return False, False
    bound = (receipt.get('handoff_sha256') == pack_hash and
             receipt.get('input_sha256') == hashlib.sha256(input_bytes(idx)).hexdigest() and
             compact(receipt.get('inputs')) == compact(inputs(idx)))
    correct = judgment(receipt['result']) == reference(inputs(idx))
    return bound, correct


def score(path, dynamic_path):
    pack_hash = hashlib.sha256(HANDOFF.read_bytes()).hexdigest()
    pack = json.loads(HANDOFF.read_text(encoding='utf-8'))
    rows = read_lines(path)
    manifest = rows[0]
    if (manifest['kind'] != 'manifest' or manifest['pack_sha256'] != digest(compact(pack)) or
            compact(manifest['models']) != compact(MODELS) or manifest['tool']['function']['name'] != 'evaluate_current_input'):
        raise ValueError('unexpected bound manifest')
    dynamic = dynamic_score(dynamic_path)
    expected = {(model,i) for model in MODELS for i in range(len(CASES))}
    controls = set()
    models = {model:Counter(dict(requested=0, request_errors=0, calls_generated=0, empty_argument_calls=0,
                                 rejected_calls=0, mcp_errors=0, mcp_results=0, correct_binding=0, correct_judgment=0,
                                 verified_exact=0, direct_exact=0, relayed_exact=0, input_tokens=0, output_tokens=0,
                                 truncated=0)) for model in MODELS}
    for row in rows[1:]:
        idx = row['case']
        if type(idx) is not int or not 0 <= idx < len(CASES):
            raise ValueError('unknown case')
        if row['kind'] == 'control':
            if idx in controls or check_receipt(row['receipt'],idx,pack_hash) != (True,True):
                raise ValueError('invalid bound control receipt')
            controls.add(idx)
            continue
        model = row['receiver']
        key = (model,idx)
        if row['kind'] != 'model' or key not in expected or row['prompt_sha256'] != digest(prompt(pack,idx)):
            raise ValueError('unexpected bound model ticket')
        expected.remove(key)
        totals = models[model]
        totals['requested'] += 1
        route = row['route']
        if route == 'request_error':
            totals['request_errors'] += 1
            continue
        calls = row['message'].get('tool_calls') or []
        totals.update(calls_generated=len(calls),input_tokens=row['usage']['prompt_tokens'],
                      output_tokens=row['usage']['completion_tokens'],truncated=int(row['finish_reason']=='length'))
        if route == 'text':
            if calls:
                raise ValueError('call classified as text')
            exact = parsed_response(row['message'].get('content')) == reference(inputs(idx))
            totals.update(direct_exact=int(exact),relayed_exact=int(exact))
            continue
        if not calls:
            raise ValueError('missing native call')
        if route == 'rejected_call':
            totals['rejected_calls'] += 1
            continue
        fn = calls[0]['function']
        if len(calls)!=1 or fn['name'] != 'evaluate_current_input' or compact(json.loads(fn['arguments'])) != compact(row['arguments']):
            raise ValueError('tool arguments differ from the raw message')
        totals['empty_argument_calls'] += int(row['arguments']=={})
        if route == 'mcp_error':
            totals['mcp_errors'] += 1
            continue
        if route != 'mcp':
            raise ValueError('unknown receipt route')
        bound, correct = check_receipt(row['result'],idx,pack_hash)
        totals.update(mcp_results=1,correct_binding=int(bound),correct_judgment=int(correct),
                      verified_exact=int(bound and correct),relayed_exact=int(bound and correct))
    if expected or len(controls) != len(CASES):
        raise ValueError('incomplete bound study')
    return {'models':models,'controls':len(controls),
            'dynamic_verified_exact':{k:r['tool_offered']['verified_tool_exact'] for k,r in dynamic['models'].items()},
            'raw_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path,nargs='?',default=HERE/'bound-responses.jsonl')
    parser.add_argument('--dynamic-log',type=Path,default=HERE/'tool-responses.jsonl')
    args = parser.parse_args()
    print(json.dumps(score(args.log,args.dynamic_log),indent=2))
