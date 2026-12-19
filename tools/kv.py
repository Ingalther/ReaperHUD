"""Tiny Valve KeyValues parser/writer that keeps order and [$PLATFORM] conditionals.

Node = list of [key, value, cond] where value is str or Node.
"""
import os
import re
import sys

_TOK = re.compile(r'//[^\n]*|"((?:[^"\\]|\\.)*)"|(\{)|(\})|(\[[^\]]*\])|([^\s{}"\[\]]+)')


def parse(text):
    if text.startswith('\ufeff'):   # a UTF-8 byte-order mark (an editor saved it so): not part of the first key
        text = text[1:]
    toks = []
    for m in _TOK.finditer(text):
        if m.group(0).startswith('//'):
            continue
        if m.group(1) is not None:
            toks.append(('s', m.group(1)))
        elif m.group(2):
            toks.append(('{', None))
        elif m.group(3):
            toks.append(('}', None))
        elif m.group(4):
            toks.append(('c', m.group(4)))
        else:
            toks.append(('s', m.group(5)))
    pos = 0

    def block():
        nonlocal pos
        out = []
        while pos < len(toks):
            t, v = toks[pos]
            pos += 1
            if t == '}':
                return out
            if t == 'c':
                if out:
                    out[-1][2] = v
                continue
            key = v
            if pos < len(toks) and toks[pos][0] == 'c':  # "key" [cond] { ... }
                cond = toks[pos][1]
                pos += 1
            else:
                cond = None
            if pos < len(toks) and toks[pos][0] == '{':
                pos += 1
                out.append([key, block(), cond])
            else:
                val = toks[pos][1] if pos < len(toks) else ''
                pos += 1
                ent = [key, val, cond]
                if pos < len(toks) and toks[pos][0] == 'c':
                    ent[2] = toks[pos][1]
                    pos += 1
                out.append(ent)
        return out

    return block()


def dump(node, depth=0):
    lines = []
    ind = '\t' * depth
    for key, val, cond in node:
        c = f' {cond}' if cond else ''
        if isinstance(val, list):
            lines.append(f'{ind}"{key}"{c}')
            lines.append(f'{ind}{{')
            lines.append(dump(val, depth + 1))
            lines.append(f'{ind}}}')
        elif key.startswith('#'):
            lines.append(f'{key} "{val}"')
        else:
            lines.append(f'{ind}"{key}"\t\t"{val}"{c}')
    return '\n'.join(l for l in lines if l != '')


# A panel the build expects can be missing from TF2's own files after a game update (Valve renames or drops one):
# then node is None. The helpers below treat that as "nothing to change" so the rest of the HUD still builds and
# installs; RK_STRICT=1 in the environment makes them fail instead (to catch a mistyped name while editing the build).
STRICT = os.environ.get('RK_STRICT') == '1'


CURRENT = [None]   # the file the build is laying out (build.ship_res), for the record below
_LAST = [None]     # the last name find() did not find
MISSING = []       # (file, panel, where in the build): what a change could not be made to, for the build's warning


def _none(node, record=False):
    """node is None (a panel find() did not find): in strict mode an error; with record (a change was to be made to it)
    it goes into MISSING, named by the find() that came back empty just before, as kv.setmany(kv.find(...)) does."""
    if node is not None:
        return False
    if STRICT:
        raise TypeError('kv: a panel the build expects is missing (node is None)')
    if record:
        f = sys._getframe(2)
        missing(_LAST[0] or '?', f'{os.path.basename(f.f_code.co_filename)}:{f.f_lineno}')
    return True


def missing(name, where=None):
    """Record a panel the build lays out but TF2's file no longer has (for code that checks for it itself)."""
    if where is None:
        f = sys._getframe(1)
        where = f'{os.path.basename(f.f_code.co_filename)}:{f.f_lineno}'
    entry = (CURRENT[0] or '?', name, where)
    if entry not in MISSING:
        MISSING.append(entry)


def take_missing():
    """What was recorded since the last call, and a clean slate."""
    out = list(MISSING)
    MISSING.clear()
    return out


def find(node, key):
    if _none(node):
        return None
    for ent in node:
        if ent[0].lower() == key.lower() and isinstance(ent[1], list):
            _LAST[0] = None
            return ent[1]
    _LAST[0] = key
    return None


def path(node, *keys):
    for k in keys:
        node = find(node, k)
        if node is None:
            return None
    return node


def get(node, key, default=None):
    if _none(node):
        return default
    for ent in node:
        if ent[0].lower() == key.lower() and not isinstance(ent[1], list) and ent[2] in (None, '[$WIN32]'):
            return ent[1]
    return default


def set(node, key, value):
    """Replace every variant of key (incl. _minmode/_lodef/_hidef and platform conditionals) with one plain value."""
    if _none(node, record=True):
        return
    kl = key.lower()
    variants = {kl, kl + '_minmode', kl + '_lodef', kl + '_hidef'}
    idx = None
    for i in range(len(node) - 1, -1, -1):
        if node[i][0].lower() in variants and not isinstance(node[i][1], list):
            idx = i
            del node[i]
    ent = [key, str(value), None]
    if idx is None:
        node.append(ent)
    else:
        node.insert(idx, ent)


def setmany(node, **kw):
    if _none(node, record=True):
        return
    for k, v in kw.items():
        set(node, k, v)


def remove(node, key):
    if _none(node, record=True):
        return
    node[:] = [e for e in node if e[0].lower() != key.lower()]


def add_block(node, name, entries, after=None):
    blk = [[k, v if isinstance(v, list) else str(v), None] for k, v in entries.items()]
    if _none(node, record=True):
        return blk          # built but not placed: the caller may still fill it in
    remove(node, name)
    node.append([name, blk, None])
    return blk


def walk(node):
    if _none(node):
        return
    for ent in node:
        yield ent
        if isinstance(ent[1], list):
            yield from walk(ent[1])


def root(path):
    """A KeyValues file's first block as (its key in lowercase, the block), e.g. a HUD's info.vdf ("reaper-hud",
    [["ui_version", "3", None]]); (None, None) when the file is missing or holds no block."""
    try:
        node = parse(open(path, encoding='utf-8', errors='replace').read())
    except (OSError, ValueError, IndexError, TypeError):
        return None, None
    for key, val, _ in node:
        if isinstance(val, list):
            return key.lower(), val
    return None, None
