"""An experimental text projection of Forkgloss predicate expressions."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from handoff import MAX, VERSIONS, expression, nat, require

SYMBOLS = {'lt': '<', 'le': '<=', 'add': '+', 'mul': '*'}
PRECEDENCE = {'lt': 1, 'le': 1, 'add': 2, 'mul': 3}
TOKEN = re.compile(r'[ \t\r\n]+|<=|[+*()]|[0-9]+|[a-z][a-z0-9_]*|.', re.DOTALL)
IDENTIFIER = re.compile(r'[a-z][a-z0-9_]{0,39}')


def format_predicate(tree, types, version='handoff/0.1'):
    require(version in VERSIONS, 'unsupported version')
    if expression(tree, types, version=version)[0] != 'bool':
        raise ValueError('expected a Boolean predicate')

    def render(node, minimum):
        op, arg, *tail = node
        if op == 'lit':
            return str(nat(arg))
        if op == 'var':
            return arg
        if op in ('sum', 'count'):
            return f'{op}({arg})'
        priority = PRECEDENCE[op]
        # Right children of equal precedence need parentheses to preserve the exact tree.
        result = f'{render(arg, priority)} {SYMBOLS[op]} {render(tail[0], priority + 1)}'
        return f'({result})' if priority < minimum else result

    return render(tree, 0)


class Parser:
    def __init__(self, source):
        self.tokens = (m[0] for m in TOKEN.finditer(source) if m[0][0] not in ' \t\r\n')
        self.token = next(self.tokens, None)

    def take(self, expected):
        if self.token != expected:
            raise ValueError(f'expected {expected!r}, got {self.token!r}')
        self.token = next(self.tokens, None)

    def number_or_name(self, depth):
        token = self.token
        if token == '(':
            if depth >= 24:
                raise ValueError('too many nested parentheses')
            self.take('(')
            node = self.arithmetic(0, depth + 1)
            self.take(')')
            return node
        if token and token.isascii() and token.isdecimal():
            if len(token) > 10 or (len(token) > 1 and token.startswith('0')) or int(token) > MAX:
                raise ValueError('invalid integer literal')
            self.take(token)
            return ['lit', int(token)]
        if token is None or not IDENTIFIER.fullmatch(token):
            raise ValueError('expected a name or nonnegative integer')
        self.take(token)
        if token in ('sum', 'count') and self.token == '(':
            self.take('(')
            name = self.token
            if name is None or not IDENTIFIER.fullmatch(name):
                raise ValueError('expected an array name')
            self.take(name)
            self.take(')')
            return [token, name]
        return ['var', token]

    def arithmetic(self, level, depth):
        if level == 2:
            return self.number_or_name(depth)
        op = ('add', 'mul')[level]
        left = self.arithmetic(level + 1, depth)
        while self.token == SYMBOLS[op]:
            self.take(SYMBOLS[op])
            left = [op, left, self.arithmetic(level + 1, depth)]
        return left


def parse_predicate(source, types, version='handoff/0.1'):
    require(version in VERSIONS, 'unsupported version')
    if not isinstance(source, str):
        raise ValueError('expected predicate text')
    parser = Parser(source)
    left = parser.arithmetic(0, 0)
    comparator = 'lt' if parser.token == '<' else 'le'
    parser.take(SYMBOLS[comparator])
    right = parser.arithmetic(0, 0)
    if parser.token is not None:
        raise ValueError('unexpected trailing token')
    tree = [comparator, left, right]
    expression(tree, types, version=version)
    return tree
