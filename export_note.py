"""Render an existing handoff as Markdown. All operations are local."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

from draft import review
from handoff import audit, require, validate


def fenced(body, language='text'):
    runs = re.findall(r'`+', body)
    width = max([3, *(len(run)+1 for run in runs)])
    fence = '`' * width
    return f'{fence}{language}\n{body}\n{fence}'


def check_document(document, repo):
    require(isinstance(document, dict), 'expected a JSON object')
    if document.get('version') == 'local-draft/0.1':
        status = review(document,repo)
        return document['handoff'], status
    pack = validate(document)
    stale = audit(pack['files'],repo)
    return pack, {'status':'review_evidence', 'files':stale} if stale else None


def readable(node):
    op, *args = node
    if op in ('var','lit'):
        return str(args[0])
    if op in ('sum','count'):
        return f'{op}({args[0]})'
    symbols = {'add':'+', 'mul':'×', 'le':'≤'}
    return f'({readable(args[0])} {symbols[op]} {readable(args[1])})'


def render(document, repo, portable=False):
    pack, status = check_document(document,repo)
    blocks = ['# 工作交接', '## 当前目标', fenced(pack['goal']),
              '## 原始摘录', fenced(pack['quote']), '## 候选解释']
    for item in pack['candidates']:
        blocks.append(f"**{item['id']}**\n\n" + fenced(item['label']+'\n'+readable(item['expr'])))
    choice = pack['selection']
    if choice is None:
        blocks += ['## 仍待决定',fenced(pack['question'])]
    else:
        blocks += ['## 已记录的选择',fenced(choice['id']+'\n'+choice['statement'])]
    if document['version'] == 'local-draft/0.1':
        a = document['assumption']
        w = document['witness']
        blocks += ['## 草稿采用的假设',fenced(a['id']+'\n'+a['reason']),
                   '## 能区分候选的输入',
                   fenced(json.dumps(w['input'],ensure_ascii=False,sort_keys=True),'json'),
                   '原草稿记录的预期结果\n\n'+fenced(json.dumps(w['outcomes'],sort_keys=True),'json')]
        if status['status'] == 'awaiting_user':
            blocks.append('本次已在所给仓库复核这些预期。草稿仍待用户选择。')
        blocks += ['## 本地补丁',fenced(document['patch']['text'],'diff')]
    if pack['files']:
        blocks += ['## 仓库证据']
        if status and status['status']=='review_evidence':
            blocks.append('以下文件缺失或内容已变。此时先核对证据，再采用规则。\n\n'+fenced('\n'.join(status['files'])))
        else:
            blocks.append('导出时，以下文件的内容与记录的 SHA-256 一致。')
        blocks.append(fenced('\n'.join(f'{name}  {digest}' for name,digest in sorted(pack['files'].items()))))
    if portable:
        data = json.dumps(document, ensure_ascii=False, allow_nan=False, sort_keys=True,separators=(',',':'))
        sha = hashlib.sha256(data.encode()).hexdigest()
        blocks += ['## 可恢复的机器记录','<!-- handoff-payload '+sha+' -->\n'+fenced(data,'json')]
    return '\n\n'.join(blocks)+'\n'


def recover(note, repo):
    lines = note.split('\n')
    if lines and lines[-1]=='': lines.pop()
    require(len(lines)>=4, 'portable payload missing')
    marker, opening, payload, closing = lines[-4:]
    match = re.fullmatch(r'<!-- handoff-payload ([0-9a-f]{64}) -->',marker)
    require(match and re.fullmatch(r'`{3,}',closing) and opening==closing+'json','invalid portable footer')
    require(hashlib.sha256(payload.encode()).hexdigest()==match.group(1),'payload checksum mismatch')
    document = json.loads(payload)
    check_document(document,repo)
    return document


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='cmd',required=True)
    write=sub.add_parser('write')
    write.add_argument('json_file')
    write.add_argument('--portable',action='store_true')
    read=sub.add_parser('recover')
    read.add_argument('note')
    for command in [write,read]:
        command.add_argument('--repo',required=True)
        command.add_argument('-o','--output')
    args=parser.parse_args()
    if args.cmd=='write':
        document=json.loads(Path(args.json_file).read_text(encoding='utf-8-sig'))
        result=render(document,args.repo,args.portable)
    else:
        document=recover(Path(args.note).read_text(encoding='utf-8-sig'),args.repo)
        result=json.dumps(document,ensure_ascii=False,indent=2)+'\n'
    if args.output:
        Path(args.output).write_bytes(result.encode('utf-8'))
    else:
        sys.stdout.buffer.write(result.encode('utf-8'))


if __name__=='__main__':
    try: main()
    except (ValueError,OSError,TypeError) as error:
        sys.exit(str(error))
