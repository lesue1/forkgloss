"""Record and check a reversible local patch made under an open assumption."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

from forkgloss import evaluate, require, shape, text, validate


def patch_hash(patch):
    return hashlib.sha256(patch.encode('utf-8')).hexdigest()


def pack_draft(pack, candidate, reason, inputs, patch, repo):
    validate(pack)
    require(pack['selection'] is None, 'a draft assumption needs an open decision')
    text(reason)
    text(patch)
    require(any(c['id'] == candidate for c in pack['candidates']), 'unknown assumed candidate')
    result = evaluate(pack, inputs, repo)
    require(result['status'] == 'ask', 'choose an input with verified evidence and differing outcomes')
    return copy.deepcopy({
        'version': 'local-draft/0.1',
        'handoff': pack,
        'assumption': {'id': candidate, 'reason': reason},
        'witness': {'input': inputs, 'outcomes': result['outcomes']},
        'patch': {'sha256': patch_hash(patch), 'text': patch},
    })


def review(draft, repo, decision=None):
    shape(draft, 'version handoff assumption witness patch')
    require(draft['version'] == 'local-draft/0.1', 'unsupported draft version')
    pack = validate(draft['handoff'])
    require(pack['selection'] is None, 'expected the original open decision')
    assumption = draft['assumption']
    shape(assumption, 'id reason')
    text(assumption['reason'])
    require(any(c['id'] == assumption['id'] for c in pack['candidates']), 'unknown assumed candidate')
    shape(draft['patch'], 'sha256 text')
    patch = draft['patch']['text']
    text(patch)
    require(patch_hash(patch) == draft['patch']['sha256'], 'patch checksum mismatch')
    case = draft['witness']
    shape(case, 'input outcomes')
    outcome = evaluate(pack, case['input'], repo)
    if outcome['status'] == 'review_evidence':
        return outcome
    require(outcome['status'] == 'ask', 'saved example does not distinguish the candidates')
    saved = case['outcomes']
    require(type(saved) is dict and all(type(v) is bool for v in saved.values())
            and saved == outcome['outcomes'], 'saved witness predictions differ from replay')
    if decision is None:
        return {'status':'awaiting_user','assumed':assumption['id'],'question':pack['question']}
    validate(decision)
    require({**decision, 'selection':None} == pack, 'decision belongs to a different handoff')
    choice = decision['selection']
    if choice is None:
        return {'status':'awaiting_user','assumed':assumption['id'],'question':pack['question']}
    return {
        'status': 'ready_for_review' if choice['id'] == assumption['id'] else 'revise_draft',
        'assumed': assumption['id'], 'chosen': choice['id'],
        'witness_expected': outcome['outcomes'][choice['id']],
        'statement': choice['statement'],
    }


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest='cmd', required=True)
    create = commands.add_parser('create')
    create.add_argument('handoff')
    create.add_argument('--assume', required=True)
    create.add_argument('--reason', required=True)
    create.add_argument('--input', required=True)
    create.add_argument('--patch', required=True, help='local unified diff, stored as UTF-8')
    create.add_argument('--repo', required=True)
    check = commands.add_parser('check', help='0 ready for code review, 2 unresolved, 1 invalid')
    check.add_argument('draft')
    check.add_argument('--decision', help='separate handoff document containing the user selection')
    check.add_argument('--repo', required=True)
    args = cli.parse_args(argv)
    if args.cmd == 'create':
        patch = Path(args.patch).read_bytes().decode('utf-8')
        result = pack_draft(read_json(args.handoff), args.assume, args.reason, read_json(args.input),
                            patch, args.repo)
        code = 0
    else:
        result = review(read_json(args.draft), args.repo,
                        read_json(args.decision) if args.decision else None)
        code = 0 if result['status'] == 'ready_for_review' else 2
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return code


def cli():
    try:
        sys.exit(main())
    except (ValueError, OSError, TypeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    cli()
