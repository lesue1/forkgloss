"""Freeze a held-out case before publishing a model answer. Uses only the standard library."""
import argparse
import hmac
import os
from pathlib import Path
import re
import secrets
import sys

TAG = b'forkgloss/held-out-case/v1\0'
PREFIX = 'fgcase1:'


def commitment(case, opening):
    if len(opening) != 32:
        raise ValueError('the private opening must contain exactly 32 bytes')
    digest = hmac.new(opening, TAG, 'sha256')
    with case.open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return PREFIX + digest.hexdigest()


def seal(case, path):
    def private_file(name, flags):
        return os.open(name, flags, 0o600)

    opening = secrets.token_bytes(32)
    receipt = commitment(case, opening)
    with open(path, 'xb', opener=private_file) as stream:
        stream.write(opening)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    create = actions.add_parser('seal', help='create a new private opening and print a public commitment')
    verify = actions.add_parser('verify', help='check the revealed file against a previously recorded commitment')
    for command in (create, verify):
        command.add_argument('case', type=Path, help='original file, compared byte for byte')
        command.add_argument('opening', type=Path, help='private 32-byte opening file')
    verify.add_argument('receipt', help='published fgcase1:… value')
    args = parser.parse_args()
    if args.action == 'seal':
        print(seal(args.case, args.opening))
        return 0
    if re.fullmatch(PREFIX + r'[0-9a-f]{64}', args.receipt) is None:
        raise ValueError('expected fgcase1: followed by 64 lowercase hexadecimal digits')
    actual = commitment(args.case, args.opening.read_bytes())
    if hmac.compare_digest(actual, args.receipt):
        print('verified')
        return 0
    print('mismatch')
    return 2


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(str(error))
