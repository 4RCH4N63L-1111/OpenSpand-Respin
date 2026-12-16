"""Minimal KiCad S-expression parser / writer.

Atoms are kept as Python str; quoted strings are wrapped in the Q class so they
round-trip with their quotes.  Lists are Python lists.
"""
import re


class Q(str):
    """A quoted string atom."""


_tok = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))', re.S)


def parse(text):
    stack = [[]]
    pos = 0
    n = len(text)
    while pos < n:
        m = _tok.match(text, pos)
        if not m:
            if text[pos:].strip() == "":
                break
            raise ValueError("parse error at %d: %r" % (pos, text[pos:pos + 40]))
        pos = m.end()
        if m.group(1):
            stack.append([])
        elif m.group(2):
            done = stack.pop()
            stack[-1].append(done)
        elif m.group(3) is not None:
            stack[-1].append(Q(m.group(3).replace('\\"', '"').replace("\\\\", "\\")))
        else:
            stack[-1].append(m.group(4))
    return stack[0][0]


def _atom(a):
    if isinstance(a, Q):
        return '"' + a.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    return str(a)


def dump(node, indent=0):
    if not isinstance(node, list):
        return _atom(node)
    if all(not isinstance(x, list) for x in node):
        return "(" + " ".join(_atom(x) for x in node) + ")"
    tabs = "\t" * (indent + 1)
    out = "("
    first = True
    for x in node:
        if isinstance(x, list):
            out += "\n" + tabs + dump(x, indent + 1)
        else:
            out += ("" if first else " ") + _atom(x)
        first = False
    return out + "\n" + "\t" * indent + ")"


def head(node):
    return node[0] if isinstance(node, list) and node else None


def find(node, name):
    for x in node:
        if head(x) == name:
            return x
    return None


def findall(node, name):
    return [x for x in node if head(x) == name]


def prop(sym, name):
    for x in findall(sym, "property"):
        if x[1] == name:
            return x
    return None
