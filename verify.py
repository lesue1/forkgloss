"""Run public checks and compare replayed results to the checked-in evidence."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PYTHON = [sys.executable, '-B']


def check_outputs(script, expected_path, args=()):
    result = subprocess.run([*PYTHON, script, *args], cwd=ROOT, check=True,
                            capture_output=True, text=True)
    expected = json.loads((ROOT / expected_path).read_text(encoding='utf-8'))
    if json.loads(result.stdout) != expected:
        raise ValueError(f'{script} disagrees with {expected_path}')
    print(f'PASS  {script}', flush=True)


def main():
    for script, expected_path in [
        ('tests/conformance.py', 'results.json'),
        ('tests/patch_replay.py', 'study/patch-results.json'),
        ('study/witness_coverage.py', 'study/witness-results.json'),
        ('bench/reproduce.py', 'bench/results.json'),
        ('bench/local_score.py', 'bench/local-results.json'),
        ('bench/shape_score.py', 'bench/shape-results.json'),
        ('bench/tool_score.py', 'bench/tool-results.json'),
        ('bench/bound_score.py', 'bench/bound-results.json'),
        ('next-trial/local_score.py', 'next-trial/local-results.json'),
        ('evidence/opencheckpoint/recompute.py', 'evidence/opencheckpoint/derived.json'),
    ]:
        check_outputs(script, expected_path)
    check_outputs('study/witness_coverage.py', 'study/witness-results-v1.json', ('--legacy',))
    for script in ['tests/workflow.py', 'tests/draft_workflow.py', 'tests/notes_roundtrip.py',
                   'tests/distinctions.py', 'tests/receiver_bench.py', 'tests/notation.py', 'tests/local_study.py', 'tests/input_receipts.py',
                   'tests/reciprocal_transfer.py', 'tests/text_interop.py', 'tests/workspace_flow.py',
                   'next-trial/test_case_commit.py', 'examples/checkpoint_walkthrough.py']:
        subprocess.run([*PYTHON, script], cwd=ROOT, check=True)
    for script in ['bench/notation.py', 'bench/toon.py']:
        subprocess.run([*PYTHON, script, '--check'], cwd=ROOT, check=True)
    for script in ['tests/demo-smoke.mjs', 'tests/draft-demo-smoke.mjs', 'tests/witness-demo-smoke.mjs',
                   'tests/receiver-demo-smoke.mjs', 'tests/checkpoint-demo-smoke.mjs']:
        subprocess.run(['node', script], cwd=ROOT, check=True)
    for builder, pages in [('docs/build_demo.py', ['offline-handoff.html', 'witness-lab.html']),
                           ('docs/build_draft_demo.py', ['draft-review.html']),
                           ('docs/build_receiver_lab.py', ['receiver-lab.html']),
                           ('docs/build_checkpoint_demo.py', ['checkpoint.html'])]:
        expected = {name: (ROOT / name).read_bytes() for name in pages}
        subprocess.run([*PYTHON, builder], cwd=ROOT, check=True)
        for name in pages:
            if (ROOT / name).read_bytes() != expected[name]:
                raise ValueError(f'{name} needs regenerating')
    print('All offline checks passed.')


if __name__ == '__main__':
    main()
