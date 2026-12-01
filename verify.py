"""Run public checks and compare replayed results to the checked-in evidence."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PYTHON = [sys.executable, '-B']


def check_outputs(script, expected_path):
    result = subprocess.run([*PYTHON, script], cwd=ROOT, check=True,
                            capture_output=True, text=True)
    expected = json.loads((ROOT / expected_path).read_text(encoding='utf-8'))
    if json.loads(result.stdout) != expected:
        raise ValueError(f'{script} disagrees with {expected_path}')
    print(f'PASS  {script}', flush=True)


def main():
    for script, expected_path in [
        ('tests/conformance.py', 'results.json'),
        ('tests/patch_replay.py', 'study/patch-results.json'),
        ('evidence/opencheckpoint/recompute.py', 'evidence/opencheckpoint/derived.json'),
    ]:
        check_outputs(script, expected_path)
    for script in ['tests/workflow.py', 'tests/draft_workflow.py', 'tests/notes_roundtrip.py']:
        subprocess.run([*PYTHON, script], cwd=ROOT, check=True)
    for script in ['tests/demo-smoke.mjs', 'tests/draft-demo-smoke.mjs']:
        subprocess.run(['node', script], cwd=ROOT, check=True)
    for builder, html in [('docs/build_demo.py', 'offline-handoff.html'),
                          ('docs/build_draft_demo.py', 'draft-review.html')]:
        expected = (ROOT / html).read_bytes()
        subprocess.run([*PYTHON, builder], cwd=ROOT, check=True)
        if (ROOT / html).read_bytes() != expected:
            raise ValueError(f'{html} needs regenerating')
    print('All offline checks passed.')


if __name__ == '__main__':
    main()
