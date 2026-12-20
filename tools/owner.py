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


def free_name(path, taken=()):
    """path itself when nothing is there, else path2, path3...: a name that overwrites nothing (nor one in `taken`,
    names already given out, as compared)."""
    out, n = path, 2
    while os.path.lexists(out) or key(out) in taken:
        out = f'{path}{n}'
        n += 1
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
