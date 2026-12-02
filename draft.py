"""Compatibility entry point for the installed Forkgloss draft workflow."""
from forkgloss_workflow.draft import cli, main, pack_draft, patch_hash, read_json, review


if __name__ == '__main__':
    cli()
