"""Rebuild both frozen instrument pilots without a model or a network connection."""
from collections import Counter
import hashlib
import json
from pathlib import Path

from receiver import ARMS, PILOT_SCHEMA, SCHEMA, compact, design, digest, jsonlines, read_lines, score

HERE = Path(__file__).resolve().parent
RUNS = (
    ('initial', PILOT_SCHEMA, 1658863203507504509, 'pilot-responses.jsonl',
     'b411732ce5173144d4d7a306fef2c596bb41e3ed32214259321a0de5d3fc7f3e',
     'ddbcd846cc3690d4318c45da87fc91ee3cff0b17554d4dad6365577059e564de',
     '32deccdec83e4123c02e3f74fea8cc12c2f94449c809cefd6c552e771ed60db9'),
    ('balanced', SCHEMA, 17051503641157584526, 'balanced-responses.jsonl',
     '328d3d7e79ad5f29700db9ac67ffc24c57d1fe15c53b64dda5e7a8c5de9484dd',
     '3d595428c2ce4b899133266bcf685eb5abdbfa48c9336edbfd3b6bdfd5310dcf',
     'e09d122b08473bf230413a23460121848e43684b881f54b05fe29a28c6256cbe'),
)


def reproduce():
    reports = {}
    for name, schema, seed, filename, organizer_hash, packet_hash, response_hash in RUNS:
        packets, key = design(seed, schema)
        organizer = compact({'schema': schema, 'seed': seed, 'tickets': key}) + '\n'
        if digest(organizer) != organizer_hash or digest(jsonlines(packets[0])) != packet_hash:
            raise ValueError(f'{name} packet or organizer receipt differs')
        path = HERE / filename
        if hashlib.sha256(path.read_bytes()).hexdigest() != response_hash:
            raise ValueError(f'{name} response receipt differs')
        report = score(key, read_lines(path), {1}, schema)
        selected = Counter()
        for item in key.values():
            if item['session'] == 1 and item['answer']['status'] == 'selected':
                value, = item['answer']['outcomes'].values()
                selected[str(value).lower()] += 1
        # Every case appears in every arm exactly once across the design.
        reports[name] = {
            'version': schema, 'seed': seed, 'completed_sessions': [1], 'arms': report['arms'],
            'selected_reference_values': {k: selected[k] for k in ('false','true')},
            'paired_prompt_bytes_all_cases': {
                arm: sum(item['prompt_bytes'] for item in key.values() if item['arm'] == arm)
                for arm in ARMS},
        }
    return reports


if __name__ == '__main__':
    print(json.dumps(reproduce(), indent=2, ensure_ascii=False))
