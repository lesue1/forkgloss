"""Check discovery, tool results and changing evidence through a real MCP subprocess."""
import asyncio
import json
from pathlib import Path
import shutil
import sys
import tempfile

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / 'examples'


async def run():
    handoff = EX / 'headers.handoff.json'
    pack = json.loads(handoff.read_text(encoding='utf-8'))
    scenarios = json.loads((EX / 'scenarios.json').read_text(encoding='utf-8'))
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        for name in pack['files']:
            dst = repo / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(EX / 'repo' / name, dst)
        params = StdioServerParameters(command=sys.executable,
            args=[str(ROOT / 'mcp_server.py'), '--handoff', str(handoff), '--repo', str(repo)], cwd=str(repo))
        async with Client(params) as client:
            tools = {item.name: item for item in (await client.list_tools()).tools}
            assert set(tools) == {'read_handoff', 'evaluate_handoff', 'distinguish_cases'}
            assert all(tool.annotations.read_only_hint for tool in tools.values())
            async def call(name, **arguments):
                response = await client.call_tool(name, arguments)
                assert not response.is_error, response.content
                return response.structured_content
            assert await call('read_handoff') == pack
            assert (await call('evaluate_handoff', inputs=scenarios[0]))['status'] == 'agree'
            divergent = await call('evaluate_handoff', inputs=scenarios[1])
            assert divergent['status'] == 'ask'
            assert divergent['outcomes'] == {'per_batch': True, 'per_item': False}
            assert (await call('evaluate_handoff', inputs={}))['status'] == 'need_input'
            coverage = await call('distinguish_cases', scenarios=scenarios)
            assert coverage['separated_pairs'] == 1 and coverage['witnesses'][0]['index'] == 1
            invalid = await client.call_tool('evaluate_handoff', {'inputs':dict(scenarios[0],cap=True)})
            assert invalid.is_error and 'unsigned 31-bit' in invalid.content[0].text
            changed = next(iter(pack['files']))
            (repo / changed).write_text('Different evidence.',encoding='utf-8')
            for name, args in [('evaluate_handoff', {'inputs':scenarios[1]}),
                               ('distinguish_cases', {'scenarios':scenarios})]:
                status = await call(name, **args)
                assert status == {'status':'review_evidence','files':[changed]}
        print('Verified three tools over MCP stdio, including case disagreement and live evidence drift.')


if __name__ == '__main__':
    asyncio.run(run())
