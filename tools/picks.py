"""HUD Settings picks that take effect through update.bat, the kill sound's way (blackwall.killsound_choice).

A menu cannot change the HUD's files, so each card runs host_writeconfig <mark><value>: the game writes its settings
to cfg/<mark><value>.cfg in TF2's folder. The build finds the newest such file, keeps the value in <store> beside the
HUD (for the builds after it) and deletes the marks. With no mark and no store, the default.

Reading and keeping are two steps: take() only reads (every reader of marks: these settings, the HUD crosshair, the
kill sound, the crosshair SAVE), and commit() writes every store and only then deletes the marks, once build.main has
saved what the picks still have to change in TF2 (its PENDING list). A stop anywhere before leaves every mark in
place, so the next update reads the same picks again.
"""
import os
import re
import stat
import tempfile

# setting: (mark, store, values, default)
SETTINGS = {
    'spread': ('rk_spread_', 'rk_spread.txt', ('close', 'wide', 'corners', 'cornersplus'), 'close'),       # health and ammo cards
    'xhsize': ('rk_xhsize_', 'rk_xhsize.txt', ('s', 'm', 'l'), 'm'),                      # the HUD's crosshair
    'flatline': ('rk_flatline_', 'rk_flatline.txt', ('off', 'on'), 'off'),                 # the death screen
    'cardsize': ('rk_cardsize_', 'rk_cardsize.txt', ('s', 'm', 'l'), 'm'),                # health and ammo cards' size
    'tidsize': ('rk_tidsize_', 'rk_tidsize.txt', ('m', 'l', 'xl'), 'm'),                # the target ID's size
    'lowhp': ('rk_lowhp_', 'rk_lowhp.txt', ('on', 'off'), 'on'),                         # the low-health glitch
    'tidbg': ('rk_tidbg_', 'rk_tidbg.txt', ('see', 'glass', 'solid'), 'see'),             # the target ID's card
    'hpbar': ('rk_hpbar_', 'rk_hpbar.txt', ('classic', 'pillar'), 'pillar'),              # the health card's bar
    'panels': ('rk_panels_', 'rk_panels.txt', ('solid', 'glass'), 'solid'),               # cards, buildings, scoreboard
    'xhoutline': ('rk_xhoutline_', 'rk_xhoutline.txt', ('dark', 'grey', 'light'), 'dark'),  # the HUD crosshair's edge
    'objsize': ('rk_objsize_', 'rk_objsize.txt', ('s', 'm', 'l'), 'm'),           # the payload track, the points
}
GLASS_A = 150   # PANELS: GLASS, the cards' and pages' alpha (SOLID: as drawn)
STALE = 'rk_marks_read.txt'   # beside the stores: marks an earlier build read but could not delete (commit)
_cache = {}
_fresh = set()  # the settings picked since the last build (their value came from a mark)
_stores = {}    # store: text, the picks read this build, written by commit() (of the folder the store is in)
_used = {}      # mark: the folder of the stores its pick goes to; deleted by commit() once those stores are written
_stale = {}     # folder of the stores: the marks noted in its STALE file


def load(root, tf):
    """Read every pick at the start of a build (and print it). Nothing is written yet: commit()."""
    _cache.clear()
    _fresh.clear()
    _stores.clear()
    _used.clear()
    _stale.clear()
    for name in SETTINGS:
        _read(name, root, tf)


def _ident(path):
    """What a mark is: its name, size and time. A card clicked again writes the file anew (another time)."""
    st = os.stat(path)
    return f'{os.path.basename(path).lower()}\t{st.st_size}\t{st.st_mtime_ns}'


def noted(path, root):
    """True when the mark at path was read by an earlier build already (its pick is kept) and only stayed because it
    could not be deleted then (STALE in root): not a new pick."""
    root = os.path.abspath(root)
    if root not in _stale:
        try:
            _stale[root] = {l.rstrip('\r\n') for l in open(os.path.join(root, STALE), encoding='utf-8',
                                                          errors='replace') if l.strip()}
        except OSError:
            _stale[root] = set()
    try:
        return _ident(path) in _stale[root]
    except OSError:
        return False


def keep(store, text):
    """A pick to be kept in `store` by commit() of the folder it is in."""
    _stores[os.path.abspath(store)] = text


def used(path, root):
    """A mark (or the crosshair SAVE) whose pick is read for the stores in root: commit(root) deletes it once every
    pick there is kept."""
    _used[path] = os.path.abspath(root)


def take(tf, mark, values, store):
    """The pick HUD Settings left for one setting since the last build, for every reader of marks (these settings, the
    HUD crosshair, the kill sound): the newest tf/cfg/<mark><value>.cfg whose value is one of `values` is returned,
    to be kept in `store` by commit(), which then deletes the marks of known values. A file that only starts like a
    mark (a player's own rk_spread_notes.bak), or has a value this version does not know (rk_spread_personal.cfg, a
    newer version's mark), is not one of its marks: it stays, and the pick kept from before stays too. A mark an
    earlier build read but could not delete (noted) is no new pick: it only goes again. Returns (value, fresh): fresh
    when it came from a mark."""
    cfg = os.path.join(tf, 'cfg') if tf else None
    root = os.path.dirname(os.path.abspath(store))
    marks = []
    if cfg and os.path.isdir(cfg):
        shape = re.compile(re.escape(mark) + r'([a-z0-9_]+)\.cfg$', re.I)
        for f in os.listdir(cfg):
            m = shape.match(f)
            full = os.path.join(cfg, f)
            if m and os.path.isfile(full):
                try:
                    marks.append((os.path.getmtime(full), m.group(1).lower(), full))
                except OSError:
                    continue
    marks.sort()
    for _, value, path in marks:
        if value in values:
            used(path, root)
    newest = next((value for _, value, path in reversed(marks) if value in values and not noted(path, root)), None)
    if newest is not None:
        keep(store, newest + '\n')
        return newest, True
    if os.path.isfile(store):
        try:
            kept = open(store, encoding='utf-8', errors='replace').read().strip().lower()
        except OSError:
            kept = None
        if kept in values:
            return kept, False
    return None, False


def commit(root):
    """Keeps every pick read for the stores in root (this build's), and only then deletes the marks they came from: a
    stop on the way leaves the marks, so the next update reads the same picks. Raises OSError when a store cannot be
    written (no mark is deleted then). A mark that cannot be deleted (a program holds it open) is noted in STALE, so
    the next update does not take it for a new pick; returns those, [(path, error)]."""
    root = os.path.abspath(root)
    for store in [s for s in _stores if os.path.dirname(s) == root]:
        write_store(store, _stores[store])
        del _stores[store]
    stuck = []
    for path in [p for p, r in _used.items() if r == root]:
        del _used[path]
        if not os.path.lexists(path):
            continue
        try:
            os.remove(path)
        except OSError:
            try:   # read-only (Windows refuses to delete those): writable first
                os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
                os.remove(path)
            except OSError as e:
                stuck.append((path, e))
    note = os.path.join(root, STALE)
    idents = []
    for path, _ in stuck:
        try:
            idents.append(_ident(path))
        except OSError:
            pass
    try:
        if idents:
            write_store(note, '\n'.join(idents) + '\n')
        elif os.path.isfile(note):
            os.remove(note)
    except OSError as e:
        stuck = [(p, f'{err}; and {STALE} could not be written ({e}), so the next update reads it again')
                 for p, err in stuck]
    _stale.pop(root, None)
    return stuck


def get(name):
    """The value picked for `name` (its default when the build has not read the picks, as in the previews)."""
    return _cache.get(name, SETTINGS[name][3])


def _read(name, root, tf):
    mark, store_name, values, default = SETTINGS[name]
    pick, is_fresh = take(tf, mark, values, os.path.join(root, store_name))
    if is_fresh:
        _fresh.add(name)
    pick = pick if pick in values else default
    _cache[name] = pick
    return pick


def write_store(path, text):
    """A small file of the HUD's (a kept pick, the pending list, a build's list of its files) written whole: into a
    temporary file of its own beside it (a fresh name, so no other file is overwritten and two runs never share one),
    closed, then swapped in. The file is the old one or the new one, never half of one. Raises when it cannot be
    written: the old file stays and the temporary one goes."""
    path = os.path.realpath(path)   # a link (a player's own setup) stays one: the file it points at is replaced
    folder, name = os.path.split(path)
    fd, tmp = tempfile.mkstemp(prefix=name + '.', suffix='.tmp', dir=folder)
    try:
        if isinstance(text, bytes):
            with os.fdopen(fd, 'wb') as f:
                f.write(text)
        else:   # surrogateescape: a path in it that is not valid UTF-8 (Linux) goes back as it came
            with os.fdopen(fd, 'w', encoding='utf-8', errors='surrogateescape') as f:
                f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def fresh(name):
    """True when `name` was picked in HUD Settings since the last build."""
    return name in _fresh


def command(name, value):
    """The card's command: the mark the build reads."""
    return f'engine host_writeconfig {SETTINGS[name][0]}{value}'
