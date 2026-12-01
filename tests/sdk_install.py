"""Build both SDK archives and exercise consumers outside the source checkout."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(command, cwd, *, expected=0):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    if result.returncode != expected:
        raise RuntimeError(f'{command} exited {result.returncode}\n{result.stdout}\n{result.stderr}')
    return result.stdout


def main():
    npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
    node = shutil.which('node')
    if not (npm and node):
        raise SystemExit('Node and npm are required for the SDK packaging check')
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        source = base / 'source'
        consumer = base / 'consumer'
        consumer.mkdir()
        shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns(
            '.git', '__pycache__', '.venv*', 'build', 'dist', 'node_modules', '*.egg-info'))
        archives = base / 'archives'
        archives.mkdir()

        run([sys.executable, '-m', 'pip', 'wheel', '--no-index', '--no-deps',
             '--no-build-isolation', '-w', archives, source], consumer)
        wheel, = archives.glob('forkgloss-*.whl')
        packed, = json.loads(run([npm, 'pack', '--offline', '--json', '--pack-destination',
                                  str(archives)], source))
        allowed = {'package.json', 'README.md', 'LICENSE', 'handoff.mjs', 'repo.mjs', 'cli.mjs'}
        assert {item['path'] for item in packed['files']} == allowed
        run([sys.executable, '-m', 'venv', 'venv'], consumer)
        scripts = consumer / 'venv' / ('Scripts' if os.name == 'nt' else 'bin')
        python = scripts / ('python.exe' if os.name == 'nt' else 'python')
        cli = scripts / ('forkgloss.exe' if os.name == 'nt' else 'forkgloss')
        run([python, '-m', 'pip', 'install', '--no-index', '--no-deps', wheel], consumer)
        (consumer / 'package.json').write_text('{"private":true}', encoding='utf-8')
        run([npm, 'install', '--offline', '--ignore-scripts', '--no-audit', '--no-fund',
             str(archives / packed['filename'])], consumer)
        # Only give the consumer the case inputs and the pinned evidence file.
        examples = ROOT / 'examples'
        shutil.copyfile(examples / 'headers.handoff.json', consumer / 'rules.json')
        shutil.copyfile(examples / 'changed.json', consumer / 'input.json')
        pack = json.loads((consumer / 'rules.json').read_text())
        for name in pack['files']:
            target = consumer / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(examples / 'repo' / name, target)

        py_example = """import json
from pathlib import Path
from forkgloss import evaluate
def read(name):
    return json.loads(Path(name).read_text())
print(json.dumps(evaluate(read('rules.json'), read('input.json'), '.')))
"""
        js_example = """import { readFileSync } from 'node:fs';
import { validate } from 'forkgloss';
import { evaluateRepository } from 'forkgloss/repository';
const read = name => JSON.parse(readFileSync(name, 'utf8'));
console.log(JSON.stringify(evaluateRepository(validate(read('rules.json')), read('input.json'), '.')));
"""
        (consumer / 'example.mjs').write_text(js_example, encoding='utf-8')
        bin_dir = consumer / 'node_modules' / '.bin'
        js_cli = bin_dir / ('forkgloss-js.cmd' if os.name == 'nt' else 'forkgloss-js')
        commands = [[python, '-I', '-c', py_example], [node, 'example.mjs'],
                    [cli, 'run', 'rules.json', 'input.json', '--repo', '.'],
                    [js_cli, 'rules.json', 'input.json', '.']]
        def check(expected):
            outputs = [json.loads(run(command, consumer)) for command in commands]
            assert all(output == outputs[0] for output in outputs)
            assert outputs[0]['status'] == expected, outputs[0]
            return outputs[0]
        assert check('ask')['outcomes'] == {'per_batch': True, 'per_item': False}
        for name in pack['files']:
            (consumer / name).write_bytes(b'changed by consumer test')
        check('review_evidence')
    print('Installed both archives offline. Both SDKs and CLIs agreed on the judgment and evidence drift.')


if __name__ == '__main__':
    main()
