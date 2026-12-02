"""Run two assistants' save/resume commands in a temporary project. No model calls."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def run_cli(repo, command, *args, expect):
    process = subprocess.run(
        [sys.executable, '-B', '-m', 'forkgloss_workflow.cli', command, '--repo', str(repo), *args],
        cwd=ROOT, capture_output=True, encoding='utf-8',
    )
    if process.returncode != expect:
        raise RuntimeError(f'{command} exited {process.returncode}: {process.stderr or process.stdout}')
    return process.returncode, json.loads(process.stdout)


def walkthrough(repo):
    config = repo / 'settings.toml'
    config.write_text('max_retries = 3\n', encoding='utf-8')
    before = tomllib.loads(config.read_text(encoding='utf-8'))['max_retries']
    _, saved = run_cli(
        repo, 'save', '--goal', 'Document how many times the client retries a failed request.',
        '--summary', f'settings.toml sets the default to {before} retries.',
        '--next-step', 'Update the retry example in the user guide.',
        '--file', config.name, expect=0,
    )
    first_code, first = run_cli(repo, 'resume', expect=0)
    config.write_text('max_retries = 1\n', encoding='utf-8')
    after = tomllib.loads(config.read_text(encoding='utf-8'))['max_retries']
    second_code, second = run_cli(repo, 'resume', expect=2)

    if (first['status'], first['changed_files']) != ('ready', []):
        raise RuntimeError(f'Unexpected report before the edit: {first}')
    if (second['status'], second['changed_files']) != ('review_evidence', [config.name]):
        raise RuntimeError(f'Unexpected report after the edit: {second}')
    if not saved['revision'] == first['revision'] == second['revision']:
        raise RuntimeError('Resuming should leave the saved revision unchanged')

    def receipt(code, report):
        return {'status': report['status'], 'exit_code': code, 'changed_files': report['changed_files']}

    return {
        'saved_summary': first['checkpoint']['summary'],
        'next_step': first['checkpoint']['next_steps'][0],
        'before': receipt(first_code, first),
        'edit': {'file': config.name, 'setting': 'max_retries', 'old': before, 'new': after},
        'after': receipt(second_code, second),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='print the two CLI results as JSON')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='forkgloss-demo-') as tmp:
        demo = walkthrough(Path(tmp))
    if args.json:
        print(json.dumps(demo, indent=2))
        return
    print(f'Assistant A saves "{demo["saved_summary"]}"')
    print(f'Next step is "{demo["next_step"]}"')
    for label in ('before', 'after'):
        if label == 'after':
            edit = demo['edit']
            print(f"In {edit['file']}, {edit['setting']} changes from {edit['old']} to {edit['new']}.")
        result = demo[label]
        print(f"Assistant B runs resume -> {result['status']} (exit {result['exit_code']})  "
              f"changed_files = {json.dumps(result['changed_files'])}")
    print('Re-read settings.toml before using the saved retry count in the guide.')


if __name__ == '__main__':
    main()
