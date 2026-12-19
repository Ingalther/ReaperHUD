"""HUD Settings picks that take effect through update.bat, the kill sound's way (blackwall.killsound_choice).

A menu cannot change the HUD's files, so each card runs host_writeconfig <mark><value>: the game writes its settings
to cfg/<mark><value>.cfg in TF2's folder. The build finds the newest such file, keeps the value in <store> beside the
HUD (for the builds after it) and deletes the marks. With no mark and no store, the default.
"""
import os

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
    for name in SETTINGS:
        _read(name, root, tf)


def get(name):
    """The value picked for `name` (its default when the build has not read the picks, as in the previews)."""
    return _cache.get(name, SETTINGS[name][3])


def _read(name, root, tf):
    mark, store_name, values, default = SETTINGS[name]
    store = os.path.join(root, store_name)
    cfg = os.path.join(tf, 'cfg') if tf else None
    marks = []
    if cfg and os.path.isdir(cfg):
        marks = sorted((os.path.join(cfg, f) for f in os.listdir(cfg) if f.lower().startswith(mark)),
                       key=os.path.getmtime)
    pick = None
    if marks:
        pick = os.path.basename(marks[-1])[len(mark):].lower()
        pick = pick[:-4] if pick.endswith('.cfg') else pick
        if pick in values:
            with open(store, 'w', encoding='utf-8') as f:
                f.write(pick + '\n')
            _fresh.add(name)
        else:           # a mark this version does not know (typed by hand, or a value an older version had)
            pick = None
        for m in marks:
            try:
                os.remove(m)
            except OSError:
                pass
    if pick is None and os.path.isfile(store):   # the pick kept from before
        pick = open(store, encoding='utf-8').read().strip().lower()
    pick = pick if pick in values else default
    _cache[name] = pick
    return pick


def fresh(name):
    """True when `name` was picked in HUD Settings since the last build."""
    return name in _fresh


def command(name, value):
    """The card's command: the mark the build reads."""
    return f'engine host_writeconfig {SETTINGS[name][0]}{value}'
