"""Whose a file in a folder of the HUD is, for the steps that replace or delete one file of a known name (the kill
sound, MINE's config, unused textures) when they run on their own. In a build the player's files are not there at
all while it runs (build.hold_theirs holds them aside), and build.owned_files sorts whole folders the same way.

A file is the HUD's when the list of the HUD's files beside it names it (rk_built.txt in the project folder, kept by
the last build; rk_installed.txt in an installed copy, kept by the last install), or, with no list there yet, when
the repository ever shipped it (legacy_installed.txt), or when the version of the repository checked out there holds
it (shipped: update.bat fetches a new version with git before the build that lists its new files), or when its
content shows the HUD made it (`made`). Every
other file is the player's: kept, and kept beside the HUD's file as <name>.rk_yours where the HUD needs its name.
"""
import os
import shutil
import stat
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LISTS = ('rk_built.txt', 'rk_installed.txt')   # build.BUILT, build.MANIFEST
LEGACY = os.path.join(HERE, 'legacy_installed.txt')   # every file the repository shipped before those lists existed
UPDATER = 'update.bat' if os.name == 'nt' else './update.sh'   # what the messages tell the player to run


def key(rel):
    """A path as compared: '/' between folders, and in lowercase on Windows, where 'A' and 'a' name one file."""
    rel = rel.replace('\\', '/')
    return rel.lower() if os.name == 'nt' else rel


def delete_tree(path, must=False):
    """Deletes a folder that holds only the HUD's own files. Windows refuses to delete a file marked read-only: the mark
    goes first. What a program holds open stays; with must, that is an OSError."""
    def unmark(func, p, _):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            pass
    if os.name == 'nt':
        shutil.rmtree(path, **{'onexc' if sys.version_info >= (3, 12) else 'onerror': unmark})
    else:
        shutil.rmtree(path, ignore_errors=True)
    if must and os.path.lexists(path):
        raise OSError(f'{path} could not be deleted (a program has a file in it open)')


def place_in_custom(project, tf):
    """Where TF2 loads the project folder from: its own path when it is in tf/custom, the link's when it is kept
    elsewhere and linked there (a clone, on Linux most of all), or None when it is not in tf/custom at all."""
    if os.path.basename(os.path.dirname(project)).lower() == 'custom':
        return project
    custom, real = os.path.join(tf, 'custom'), os.path.realpath(project)
    try:
        names = sorted(os.listdir(custom))
    except OSError:
        return None
    return next((p for p in (os.path.join(custom, n) for n in names) if os.path.realpath(p) == real), None)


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
        raise OSError(f'{path} is damaged (it does not name info.vdf); delete it and run {UPDATER} again')
    return names


_SHIPPED = {}


def shipped(root):
    """The files the version of the repository checked out in root holds (git ls-tree of HEAD), as compared (key).
    update.bat and update.sh fetch a new version with git reset --hard before they build it, so a file the new version
    adds is there before any list names it; git put it there from the repository, so it is the HUD's (a player's file
    of that name would have been overwritten by git already). Empty when root is no git checkout or git cannot say (no
    git, a damaged .git, a timeout): then the lists decide alone, as before."""
    root = os.path.abspath(root)
    if root not in _SHIPPED:
        names = set()
        if os.path.lexists(os.path.join(root, '.git')):
            try:
                run = subprocess.run(['git', '-C', root, 'ls-tree', '-r', '-z', '--name-only', 'HEAD'],
                                     capture_output=True, timeout=120)
                if run.returncode == 0:
                    names = {key(p) for p in run.stdout.decode('utf-8', 'replace').split('\0') if p}
            except (OSError, subprocess.SubprocessError):
                pass
        _SHIPPED[root] = names
    return _SHIPPED[root]


def listed(root, rel):
    """True when the list of the HUD's files in root names rel (with no list there yet: the repository's own). OSError
    when a list is there but cannot be read, or is damaged."""
    lists = [read_list(os.path.join(root, n), whole=True) for n in LISTS]
    lists = [names for names in lists if names is not None]
    names = set().union(*lists) if lists else (read_list(LEGACY) or set())
    return key(rel) in names or key(rel) in shipped(root)


def is_hud(root, rel, made=None):
    """True when root/rel is the HUD's file (listed, or `made(path)` says its content is the HUD's)."""
    path = os.path.join(root, *rel.replace('\\', '/').split('/'))
    return listed(root, rel) or bool(made and made(path))


def backup_number(base, name):
    """Which backup of base `name` is (paths, as compared): 1 for base itself, n for base and n written as next_name
    writes it (2, 3... in ASCII digits, no leading zero), None for any other name: exactly the names given out. Base
    and 0, 1, 02, '²', 'old', '2.bak'... is not one of them, and is left as it is. The one rule for the names given
    out (next_name) and the list of them shown (blackwall.own_killsound_hint). (A file's name has at most 255
    characters, so int() always reads the number.)"""
    k, n = key(base), key(name)
    if not n.startswith(k):
        return None
    rest = n[len(k):]
    if not rest:
        return 1
    return int(rest) if rest.isascii() and rest.isdigit() and rest[0] != '0' and rest != '1' else None


def next_name(base, names):
    """The name a new backup of base gets among `names` (paths, as compared): base itself when none of them is a backup
    of it (backup_number), else base and one past the highest number. The newest is so always the highest number,
    also after one in the middle was renamed back by hand (its number is not given out again), and a list of them can
    name the latest (blackwall.own_killsound_hint). Every backup of the player's that a build or an install keeps gets
    its name this way (backup_name; build.install_copy)."""
    top = max((b for b in (backup_number(base, n) for n in names) if b is not None), default=0)
    return base if top == 0 else f'{base}{top + 1}'


def backup_name(path, taken=()):
    """next_name in the folder itself, for a file of the player's kept beside the HUD's (<name>.rk_yours...): a name
    that overwrites nothing there (nor one in `taken`, names already given out, as compared). OSError when the folder
    cannot be listed: the highest number there is not known then, and none is guessed (the caller keeps the file where
    it is safe and says so)."""
    folder = os.path.dirname(path)
    names = [os.path.join(folder, n) for n in os.listdir(folder or '.')]
    out = next_name(path, names + list(taken))
    n = backup_number(path, out) + 1
    while os.path.lexists(out) or key(out) in taken:   # never over a file, whatever the listing said
        out, n = f'{path}{n}', n + 1
    return out


def free_name(path, taken=()):
    """path itself when nothing is there, else path2, path3...: a name that overwrites nothing (nor one in `taken`,
    names already given out, as compared), for a file whose number means nothing (a part moved out of the way, a copy
    about to be deleted). A backup of the player's gets backup_name."""
    out, n = path, 2
    while os.path.lexists(out) or key(out) in taken:
        out, n = f'{path}{n}', n + 1
    return out


def make_room(root, rel, made=None):
    """Before the HUD writes root/rel: a file of the player's there is moved beside it as <name>.rk_yours (backup_name),
    so the HUD's write overwrites nothing of theirs. Returns that new path, or None when nothing had to move. OSError
    (the folder cannot be listed, the file is held open): nothing was moved, and the HUD must not write there."""
    path = os.path.join(root, *rel.replace('\\', '/').split('/'))
    if not os.path.lexists(path) or is_hud(root, rel, made):
        return None
    to = backup_name(path + '.rk_yours')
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
