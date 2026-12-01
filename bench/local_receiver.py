"""Run the preregistered paired receiver trial with a local llama.cpp server."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import random
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import build_opener, ProxyHandler, Request

import notation
import toon
from receiver import compact, digest, read_lines

FORMS = ('prose', 'json', 'executable', 'infix', 'toon', 'toon-guided')
MODEL_HASH = '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db'
MODELS = {
    'qwen': ('Qwen2.5-0.5B-Instruct Q4_K_M', MODEL_HASH),
    'smollm2': ('SmolLM2-360M-Instruct Q8_0', '48ab3034d0dd401fbc721eb1df3217902fee7dab9078992d66431f09b7750201'),
}
OPENER = build_opener(ProxyHandler({}))


def trials():
    arms, _ = notation.corpus()
    records, _ = toon.collect()
    toon_arms = toon.corpus(records, json.loads(toon.SEGMENTS.read_text(encoding='utf-8')))
    if arms['json'] != toon_arms['json']:
        raise ValueError('common descriptive JSON prompts differ')
    arms.update(toon_arms)
    expected = {}
    for path in (notation.RESULTS, toon.RESULTS):
        expected.update(json.loads(path.read_text(encoding='utf-8'))['arms'])
    for form in FORMS:
        if digest(compact(arms[form])) != expected[form]['prompt_set_sha256']:
            raise ValueError(f'{form}: frozen prompt set differs')
    keys = sorted((case, form) for form in FORMS for case in arms[form])
    random.Random(7793).shuffle(keys)
    return [(case, form, arms[form][case]) for case, form in keys]


@contextmanager
def server(binary, model, model_id):
    version = subprocess.run([str(binary), '--version'], capture_output=True, text=True, check=True)
    if 'build 12898,' not in version.stdout + version.stderr:
        raise ValueError('expected llama.cpp build 12898')
    with model.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != MODELS[model_id][1]:
            raise ValueError('model differs from the registered GGUF')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen([str(binary), '-m', str(model), '--host', '127.0.0.1', '--port', str(port),
                                 '--alias', 'forkgloss-local', '-c', '2048', '--parallel', '1',
                                 '-t', '5', '-tb', '5', '-ngl', '0', '--cache-ram', '0', '--no-ui'],
                                stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    log.seek(0)
                    raise ValueError(log.read().decode(errors='replace')[-1600:])
                try:
                    with OPENER.open(base + '/health', timeout=2) as health:
                        if json.load(health).get('status') == 'ok':
                            break
                except (OSError, URLError):
                    pass
                time.sleep(0.2)
            else:
                raise ValueError('local model failed to become ready')
            yield base
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


RESPONSE_FORMAT = {
    'type': 'json_schema', 'json_schema': {
        'name': 'handoff_judgment', 'schema': {'type': 'object', 'properties': {
            'status': {'type': 'string', 'enum': ['agree', 'ask', 'selected']},
            'outcomes': {'type': 'object', 'additionalProperties': {'type': 'boolean'}}},
            'required': ['status', 'outcomes'], 'additionalProperties': False}}}


def post_chat(base, body):
    request = Request(base + '/v1/chat/completions', data=compact(body).encode(),
                      headers={'Content-Type': 'application/json'})
    start = time.monotonic_ns()
    with OPENER.open(request, timeout=180) as response:
        reply = json.load(response)
    latency = (time.monotonic_ns() - start) // 1_000_000
    return reply, latency


def complete(base, prompt, constrained=False):
    body = {'model': 'forkgloss-local', 'messages': [{'role': 'user', 'content': prompt}],
            'temperature': 0, 'max_tokens': 192, 'seed': 1, 'cache_prompt': False}
    if constrained:
        body['response_format'] = RESPONSE_FORMAT
    reply, latency = post_chat(base, body)
    choice = reply['choices'][0]
    usage = reply['usage']
    return {'text': choice['message']['content'], 'finish_reason': choice['finish_reason'],
            'prompt_tokens': usage['prompt_tokens'], 'completion_tokens': usage['completion_tokens'],
            'cached_tokens': usage['prompt_tokens_details']['cached_tokens'], 'latency_ms': latency}


def validate_log(rows, tasks, model_id, constrained=False):
    known = {(case, form): digest(prompt) for case, form, prompt in tasks}
    complete_keys = set()
    for row in rows:
        if row.get('decoding', 'free') != ('json_schema' if constrained else 'free'):
            raise ValueError('record belongs to a different decoding condition')
        if row.get('model_sha256', MODEL_HASH) != MODELS[model_id][1]:
            raise ValueError('record belongs to a different receiver')
        key = (row['case'], row['form'])
        if key not in known or row['prompt_sha256'] != known[key] or key in complete_keys:
            raise ValueError(f'unknown, duplicate or changed trial {key}')
        if 'transport_error' in row:
            if type(row['transport_error']) is not str or 'text' in row:
                raise ValueError('invalid error record')
            continue
        if not isinstance(row['text'], str) or row['finish_reason'] not in ('stop', 'length'):
            raise ValueError(f'malformed completion for {key}')
        for name in ('prompt_tokens', 'completion_tokens', 'cached_tokens', 'latency_ms'):
            if type(row[name]) is not int or row[name] < 0:
                raise ValueError(f'invalid {name} for {key}')
        complete_keys.add(key)
    return complete_keys


def collect(binary, model, model_id, output, previous=None, constrained=False):
    tasks = [t for t in trials() if not constrained or t[1] == 'prose']
    rows = read_lines(previous) if previous else []
    done = validate_log(rows, tasks, model_id, constrained)
    with server(binary, model, model_id) as base, output.open('x', encoding='utf-8', newline='\n') as stream:
        for row in rows:
            print(compact(row), file=stream)
        stream.flush()
        for case, form, prompt in tasks:
            if (case, form) in done:
                continue
            row = {'case': case, 'form': form, 'prompt_sha256': digest(prompt), 'model_sha256': MODELS[model_id][1]}
            if constrained:
                row['decoding'] = 'json_schema'
            try:
                row.update(complete(base, prompt, constrained))
                validate_log([row], [(case, form, prompt)], model_id, constrained)
            except (ValueError, KeyError, OSError) as exc:
                error = {'case': case, 'form': form, 'prompt_sha256': digest(prompt),
                         'model_sha256': MODELS[model_id][1], 'transport_error': str(exc)}
                if constrained:
                    error['decoding'] = 'json_schema'
                print(compact(error), file=stream, flush=True)
                raise
            print(compact(row), file=stream, flush=True)
            done.add((case, form))
            if len(done) % 12 == 0:
                print(f'{len(done)}/{len(tasks)} completions recorded', flush=True)


if __name__ == '__main__':
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument('--server', type=Path, required=True)
    command.add_argument('--model', type=Path, required=True)
    command.add_argument('--receiver', choices=MODELS, required=True)
    command.add_argument('--output', type=Path, required=True, help='a new JSONL file')
    command.add_argument('--constrain-prose', action='store_true', help='run the registered schema-constrained prose follow-up')
    command.add_argument('--resume-from', type=Path, help='previous JSONL file to copy before resuming')
    args = command.parse_args()
    try:
        collect(args.server.resolve(), args.model.resolve(), args.receiver, args.output, args.resume_from, args.constrain_prose)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
