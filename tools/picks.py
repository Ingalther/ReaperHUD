"""HUD Settings picks that take effect through update.bat, the kill sound's way (blackwall.killsound_choice).

A menu cannot change the HUD's files, so each card runs host_writeconfig <mark><value>: the game writes its settings
to cfg/<mark><value>.cfg in TF2's folder. The build finds the newest such file, keeps the value in <store> beside the
HUD (for the builds after it) and deletes the marks. With no mark and no store, the default.

Reading and keeping are two steps: take() only reads (every reader of marks: these settings, the HUD crosshair, the
kill sound, the crosshair SAVE), and commit() writes every store and only then deletes the marks, once build.main has
saved what the picks still have to change in TF2 (its PENDING list). A stop anywhere before leaves every mark in
place, so the next update reads the same picks again.
"""
import hashlib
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
    'objsize': ('rk_objsize_', 'rk_objsize.txt', ('s', 'm', 'l'), 'm'),           # the payload track, the points
    'respawnsize': ('rk_respawnsize_', 'rk_respawnsize.txt', ('s', 'm', 'l'), 'm'),  # the "Respawn in" card
    'speedo': ('rk_speedo_', 'rk_speedo.txt', ('off', 'on'), 'off'),              # the speed under the crosshair
}
# settings an earlier version had: (mark, store, values). Nothing reads what they left; clear_retired deletes it
RETIRED = (('rk_xhoutline_', 'rk_xhoutline.txt', ('dark', 'grey', 'light')),)   # 1.4.6: the HUD crosshair's OUTLINE
GLASS_A = 150   # PANELS: GLASS, the cards' and pages' alpha (SOLID: as drawn)


def panel_a(solid):
    """A panel's fill alpha: `solid` as drawn, or with HUD Settings' PANELS: GLASS the glass alpha (GLASS_A), so the
    scene shows through it. One rule for every panel GLASS reaches; SOLID builds are as before."""
    return GLASS_A if get('panels') == 'glass' else solid


STALE = 'rk_marks_read.txt'   # beside the stores: marks an earlier build read but could not delete (commit)
_cache = {}
_fresh = set()  # the settings picked since the last build (their value came from a mark)
_stores = {}    # store: text, the picks read this build, written by commit() (of the folder the store is in)
_used = {}      # mark: (the folder of the stores its pick goes to, its signature when read), for commit()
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


def signature(path, data=None):
    """What a mark is as it was read: its size, time and content (data: the bytes, when read already). A card clicked
    again writes it anew; commit() deletes a mark only while it is still the one read."""
    st = os.stat(path)
    if data is None:
        with open(path, 'rb') as f:
            data = f.read()
    return st.st_size, st.st_mtime_ns, hashlib.sha1(data).hexdigest()


def count(text):
    """A whole number of a file of the HUD's that a player or a damaged disk may have changed (a size, a time in ns):
    at most 20 ASCII digits, or None. Anything else ('²', a sign, 4,500 digits, which int() refuses) is never read as
    one, and the line it is in is skipped."""
    return int(text) if text.isascii() and text.isdigit() and len(text) <= 20 else None


def _stale_of(root):
    """STALE in root: {mark's path, as compared: (size, time, content's SHA-1 or None)}, the marks an earlier build read
    and kept the pick of, but could not delete. A damaged line is skipped (count); the others are read. OSError when
    the file is there but cannot be read (which marks are new is not guessed)."""
    if root not in _stale:
        out = {}
        path = os.path.join(root, STALE)
        if os.path.lexists(path):
            with open(path, encoding='utf-8', errors='surrogateescape') as f:
                for line in f:
                    parts = line.rstrip('\r\n').split('\t')
                    size, time = (count(parts[1]), count(parts[2])) if len(parts) in (3, 4) else (None, None)
                    if size is not None and time is not None:
                        out[os.path.normcase(os.path.abspath(parts[0]))] = (size, time,
                                                                            parts[3] if len(parts) == 4 else None)
        _stale[root] = out
    return _stale[root]


def noted(path, root, sig=None):
    """True when the mark at path is one an earlier build read already (its pick is kept) and only stayed because it
    could not be deleted then (STALE in root): the same size, time and content, so no new pick. sig: its signature,
    when worked out already; one that cannot be worked out (the file cannot be read) is no proof: False."""
    want = _stale_of(os.path.abspath(root)).get(os.path.normcase(os.path.abspath(path)))
    if want is None:
        return False
    try:
        sig = sig or signature(path)
    except OSError:
        return False
    return sig[:2] == want[:2] and (want[2] is None or sig[2] == want[2])


def keep(store, text):
    """A pick to be kept in `store` by commit() of the folder it is in."""
    _stores[os.path.abspath(store)] = text


def used(path, root, sig=None):
    """A mark (or the crosshair SAVE) whose pick is read for the stores in root: commit(root) deletes it once every pick
    there is kept, if it is still as it was read (sig: its signature then)."""
    _used[path] = (os.path.abspath(root), sig)


def take(tf, mark, values, store):
    """The pick HUD Settings left for one setting since the last build, for every reader of marks (these settings, the
    HUD crosshair, the kill sound): the newest tf/cfg/<mark><value>.cfg whose value is one of `values` is returned,
    to be kept in `store` by commit(), which then deletes the marks of known values read (each only if it is still as
    it was read). A file that only starts like a mark (a player's own rk_spread_notes.bak), or has a value this version
    does not know (rk_spread_personal.cfg, a newer version's mark), is not one of its marks: it stays, and the pick kept
    from before stays too. A mark an earlier build read but could not delete (noted) is no new pick: it only goes
    again; one that cannot be read now waits for the next update. Returns (value, fresh): fresh when it came from a
    mark. OSError when the store or STALE is there but cannot be read."""
    cfg = os.path.join(tf, 'cfg') if tf else None
    root = os.path.dirname(os.path.abspath(store))
    marks = []
    if cfg and os.path.isdir(cfg):
        shape = re.compile(re.escape(mark) + r'([a-z0-9_]+)\.cfg$', re.I)
        for f in os.listdir(cfg):
            m = shape.match(f)
            full = os.path.join(cfg, f)
            if m and m.group(1).lower() in values and os.path.isfile(full):
                try:
                    sig = signature(full)
                except OSError:
                    continue
                marks.append((sig[1], m.group(1).lower(), full, sig))
    marks.sort()
    for _, value, path, sig in marks:
        used(path, root, sig)
    newest = next((value for _, value, path, sig in reversed(marks) if not noted(path, root, sig)), None)
    if newest is not None:
        keep(store, newest + '\n')
        return newest, True
    if os.path.isfile(store):
        with open(store, encoding='utf-8', errors='replace') as f:
            kept = f.read().strip().lower()
        if kept in values:
            return kept, False
    return None, False


def commit(root):
    """Keeps every pick read for the stores in root (this build's), and only then deletes the marks they came from: a
    stop on the way leaves the marks, so the next update reads the same picks. A mark written anew since it was read
    stays (a new pick, for the next update). Raises OSError when a store cannot be written (no mark is deleted then).

    A mark still as it was read but that cannot be deleted (a program holds it open) is noted in STALE with what it was
    (its size, time and content), so the next update does not take it for a new pick. One that cannot even be read
    now is noted only if its size and time are still those read (with the content that was read: a file written anew
    in the same size and second is then told apart by its content next time); otherwise it is a new one, left for the
    next update. Notes from before stay while their mark is there as it was. Returns the marks left, [(path, error)]."""
    root = os.path.abspath(root)
    for store in [s for s in _stores if os.path.dirname(s) == root]:
        write_store(store, _stores[store])
        del _stores[store]
    stuck, gone, new_notes = [], set(), {}
    for path, (_, sig) in [(p, v) for p, v in _used.items() if v[0] == root]:
        del _used[path]
        key = os.path.normcase(os.path.abspath(path))
        if not os.path.lexists(path):
            gone.add(key)
            continue
        try:
            now = signature(path)
        except OSError as e:   # cannot be read now: still the one read (its size and time), or a new one?
            try:
                st = os.stat(path)
                if sig is not None and (st.st_size, st.st_mtime_ns) == sig[:2]:
                    new_notes[key] = sig
            except OSError:
                pass
            stuck.append((path, e))
            continue
        if sig is not None and now != sig:
            continue   # written anew since it was read: a new pick, for the next update
        try:
            os.remove(path)
        except OSError:
            try:   # read-only (Windows refuses to delete those): writable first
                os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
                os.remove(path)
            except OSError as e:
                new_notes[key] = now
                stuck.append((path, e))
                continue
        gone.add(key)
    try:
        notes = dict(_stale_of(root))
    except OSError as e:
        return [(p, f'{err}; and {STALE} could not be read ({e}), so the next update may read it again')
                for p, err in stuck]
    for p in list(notes):   # noted before: kept while the mark is there in the same size and time
        try:
            st = os.stat(p)
            if p in gone or (st.st_size, st.st_mtime_ns) != notes[p][:2]:
                del notes[p]
        except OSError:
            del notes[p]
    notes.update(new_notes)
    note = os.path.join(root, STALE)
    try:
        if notes:
            write_store(note, ''.join('\t'.join([p, str(n[0]), str(n[1])] + ([n[2]] if n[2] else [])) + '\n'
                                      for p, n in sorted(notes.items())))
        elif os.path.lexists(note):
            os.remove(note)
    except OSError as e:
        stuck = [(p, f'{err}; and {STALE} could not be written ({e}), so the next update reads it again')
                 for p, err in stuck]
    _stale.pop(root, None)
    return stuck


def clear_retired(root, tf):
    """Deletes what a setting that is gone (RETIRED) left: its store in root and its marks in TF2's cfg folder, each by
    its full name. One that cannot be deleted now does no harm and goes with a later update."""
    for mark, store, values in RETIRED:
        for path in [os.path.join(root, store)] + ([os.path.join(tf, 'cfg', f'{mark}{v}.cfg') for v in values]
                                                   if tf else []):
            try:
                os.remove(path)
            except OSError:
                pass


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


class Changed(OSError):
    """write_store's `expect` did not hold: another program wrote the file while it was being written over."""


def write_store(path, text, expect=None):
    """A small file of the HUD's (a kept pick, the pending list, a build's list of its files) written whole: into a
    temporary file of its own beside it (a fresh name, so no other file is overwritten and two runs never share one),
    closed, then swapped in. The file is the old one or the new one, never half of one. Raises when it cannot be
    written: the old file stays and the temporary one goes.

    expect: the bytes the file has to hold still when it is swapped (a file another program writes too, TF2's config:
    the new content was made from those). They are read again just before the swap; anything else there by then (or
    no file at all) raises Changed, and the newer file stays as it is."""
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
        if expect is not None:
            try:
                with open(path, 'rb') as f:
                    now = f.read()
            except FileNotFoundError:
                now = None
            if now != expect:
                raise Changed(f'{path} was changed by another program while it was being written')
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
