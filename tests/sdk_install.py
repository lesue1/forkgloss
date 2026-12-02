"""Build both SDK archives and exercise consumers outside the source checkout."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def run(command, cwd, *, expected=0):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding='utf-8')
    if result.returncode != expected:
        raise RuntimeError(f'{command} exited {result.returncode}\n{result.stdout}\n{result.stderr}')
    return result.stdout


def check_workspace_install(python, cli, scripts, consumer, pack):
    """Use only the installed wheel from a separate, Unicode-named project."""
    project = consumer / 'handoff 项目 with spaces'
    project.mkdir()
    for name in pack['files']:
        target = project / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(consumer / name, target)
    task_file = project / '开发 记录.txt'
    task_file.write_text('已完成第一阶段。\n', encoding='utf-8')
    empty = json.loads(run([cli, 'resume', '--repo', project], consumer, expected=2))
    assert empty['status'] == 'no_checkpoint', empty

    save = [cli, 'save', '--repo', project, '--goal', '交接给下一位助手',
            '--summary', '已完成第一阶段，保留两种解释。',
            '--next-step', '重放两条记录的输入', '--file', task_file.name,
            '--document', consumer / 'rules.json']
    saved = json.loads(run(save, consumer))
    assert saved['status'] == 'ready', saved
    assert saved['checkpoint']['document'] == pack
    assert saved['checkpoint']['document']['selection'] is None
    report = json.loads(run([cli, 'resume', '--repo', project], consumer))
    assert report['revision'] == saved['revision']
    note = run([cli, 'resume', '--repo', project, '--format', 'markdown'], consumer)
    assert '交接给下一位助手' in note, note
    checked = note.split('## Files checked\n', 1)[1].split('\n## ', 1)[0]
    assert task_file.name in checked and all(name in checked for name in pack['files']), checked
    result = json.loads(run([cli, 'evaluate-saved', consumer / 'input.json',
                             '--repo', project], consumer, expected=2))
    assert result['status'] == 'ask', result
    assert result['outcomes'] == {'per_batch': True, 'per_item': False}, result

    for config_root in (consumer, project):
        claude = json.loads(run([cli, 'setup', '--client', 'claude', '--repo', config_root],
                                consumer))['mcpServers']['forkgloss']
        codex = tomllib.loads(run([cli, 'setup', '--client', 'codex', '--repo', config_root],
                                  consumer))['mcp_servers']['forkgloss']
        assert claude == codex, (claude, codex)
        # Preserve the installed virtualenv executable, not its symlink target.
        assert Path(claude['command']) == python.absolute(), claude
        assert claude['args'] == ['-m', 'forkgloss_workflow.mcp', '--workspace',
                                  str(config_root.resolve())], claude

    # Isolated Python excludes the checkout and consumer directory from sys.path.
    imported = json.loads(run([python, '-I', '-c',
        'import json,sys; from forkgloss_workflow.workspace import resume_checkpoint; '
        'print(json.dumps(resume_checkpoint(sys.argv[1]), ensure_ascii=True))',
        project], consumer))
    assert imported['revision'] == saved['revision']
    state_path = project / '.forkgloss/checkpoint.json'
    original = state_path.read_bytes()
    run(save, consumer, expected=1)
    assert state_path.read_bytes() == original

    # The receiving assistant must notice task drift before using even intact rules.
    task_file.write_text('其他助手刚更新了进度。\n', encoding='utf-8')
    stale = json.loads(run([cli, 'resume', '--repo', project], consumer, expected=2))
    assert stale['status'] == 'review_evidence', stale
    assert stale['evidence'] == 'review_evidence', stale
    assert task_file.name in stale['changed_files'], stale
    result = json.loads(run([cli, 'evaluate-saved', consumer / 'input.json',
                             '--repo', project], consumer, expected=2))
    assert result['status'] == 'review_evidence', result
    continued = json.loads(run([*save, '--expected-revision', saved['revision']], consumer))
    assert continued['status'] == 'ready', continued
    assert continued['revision'] != saved['revision']
    assert continued['checkpoint']['document']['files'] == pack['files']

    mcp = scripts / ('forkgloss-mcp.exe' if os.name == 'nt' else 'forkgloss-mcp')
    assert '--handoff' in run([mcp, '--help'], consumer)
    # The base package has no runtime dependencies; its optional entry point explains
    # how to add transport support instead of failing with an import traceback.
    missing = subprocess.run([mcp, '--handoff', consumer / 'rules.json', '--repo', project],
                             cwd=consumer, capture_output=True, text=True, encoding='utf-8')
    assert missing.returncode == 1, (missing.returncode, missing.stdout, missing.stderr)
    assert '[mcp]' in missing.stderr, missing.stderr
    assert 'Traceback' not in missing.stderr, missing.stderr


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
        check_workspace_install(python, cli, scripts, consumer, pack)
        for name in pack['files']:
            (consumer / name).write_bytes(b'changed by consumer test')
        check('review_evidence')
    print('Installed both archives offline. Both SDKs and CLIs agreed on the judgment and evidence drift. '
          'Installed workspace save/resume, overwrite protection and optional MCP guidance passed.')


if __name__ == '__main__':
    main()
