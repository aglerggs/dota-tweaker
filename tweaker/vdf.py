"""Мини-парсер формата Valve KeyValues (VDF).

Узел — список пар [ключ, значение], значение — строка или вложенный узел.
Список, а не dict, чтобы не терять дубликаты ключей при перезаписи
localconfig.vdf.
"""
import re

_TOKEN_RE = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])|(//[^\n]*)|([^\s{}"]+)')
_UNESCAPE = {"\\": "\\", '"': '"', "n": "\n", "t": "\t"}


def _unescape(s):
    return re.sub(r"\\(.)", lambda m: _UNESCAPE.get(m.group(1), "\\" + m.group(1)), s)


def _escape(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")


def loads(text):
    root = []
    stack = [root]
    key = None
    for m in _TOKEN_RE.finditer(text):
        quoted, brace, comment, bare = m.groups()
        if comment is not None:
            continue
        if brace == "{":
            if key is None:
                raise ValueError("VDF: '{' без ключа")
            node = []
            stack[-1].append([key, node])
            stack.append(node)
            key = None
        elif brace == "}":
            if len(stack) == 1:
                raise ValueError("VDF: лишняя '}'")
            stack.pop()
            key = None
        else:
            if quoted is None and bare.startswith("[") and bare.endswith("]"):
                continue  # условия вида [$WIN32]
            tok = _unescape(quoted) if quoted is not None else bare
            if key is None:
                key = tok
            else:
                stack[-1].append([key, tok])
                key = None
    if len(stack) != 1:
        raise ValueError("VDF: не закрыты скобки")
    return root


def dumps(node, indent=0):
    out = []
    tabs = "\t" * indent
    for k, v in node:
        if isinstance(v, list):
            out.append(f'{tabs}"{_escape(k)}"\n{tabs}{{\n{dumps(v, indent + 1)}{tabs}}}\n')
        else:
            out.append(f'{tabs}"{_escape(k)}"\t\t"{_escape(v)}"\n')
    return "".join(out)


def get(node, key):
    kl = key.lower()
    for k, v in node:
        if k.lower() == kl:
            return v
    return None


def set(node, key, value):  # noqa: A001
    kl = key.lower()
    for pair in node:
        if pair[0].lower() == kl:
            pair[1] = value
            return
    node.append([key, value])


def delete(node, key):
    kl = key.lower()
    node[:] = [p for p in node if p[0].lower() != kl]


def path(node, keys, create=False):
    cur = node
    for k in keys:
        nxt = get(cur, k)
        if not isinstance(nxt, list):
            if not create:
                return None
            nxt = []
            set(cur, k, nxt)
        cur = nxt
    return cur
