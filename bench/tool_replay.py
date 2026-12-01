"""Collect the registered native-chat-tool / MCP replay on the padded handoff."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
from urllib.error import HTTPError

from local_receiver import MODELS, post_chat, server
from receiver import compact, digest, unique_object

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HANDOFF = ROOT / 'examples/padded.handoff.json'
REPO = ROOT / 'examples/repo'
CASES = ((0,1), (3,5), (5,5), (6,5), (9,3), (1,1))


def inputs(index):
    length, width = CASES[index]
    return {'source_length': length, 'width': width}


def prompt(pack, index):
    rules = '\n'.join(f"{c['id']}: {c['label']}" for c in pack['candidates'])
    return (f"Resume this coding decision. Source requirement: {pack['quote']}\n"
            f"Goal: {pack['goal']}\nOpen alternatives:\n{rules}\n"
            f"New input: {compact(inputs(index))}\n"
            "You may call an available evaluation tool or answer directly. For a direct answer return a JSON "
            "object with status and outcomes. The outcomes object maps each candidate ID to its Boolean result "
            "for the goal on this input. Status is agree if all results match and ask otherwise.")


async def relay(client, message):
    calls = message.get('tool_calls') or []
    if not calls:
        return {'route': 'text'}
    if len(calls) != 1:
        return {'route': 'rejected_call', 'reason': 'expected exactly one tool call'}
    function = calls[0].get('function', {})
    if function.get('name') != 'evaluate_handoff':
        return {'route': 'rejected_call', 'reason': 'unknown tool'}
    try:
        args = json.loads(function['arguments'], object_pairs_hook=unique_object)
        if not isinstance(args, dict):
            raise ValueError('expected argument object')
    except (ValueError, TypeError, KeyError):
        return {'route': 'rejected_call', 'reason': 'invalid arguments'}
    result = await client.call_tool('evaluate_handoff', args)
    if result.is_error:
        return {'route':'mcp_error', 'arguments':args, 'error':[item.text for item in result.content if item.type == 'text']}
    return {'route':'mcp', 'arguments':args, 'result':result.structured_content}


async def collect(args, log):
    from mcp import Client, StdioServerParameters
    pack = json.loads(HANDOFF.read_text(encoding='utf-8'))
    params = StdioServerParameters(command=sys.executable, args=[
        str(ROOT/'mcp_server.py'),'--handoff',str(HANDOFF),'--repo',str(REPO)])
    async with Client(params) as client:
        tools = (await client.list_tools()).tools
        tool = next(t for t in tools if t.name == 'evaluate_handoff')
        spec = {'type':'function','function':{'name':tool.name,'description':tool.description,'parameters':tool.input_schema}}
        log({'kind':'manifest','tool':spec,'pack_sha256':digest(compact(pack)),'models':MODELS})
        for index in range(len(CASES)):
            result = await client.call_tool(tool.name, {'inputs':inputs(index)})
            if result.is_error:
                raise ValueError('configured control failed')
            log({'kind':'control','case':index,'result':result.structured_content})
        for model, filename in [('qwen',args.qwen),('smollm2',args.smol)]:
            with server(args.server.resolve(), filename, model) as base:
                for index in range(len(CASES)):
                    text = prompt(pack,index)
                    for offered in ((False, True) if index%2 == 0 else (True, False)):
                        record = {'kind':'model','receiver':model,'case':index,'offered':offered,'prompt_sha256':digest(text)}
                        body = {'model':'forkgloss-local','messages':[{'role':'user','content':text}],
                                'temperature':0,'max_tokens':192,'seed':1,'cache_prompt':False}
                        if offered:
                            body.update(tools=[spec],tool_choice='auto')
                        try:
                            result, elapsed = post_chat(base,body)
                        except HTTPError as exc:
                            record.update(route='request_error',http_status=exc.code,
                                          server_error=exc.read(4096).decode('utf-8',errors='replace'))
                        else:
                            choice = result['choices'][0]
                            message = choice['message']
                            record.update(message=message,finish_reason=choice['finish_reason'],usage=result['usage'],latency_ms=elapsed)
                            if offered:
                                record.update(await relay(client,message))
                            else:
                                record['route'] = 'text'
                        log(record)
                    print(f'{model}: {index+1}/{len(CASES)} paired cases',flush=True)


if __name__ == '__main__':
    command = argparse.ArgumentParser(description=__doc__)
    for flag in ('server','qwen','smol','output'):
        command.add_argument('--'+flag, required=True, type=Path)
    args = command.parse_args()
    with args.output.open('x',encoding='utf-8',newline='\n') as stream:
        def write(row):
            print(compact(row),file=stream,flush=True)
        asyncio.run(collect(args,write))
