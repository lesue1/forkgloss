"""Collect the prospectively registered zero-argument tool follow-up."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
import tempfile

from local_receiver import MODELS, server
from receiver import compact, digest
from tool_replay import CASES, HANDOFF, REPO, ROOT, inputs, model_request, prompt


def input_bytes(index):
    return (compact(inputs(index)) + '\n').encode()


async def collect(args, log):
    from mcp import Client, StdioServerParameters
    pack = json.loads(HANDOFF.read_text(encoding='utf-8'))
    manifest = None
    with tempfile.TemporaryDirectory() as folder:
        for model, gguf in [('qwen',args.qwen),('smollm2',args.smol)]:
            with server(args.server.resolve(), gguf, model) as base:
                for index in range(len(CASES)):
                    path=Path(folder)/f'input-{index}.json'
                    path.write_bytes(input_bytes(index))
                    params=StdioServerParameters(command=sys.executable,args=[
                        str(ROOT/'mcp_server.py'),'--handoff',str(HANDOFF),'--repo',str(REPO),'--input',str(path)])
                    async with Client(params) as client:
                        tool=next(t for t in (await client.list_tools()).tools if t.name=='evaluate_current_input')
                        spec={'type':'function','function':{'name':tool.name,'description':tool.description,'parameters':tool.input_schema}}
                        if manifest is None:
                            manifest=spec
                            log({'kind':'manifest','tool':spec,'pack_sha256':digest(compact(pack)),'models':MODELS})
                        if spec != manifest:
                            raise ValueError('tool descriptor changed between cases')
                        if model == 'qwen':
                            control=await client.call_tool(tool.name,{})
                            if control.is_error:
                                raise ValueError('bound control failed')
                            log({'kind':'control','case':index,'receipt':control.structured_content})
                        text = prompt(pack,index)
                        row={'kind':'model','receiver':model,'case':index,'prompt_sha256':digest(text)}
                        row.update(await model_request(base,text,client,spec))
                        log(row)
                print(f'{model}: {len(CASES)} bound tool requests recorded',flush=True)


if __name__ == '__main__':
    command=argparse.ArgumentParser(description=__doc__)
    for name in ('server','qwen','smol','output'):
        command.add_argument('--'+name,required=True,type=Path)
    args=command.parse_args()
    with args.output.open('x',encoding='utf-8',newline='\n') as stream:
        def write(record):
            print(compact(record),file=stream,flush=True)
        asyncio.run(collect(args,write))
