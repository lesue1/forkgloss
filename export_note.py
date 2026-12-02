"""Compatibility entry point for installed Forkgloss portable notes."""
from forkgloss_workflow.notes import (
    _read_portable, check_document, cli, fenced, inspect_note, main,
    normalized_lines, note_hash, readable, recover, render,
)


if __name__ == '__main__':
    cli()
