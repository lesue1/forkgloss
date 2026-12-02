"""Exercise an installed workspace server through the official MCP stdio client.

Uses the current environment's SDK (1.29 or 2.x) and builds/installs Forkgloss
offline. The subprocess runs outside the source checkout with isolated imports.
"""
import asyncio
from contextlib import asynccontextmanager
from importlib.metadata import distribution, version
import json
import os
from pathlib import Path
import shutil
import site
import subprocess
import sys
import tempfile

from mcp import StdioServerParameters

try:
    from mcp import Client
except ImportError:
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client

    @asynccontextmanager
    async def connect(parameters):
        async with stdio_client(parameters) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as client:
                await client.initialize()
                yield client
else:
    @asynccontextmanager
    async def connect(parameters):
        async with Client(parameters) as client:
            yield client


ROOT = Path(__file__).resolve().parents[1]


def field(value, snake, camel):
    return getattr(value, snake) if hasattr(value, snake) else getattr(value, camel)


async def call(client, name, arguments=None, *, error=None):
    result = await client.call_tool(name, arguments or {})
    failed = field(result, 'is_error', 'isError')
    if error is not None:
        assert failed, result
        assert error in '\n'.join(getattr(item, 'text', '') for item in result.content), result
        return None
    assert not failed, result.content
    return field(result, 'structured_content', 'structuredContent')


def command(args, cwd):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f'{args} exited {result.returncode}\n{result.stdout}\n{result.stderr}')
    return result.stdout


def installed_python(base):
    source = base / 'source'
    shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns(
        '.git', '__pycache__', '.venv*', 'build', 'dist', 'node_modules', '*.egg-info'))
    archives = base / 'archives'
    archives.mkdir()
    command([sys.executable, '-m', 'pip', 'wheel', '--no-index', '--no-deps',
             '--no-build-isolation', '-w', str(archives), str(source)], base)
    wheel, = archives.glob('forkgloss-*.whl')
    # A nested venv's --system-site-packages points at the base interpreter,
    # not at the calling venv where CI installed its selected MCP SDK. Bridge
    # the actual dependency directories explicitly, without inheriting source
    # paths or PYTHONPATH. Forkgloss must still come from the new wheel below.
    environment = base / 'installed'
    command([sys.executable, '-m', 'venv', str(environment)], base)
    python = environment / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    # Isolated Python can use a different pipe encoding on Windows. Keep the
    # path exchange ASCII even when the temporary directory contains Unicode.
    packages = Path(json.loads(command([str(python), '-I', '-c',
        'import json, sysconfig; print(json.dumps(sysconfig.get_path("purelib")))'], base)))
    sdk_directories = dict.fromkeys(
        str(Path(path).resolve()) for path in
        [distribution('mcp').locate_file(''), *site.getsitepackages()]
        if Path(path).is_dir()
    )
    # Use normal site processing for these trusted test dependencies. Merely
    # adding the directory omits pywin32's own .pth setup on Windows.
    (packages / 'forkgloss-test-sdk.pth').write_text(
        ''.join(f'import site; site.addsitedir({ascii(path)})\n' for path in sdk_directories),
        encoding='ascii')
    command([str(python), '-m', 'pip', 'install', '--no-index', '--no-deps',
             '--ignore-installed', str(wheel)], base)
    probe = json.loads(command([str(python), '-I', '-c', '''
import importlib
from importlib.metadata import version
import json
import mcp
names = ['forkgloss', 'forkgloss_workflow', 'forkgloss_workflow.mcp',
         'forkgloss_workflow.workspace', 'forkgloss_workflow.notes',
         'forkgloss_workflow.draft', 'forkgloss_workflow.cli']
print(json.dumps({'sdk': version('mcp'),
                  'sdk_origin': mcp.__file__,
                  'modules': {name: importlib.import_module(name).__file__ for name in names}}))
'''], base))
    assert probe['sdk'] == version('mcp'), probe
    assert Path(probe['sdk_origin']).resolve() == Path(sys.modules['mcp'].__file__).resolve(), probe
    assert all(Path(origin).is_relative_to(environment)
               for origin in probe['modules'].values()), probe
    return python


async def exercise(python, repo, document):
    arguments = ['-I', '-m', 'forkgloss_workflow.mcp']
    parameters = StdioServerParameters(command=str(python),
        args=[*arguments, '--workspace', str(repo)], cwd=str(repo))
    values = {'sizes': [4, 4], 'header': 2, 'cap': 10}
    task_path = repo / '进度 notes.txt'
    original_task = task_path.read_bytes()
    semantic_name = next(iter(document['files']))
    semantic_path = repo / semantic_name
    original_semantics = semantic_path.read_bytes()
    save_args = {
        'goal': '在两个编程助手之间交接未决需求',
        'summary': '保存目前进度；候选解释尚未选择。',
        'next_steps': ['核验当前文件', '重放能区分解释的输入'],
        'files': ['进度 notes.txt'],
        'document': document,
    }

    async with connect(parameters) as first:
        tools = {item.name: item for item in (await first.list_tools()).tools}
        assert set(tools) == {'save_checkpoint', 'resume_checkpoint', 'evaluate_saved_decision'}
        assert field(tools['save_checkpoint'].annotations, 'read_only_hint', 'readOnlyHint') is False
        assert field(tools['save_checkpoint'].annotations, 'idempotent_hint', 'idempotentHint') is False
        for name in ('resume_checkpoint', 'evaluate_saved_decision'):
            assert field(tools[name].annotations, 'read_only_hint', 'readOnlyHint') is True
        schema = field(tools['save_checkpoint'], 'input_schema', 'inputSchema')
        assert not {'repo', 'workspace', 'output'} & schema.get('properties', {}).keys()
        assert await call(first, 'resume_checkpoint') == {'status': 'no_checkpoint'}
        assert await call(first, 'evaluate_saved_decision', {'inputs': values}) == {'status': 'no_checkpoint'}

        saved = await call(first, 'save_checkpoint', save_args)
        assert saved['status'] == 'ready' and saved['evidence'] == 'verified'
        assert saved['checkpoint']['document']['selection'] is None
        first_revision = saved['revision']
        resumed = await call(first, 'resume_checkpoint')
        assert resumed == saved
        verdict = await call(first, 'evaluate_saved_decision', {'inputs': values})
        assert verdict['status'] == 'ask'
        assert verdict['outcomes'] == {'per_batch': True, 'per_item': False}

        # A separately launched host shares the persisted state. Its update must
        # be seen by the first live host, and an obsolete writer must fail.
        async with connect(parameters) as second:
            assert await call(second, 'resume_checkpoint') == saved
            update_args = {**save_args, 'summary': '第二个助手完成检查，仍保留两种解释。',
                           'expected_revision': first_revision}
            updated = await call(second, 'save_checkpoint', update_args)
            assert updated['revision'] != first_revision
            assert await call(first, 'resume_checkpoint') == updated
            await call(first, 'save_checkpoint', save_args, error='revision conflict')
            await call(first, 'save_checkpoint', {**save_args, 'expected_revision': first_revision},
                       error='revision conflict')
            assert (await call(second, 'resume_checkpoint'))['revision'] == updated['revision']

        task_path.write_bytes(b'changed task evidence')
        drift = await call(first, 'resume_checkpoint')
        assert drift['status'] == 'review_evidence'
        assert drift['changed_files'] == ['进度 notes.txt']
        assert (await call(first, 'evaluate_saved_decision', {'inputs': values}))['status'] == 'review_evidence'
        task_path.write_bytes(original_task)

        semantic_path.write_bytes(b'changed semantic evidence')
        drift = await call(first, 'resume_checkpoint')
        assert drift['status'] == 'review_evidence'
        assert drift['changed_files'] == [semantic_name]
        assert drift['decision_status']['status'] == 'review_evidence'
        assert (await call(first, 'evaluate_saved_decision', {'inputs': values}))['status'] == 'review_evidence'
        # Saving new progress cannot silently replace the decision's original pins.
        stale = await call(first, 'save_checkpoint', {
            **save_args, 'summary': 'Need to review changed semantics.',
            'expected_revision': updated['revision'],
        })
        assert stale['status'] == 'review_evidence'
        assert stale['checkpoint']['document'] == document
        semantic_path.write_bytes(original_semantics)
        assert (await call(first, 'resume_checkpoint'))['status'] == 'ready'
        await call(first, 'save_checkpoint', {
            **save_args, 'goal': '', 'expected_revision': stale['revision'],
        }, error='nonblank')
        assert (await call(first, 'resume_checkpoint'))['revision'] == stale['revision']

    # Exercise the existing modes with whichever official SDK is installed.
    handoff = repo / 'rules.json'
    handoff.write_text(json.dumps(document), encoding='utf-8')
    input_file = repo / 'input.json'
    input_file.write_text(json.dumps(values), encoding='utf-8')
    fixed_args = [*arguments, '--handoff', str(handoff), '--repo', str(repo)]
    fixed = StdioServerParameters(command=str(python), args=fixed_args, cwd=str(repo))
    async with connect(fixed) as client:
        assert await call(client, 'read_handoff') == document
        assert (await call(client, 'evaluate_handoff', {'inputs': values}))['status'] == 'ask'
        result = await call(client, 'distinguish_cases', {'scenarios': [values]})
        assert result['separated_pairs'] == 1
    bound = StdioServerParameters(command=str(python),
        args=[*fixed_args, '--input', str(input_file)], cwd=str(repo))
    async with connect(bound) as client:
        receipt = await call(client, 'evaluate_current_input')
        assert receipt['inputs'] == values and receipt['result']['status'] == 'ask'
        input_file.write_text('{}', encoding='utf-8')
        assert await call(client, 'evaluate_current_input') == receipt
        semantic_path.write_bytes(b'changed after binding')
        changed = await call(client, 'evaluate_current_input')
        assert changed['input_sha256'] == receipt['input_sha256']
        assert changed['result']['status'] == 'review_evidence'


def main():
    document = json.loads((ROOT / 'examples/headers.handoff.json').read_text(encoding='utf-8'))
    with tempfile.TemporaryDirectory() as temporary:
        base = Path(temporary)
        python = installed_python(base)
        repo = base / '项目 with spaces'
        repo.mkdir()
        (repo / '进度 notes.txt').write_bytes('初始任务进度。\r\n'.encode('utf-8'))
        for name in document['files']:
            target = repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / 'examples/repo' / name, target)
        asyncio.run(exercise(python, repo, document))
    print(f'Installed workspace MCP passed with SDK {version("mcp")}: two hosts, '
          'save/resume, decision replay, evidence drift, revision conflicts and legacy modes.')


if __name__ == '__main__':
    main()
