"""Whose a file in a folder of the HUD is, for the steps that replace or delete one file of a known name (the kill
sound, MINE's config, unused textures) when they run on their own. In a build the player's files are not there at
all while it runs (build.hold_theirs holds them aside), and build.owned_files sorts whole folders the same way.

A file is the HUD's when the list of the HUD's files beside it names it (rk_built.txt in the project folder, kept by
the last build; rk_installed.txt in an installed copy, kept by the last install), or, with no list there yet, when
the repository ever shipped it (legacy_installed.txt), or when its content shows the HUD made it (`made`). Every
other file is the player's: kept, and kept beside the HUD's file as <name>.rk_yours where the HUD needs its name.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
LISTS = ('rk_built.txt', 'rk_installed.txt')   # build.BUILT, build.MANIFEST
LEGACY = os.path.join(HERE, 'legacy_installed.txt')   # every file the repository shipped before those lists existed


def key(rel):
    """A path as compared: '/' between folders, and in lowercase on Windows, where 'A' and 'a' name one file."""
    rel = rel.replace('\\', '/')
    return rel.lower() if os.name == 'nt' else rel


def read_list(path, whole=False):
    """The paths a list names (one a line; '#' starts a note), as compared (key); None when there is no list. A list
    that is there but cannot be read (a program holds it open) raises OSError: taken for none, it would turn the
    player's files into the HUD's. whole: a list of an install or a build, which always names info.vdf; one that does
    not is damaged (emptied, cut short), and raises OSError too."""
    if not os.path.lexists(path):
        return None
    with open(path, encoding='utf-8-sig', errors='replace') as f:
        names = {key(l.strip()) for l in f if l.strip() and not l.startswith('#')}
    if whole and key('info.vdf') not in names:
        raise OSError(f'{path} is damaged (it does not name info.vdf); delete it and run update.bat again')
    return names


def listed(root, rel):
    """True when the list of the HUD's files in root names rel (with no list there yet: the repository's own). OSError
    when a list is there but cannot be read, or is damaged."""
    lists = [read_list(os.path.join(root, n), whole=True) for n in LISTS]
    lists = [names for names in lists if names is not None]
    names = set().union(*lists) if lists else (read_list(LEGACY) or set())
    return key(rel) in names


def is_hud(root, rel, made=None):
    """True when root/rel is the HUD's file (listed, or `made(path)` says its content is the HUD's)."""
    path = os.path.join(root, *rel.replace('\\', '/').split('/'))
    return listed(root, rel) or bool(made and made(path))


def next_name(base, names):
    """The name a new backup of base gets among `names` (paths, as compared): base itself when none of them is base or
    base and a number (base2, base3...), else base and one past the highest number. The newest is so always the
    highest number, also after one in the middle was renamed back by hand (its number is not given out again), and a
    list of them can name the latest (blackwall.own_killsound_hint). Every backup of the player's that a build or an
    install keeps gets its name this way (free_name; build.install_copy)."""
    k, top = key(base), 0
    for n in map(key, names):
        if n.startswith(k) and (n == k or n[len(k):].isdigit()):
            top = max(top, int(n[len(k):] or 1))
    return base if top == 0 else f'{base}{top + 1}'


def free_name(path, taken=()):
    """next_name in the folder itself: a name that overwrites nothing there (nor one in `taken`, names already given
    out, as compared)."""
    folder = os.path.dirname(path)
    try:
        names = [os.path.join(folder, n) for n in os.listdir(folder or '.')]
    except OSError:   # not listed: the loop below still overwrites nothing
        names = []
    out = next_name(path, names + list(taken))
    n = int(out[len(path):] or 1) + 1
    while os.path.lexists(out) or key(out) in taken:   # never over a file, whatever the listing said
        out, n = f'{path}{n}', n + 1
    return out


def make_room(root, rel, made=None):
    """Before the HUD writes root/rel: a file of the player's there is moved beside it as <name>.rk_yours (a free name),
    so the HUD's write overwrites nothing of theirs. Returns that new path, or None when nothing had to move."""
    path = os.path.join(root, *rel.replace('\\', '/').split('/'))
    if not os.path.lexists(path) or is_hud(root, rel, made):
        return None
    to = free_name(path + '.rk_yours')
    os.rename(path, to)
    return to


def made_with_header(header):
    """`made` for a text file the HUD writes with a first line of its own (all its versions did)."""
    def made(path):
        try:
            with open(path, 'rb') as f:
                return f.read(len(header)) == header
        except OSError:
            return False
    return made
