"""HUD Settings picks that take effect through update.bat, the kill sound's way (blackwall.killsound_choice).

A menu cannot change the HUD's files, so each card runs host_writeconfig <mark><value>: the game writes its settings
to cfg/<mark><value>.cfg in TF2's folder. The build finds the newest such file, keeps the value in <store> beside the
HUD (for the builds after it) and deletes the marks. With no mark and no store, the default.
"""
import os
import re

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
_cache = {}
_fresh = set()  # the settings picked since the last build (their value came from a mark)


def load(root, tf):
    """Read every pick at the start of a build (and print it)."""
    _cache.clear()
    _fresh.clear()
    for name in SETTINGS:
        _read(name, root, tf)


def take(tf, mark, values, store):
    """The pick HUD Settings left for one setting since the last build, for every reader of marks (these settings, the
    HUD crosshair, the kill sound): the newest tf/cfg/<mark><value>.cfg whose value is one of `values` is kept in
    `store` and returned, and only then do the marks of known values go. A file that only starts like a mark (a
    player's own rk_spread_notes.bak), or has a value this version does not know (rk_spread_personal.cfg, a newer
    version's mark), is not one of its marks: it stays, and the pick kept from before stays too. Returns (value,
    fresh): fresh when it came from a mark."""
    cfg = os.path.join(tf, 'cfg') if tf else None
    marks = []
    if cfg and os.path.isdir(cfg):
        shape = re.compile(re.escape(mark) + r'([a-z0-9_]+)\.cfg$', re.I)
        for f in os.listdir(cfg):
            m = shape.match(f)
            if m and os.path.isfile(os.path.join(cfg, f)):
                marks.append((os.path.getmtime(os.path.join(cfg, f)), m.group(1).lower(), os.path.join(cfg, f)))
    marks.sort()
    known = [path for _, value, path in marks if value in values]
    newest = next((value for _, value, _ in reversed(marks) if value in values), None)
    if newest is not None:   # kept first: a mark goes only once its pick is saved
        write_store(store, newest + '\n')
    for path in known:
        try:
            os.remove(path)
        except OSError:
            pass
    if newest is not None:
        return newest, True
    if os.path.isfile(store):
        kept = open(store, encoding='utf-8', errors='replace').read().strip().lower()
        if kept in values:
            return kept, False
    return None, False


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
    """Keep a pick: written to a temporary file beside it and swapped in, so the store is the old one or the new one,
    never half of one; raises when it cannot be written (and the old store stays)."""
    tmp = path + '.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(tmp, path)
    except OSError:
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
