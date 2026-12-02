"""Installed command line for local checkpoints and the original Forkgloss tools."""
import argparse
import json
import sys

from . import __version__
from .workspace import evaluate_checkpoint, read_json, render_checkpoint, resume_checkpoint, save_checkpoint

CORE_COMMANDS = {'validate', 'run', 'witness', 'distinguish', 'select'}


def _print_json(value):
    # Escapes keep redirected output valid even on a legacy Windows code page.
    print(json.dumps(value, ensure_ascii=True, allow_nan=False, indent=2))


def _print_text(value):
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout.buffer.write(value.encode('utf-8'))
    else:
        sys.stdout.write(value)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in CORE_COMMANDS:
        from forkgloss import main as core_main
        return core_main(argv)
    if argv and argv[0] in {'note', 'draft', 'mcp'}:
        from . import draft, mcp, notes
        module = {'note': notes, 'draft': draft, 'mcp': mcp}[argv[0]]
        return module.main(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', action='version', version=f'Forkgloss {__version__}')
    commands = parser.add_subparsers(dest='command', required=True)
    save = commands.add_parser('save', help='save progress and explicit file evidence in one project')
    save.add_argument('--repo', required=True)
    save.add_argument('--goal', required=True)
    save.add_argument('--summary', required=True)
    save.add_argument('--next-step', action='append', default=[], dest='next_steps')
    save.add_argument('--file', action='append', default=[], dest='files',
                      help='repository-relative path to hash (repeat for each file)')
    save.add_argument('--document', help='optional existing handoff or draft JSON; pins stay unchanged')
    save.add_argument('--expected-revision', help='revision from resume; required to replace a checkpoint')
    resume = commands.add_parser('resume', help='load current context and check its evidence')
    resume.add_argument('--repo', required=True)
    resume.add_argument('--format', choices=['json', 'markdown'], default='json')
    evaluate = commands.add_parser('evaluate-saved', help='evaluate the saved decision with current evidence')
    evaluate.add_argument('inputs', help='input JSON file')
    evaluate.add_argument('--repo', required=True)
    setup = commands.add_parser('setup', help='print a client configuration for a project-bound MCP server')
    setup.add_argument('--repo', required=True)
    setup.add_argument('--client', choices=['claude', 'codex'], required=True)
    for name, help_text in [('validate', 'validate a decision document'),
                            ('run', 'evaluate a decision on one input'),
                            ('witness', 'find the first disagreement'),
                            ('distinguish', 'select distinguishing examples'),
                            ('select', 'record a supplied clarification'),
                            ('note', 'export, inspect or recover portable Markdown'),
                            ('draft', 'record or review a local patch assumption'),
                            ('mcp', 'run a project or fixed-input MCP server')]:
        commands.add_parser(name, help=help_text, add_help=False)
    args = parser.parse_args(argv)
    if args.command == 'setup':
        from .setup import client_config
        _print_text(client_config(args.repo, args.client))
        return 0
    if args.command == 'save':
        result = save_checkpoint(args.repo, goal=args.goal, summary=args.summary,
                                 next_steps=args.next_steps, files=args.files,
                                 document=read_json(args.document) if args.document else None,
                                 expected_revision=args.expected_revision)
    elif args.command == 'resume':
        result = resume_checkpoint(args.repo)
    else:
        result = evaluate_checkpoint(args.repo, read_json(args.inputs))
    if args.command == 'resume' and args.format == 'markdown':
        _print_text(render_checkpoint(result))
    else:
        _print_json(result)
    return 2 if result['status'] in {'review_evidence', 'no_checkpoint', 'no_decision',
                                    'ask', 'need_input'} else 0


def cli():
    try:
        code = main()
    except (ValueError, OSError, TypeError, OverflowError, RuntimeError) as exc:
        print(f'forkgloss: {exc}', file=sys.stderr)
        code = 1
    sys.exit(code)


if __name__ == '__main__':
    cli()
