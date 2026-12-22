"""HUD Settings' CARD SIZE (S / M / L): the health and ammo cards smaller or larger, picked like the other update.bat
settings (picks.py). The cards are laid out at M everywhere else; this runs over the built files at the end of the
build and scales them as a whole: every part of the health card about its outer bottom corner (the one away from the
crosshair), the ammo card the same on its side, their fonts with them. The strips over the ammo card (item meters,
the engineer's metal) keep their size and move with the card's top edge. MINMODE is left as it is: its _minmode
keys are written out first wherever a key changes, so it keeps the values it had."""
import os
import re

import ingame
import kv
import picks

SIZES = {'s': 0.85, 'm': 1.0, 'l': 1.2}
UW = 480 * 16 / 9        # a reference width to place 'c' / 'r' values (the groups never mix them, so it cancels out)
NUM = re.compile(r'^([cCrR]?)(-?\d+(?:\.\d+)?)$')
KEYS = ('xpos', 'ypos', 'wide', 'tall')
HEALTH_FILES = ('resource/ui/hudplayerhealth.res', 'resource/ui/hudplayerclass.res',
                'resource/ui/huditemeffectmeter_killstreak.res')
SUFFIX = '_Z'
LOW_HEALTH_SCREEN = ('RK_BWBlock', 'RK_BWStrip', 'RK_BWVig', 'RK_BWCode')   # the near-death screen's parts


def scale():
    return SIZES.get(picks.get('cardsize'), 1.0)


def to_abs(v, axis):
    m = NUM.match(str(v).strip())
    if not m:
        return None
    p, n = m.group(1).lower(), float(m.group(2))
    full = UW if axis == 'x' else 480
    return (full / 2 + n) if p == 'c' else (full - n) if p == 'r' else n


def from_abs(a, like, axis):
    p = NUM.match(str(like).strip()).group(1).lower()
    full = UW if axis == 'x' else 480
    n = (a - full / 2) if p == 'c' else (full - a) if p == 'r' else a
    n = round(n)
    return f'{p}{n}' if p else str(n)


def num(v):
    m = NUM.match(str(v).strip())
    return float(m.group(2)) if m and not m.group(1) else None


def set_plain(blk, key, value):
    """Set the plain key only (kv.set would also drop its _minmode / _lodef / _hidef twins)."""
    for e in blk:
        if e[0].lower() == key.lower() and not isinstance(e[1], list):
            e[1] = str(value)
            return
    blk.append([key, str(value), None])


def keep_minmode(blk, key):
    """Before a key changes, MINMODE gets the old value as its own (the game falls back to the plain key)."""
    if kv.get(blk, key + '_minmode') is None and kv.get(blk, key) is not None:
        blk.append([key + '_minmode', str(kv.get(blk, key)), None])


def box(blk):
    x, y = to_abs(kv.get(blk, 'xpos', '0'), 'x'), to_abs(kv.get(blk, 'ypos', '0'), 'y')
    w, h = num(kv.get(blk, 'wide', '0')), num(kv.get(blk, 'tall', '0'))
    return x, y, w, h


def place(blk, s, ax, ay, fonts, move_only=False):
    """Scale a screen-placed panel about (ax, ay): its corner maps, its size scales (not with move_only, then the
    corner that faces the anchor keeps its distance... the panel just follows the card's edge)."""
    x, y, w, h = box(blk)
    if x is None or y is None:
        return
    for key in KEYS:
        keep_minmode(blk, key)
    if kv.get(blk, 'pin_to_sibling'):     # an offset from its sibling: scales with it
        for key in KEYS:
            if num(kv.get(blk, key, '0')) is not None:
                set_plain(blk, key, str(round(num(kv.get(blk, key, '0')) * s)))
    else:
        set_plain(blk, 'xpos', from_abs(ax + (x - ax) * s, kv.get(blk, 'xpos', '0'), 'x'))
        set_plain(blk, 'ypos', from_abs(ay + (y - ay) * s, kv.get(blk, 'ypos', '0'), 'y'))
        for key, v in (('wide', w), ('tall', h)):
            if v is not None:
                set_plain(blk, key, str(round(v * s)))
    rename_font(blk, fonts)


def inner(blk, s, fonts, keep=True, suffix=SUFFIX):
    """A panel inside a scaled container: everything in it multiplies (keep: MINMODE keeps the old values)."""
    for key in KEYS:
        v = num(kv.get(blk, key, '0') if kv.get(blk, key) is not None else None)
        if v is not None:
            if keep:
                keep_minmode(blk, key)
            set_plain(blk, key, str(round(v * s)))
    rename_font(blk, fonts, keep, suffix)
    for _, sub, _ in blk:
        if isinstance(sub, list):
            inner(sub, s, fonts, keep, suffix)


def rename_font(blk, fonts, keep=True, suffix=SUFFIX):
    f = kv.get(blk, 'font')
    if f and keep and kv.get(blk, 'font_minmode') is None:
        blk.append(['font_minmode', f, None])
    if f:
        fonts.add(f)
        set_plain(blk, 'font', f + suffix)


def full_screen(blk):
    return str(kv.get(blk, 'wide', '')).lower().startswith('f') or num(kv.get(blk, 'tall', '0')) == 480


def shift(blk, dx, dy):
    for key, d, axis in (('xpos', dx, 'x'), ('ypos', dy, 'y')):
        v = kv.get(blk, key)
        a = to_abs(v, axis) if v is not None else None
        if a is not None and d:
            keep_minmode(blk, key)
            set_plain(blk, key, from_abs(a + d, v, axis))


def body(root):
    return next(v for _, v, _ in root if isinstance(v, list))


def apply(out, write):
    s = scale()
    if s == 1.0:
        return
    fonts = set()
    load = lambda rel: kv.parse(open(os.path.join(out, rel), encoding='utf-8').read())
    save = lambda rel, root: write(os.path.join(out, rel), kv.dump(root) + '\n')

    # the health card: its box from hudplayerclass (the card picture), the anchor its outer bottom corner
    cls = load(HEALTH_FILES[1])
    hx, hy, hw, hh = box(kv.find(body(cls), 'RK_HealthCard'))
    outer_right = hx + hw / 2 > UW / 2        # (always the left side here, but a mirrored layout would hold)
    hax, hay = (hx + hw if outer_right else hx), hy + hh
    zone = (hx - 4, hy - 4, hx + hw + 30, hy + hh + 4)   # the card and the status icons at its inner side
    inside = lambda x, y: zone[0] <= x <= zone[2] and zone[1] <= y <= zone[3]

    def health_panels(node):
        for name, blk, _ in node:
            if not isinstance(blk, list) or name.startswith(LOW_HEALTH_SCREEN):
                continue
            if full_screen(blk):
                health_panels(blk)       # a full-screen holder (the low-health gate): its parts are on the screen
                continue
            x, y, _, _ = box(blk)
            if kv.get(blk, 'pin_to_sibling') or (x is not None and y is not None and inside(x, y)):
                place(blk, s, hax, hay, fonts)

    for rel in HEALTH_FILES[:2]:
        root = cls if rel == HEALTH_FILES[1] else load(rel)
        health_panels(body(root))
        hp = kv.find(body(root), 'HudPlayerHealth')
        if hp is not None and num(kv.get(hp, 'HealthBonusPosAdj', 'x')):   # PILLAR's overheal rise, with the card
            set_plain(hp, 'HealthBonusPosAdj', round(num(kv.get(hp, 'HealthBonusPosAdj')) * s))
        save(rel, root)
    # the kill streak row: a meter placed on the screen inside the card, its parts inside it
    ks = HEALTH_FILES[2]
    if os.path.isfile(os.path.join(out, ks)):
        root = load(ks)
        b = body(root)
        for name, blk, _ in b:
            if isinstance(blk, list):
                if name == 'HudItemEffectMeter':
                    place(blk, s, hax, hay, fonts)
                else:
                    inner(blk, s, fonts)
        save(ks, root)

    # the ammo card: placed in hudlayout, its parts inside it
    lay_rel = 'scripts/hudlayout.res'
    lay = load(lay_rel)
    L = kv.find(lay, 'Resource/HudLayout.res')
    ammo = kv.find(L, 'HudWeaponAmmo')
    ax0, ay0, aw, ah = box(ammo)
    aax, aay = ax0 + aw, ay0 + ah
    place(ammo, s, aax, aay, fonts)
    a_left_d = (aax - aw * s) - ax0          # how far the card's left and top edges moved
    a_top_d = (aay - ah * s) - ay0
    # the strips over the card: in CENTRED left-aligned with its inner (left) edge, which moves; in CORNERS and
    # CORNERS+ right-aligned with its outer edge at the screen's side, which stays (ingame.strip_box)
    strip_dx = 0 if picks.get('spread') in ('corners', 'cornersplus') else a_left_d
    h_top_d = (hay - hh * s) - hy
    h_right_d = (hax + hw * s if not outer_right else hax) - (hx + hw)
    for n in ('HudItemEffectMeter', 'CHudAccountPanel'):
        blk = kv.find(L, n)
        if blk is not None:
            shift(blk, strip_dx, a_top_d)
    if picks.get('spread') == 'cornersplus':
        blk = kv.find(L, 'DisguiseStatus')
        if blk is not None:
            shift(blk, 0, h_top_d)
    blk = kv.find(L, 'HudVoiceSelfStatus')
    if blk is not None:
        shift(blk, h_right_d, 0)
    save(lay_rel, lay)
    amr = 'resource/ui/hudammoweapons.res'
    root = load(amr)
    for _, blk, _ in body(root):
        if isinstance(blk, list):
            inner(blk, s, fonts)
    save(amr, root)
    # the strips over the ammo card: each meter file places its own strip
    ui = os.path.join(out, 'resource', 'ui')
    for fn in sorted(os.listdir(ui)):
        if not (fn.startswith('huditemeffectmeter') or fn in ('hudrocketpack.res', 'hudpowerupeffectmeter.res')):
            continue
        rel = 'resource/ui/' + fn
        if rel == ks:
            continue
        root = load(rel)
        moved = False
        for _, blk, _ in body(root):
            if isinstance(blk, list) and kv.get(blk, 'fieldName', '') == 'HudItemEffectMeter':
                x, y, _, _ = box(blk)
                if x is not None and y is not None and ax0 - 4 <= x <= ax0 + aw and y < ay0:
                    shift(blk, strip_dx, a_top_d)
                    moved = True
        if moved:
            save(rel, root)

    copy_fonts(out, write, fonts, s, SUFFIX)
    print(f'  card size: x{s} ({len(fonts)} fonts resized)')


def copy_fonts(out, write, fonts, s, suffix):
    """A copy of each font at the new size (its name + suffix), which the scaled panels point at."""
    sch_rel = 'resource/clientscheme.res'
    sch = kv.parse(open(os.path.join(out, sch_rel), encoding='utf-8').read())
    F = kv.path(sch, 'Scheme', 'Fonts')
    for f in sorted(fonts):
        src = kv.find(F, f)
        if src is None:
            continue
        copy = kv.parse(kv.dump([[f + suffix, src, None]]))[0][1]
        for _, sub, _ in copy:
            if isinstance(sub, list) and num(kv.get(sub, 'tall', 'x')) is not None:
                kv.set(sub, 'tall', str(max(1, round(num(kv.get(sub, 'tall')) * s))))
        kv.remove(F, f + suffix)
        F.append([f + suffix, copy, None])
    write(os.path.join(out, sch_rel), kv.dump(sch) + '\n')


TID_SIZES = {'m': 1.0, 'l': 1.25, 'xl': 1.5}


def apply_tid(out, write):
    """HUD Settings' TARGET ID SIZE: the target ID (the name and second line of whom or what you look at, a
    building's health and the key that picks it up) and the health tag in it, larger. Its three panels keep their
    top edge and centre; the second one (the Medic's patient) moves down under the larger first."""
    s = TID_SIZES.get(picks.get('tidsize'), 1.0)
    if s == 1.0:
        return
    fonts = set()
    load = lambda rel: kv.parse(open(os.path.join(out, rel), encoding='utf-8').read())
    save = lambda rel, root: write(os.path.join(out, rel), kv.dump(root) + '\n')
    # healthiconpanel.res: the health tag over a player's head holds spectatorguihealth.res, so its box grows with it
    # (at its stock size the larger tag was cut off at its right and foot)
    for rel in ('resource/ui/targetid.res', 'resource/ui/spectatorguihealth.res', 'resource/ui/healthiconpanel.res'):
        if not os.path.isfile(os.path.join(out, rel)):
            continue
        root = load(rel)
        for name, blk, _ in body(root):
            if isinstance(blk, list):
                inner(blk, s, fonts, keep=False, suffix='_T')
                # PILLAR's tag overheal: as far as its gauge's height
                if name in ('SpectatorGUIHealth', 'HealthIcon') and num(kv.get(blk, 'HealthBonusPosAdj', 'x')):
                    set_plain(blk, 'HealthBonusPosAdj', round(num(kv.get(blk, 'HealthBonusPosAdj')) * s))
        save(rel, root)
    # a Spy's disguise card has the same tag, in a box 32 units wide with the names right of it: the box grows with the
    # tag, and the names make room
    rel = 'resource/ui/disguisestatuspanel.res'
    if os.path.isfile(os.path.join(out, rel)):
        root = load(rel)
        b = body(root)
        tag = kv.find(b, 'SpectatorGUIHealth')
        if tag is not None:
            wide = num(kv.get(tag, 'wide', '0')) or 0
            need = round(ingame.TAG[0] * s)
            set_plain(tag, 'wide', max(round(wide), need))
            set_plain(tag, 'tall', max(round(num(kv.get(tag, 'tall', '0')) or 0), round(ingame.TAG[1] * s)))
            if num(kv.get(tag, 'HealthBonusPosAdj', 'x')):
                set_plain(tag, 'HealthBonusPosAdj', round(num(kv.get(tag, 'HealthBonusPosAdj')) * s))
            for n in ('DisguiseNameLabel', 'WeaponNameLabel'):
                blk = kv.find(b, n)
                if blk is not None and num(kv.get(blk, 'xpos', 'x')) is not None:
                    set_plain(blk, 'xpos', round(num(kv.get(blk, 'xpos'))) + need - ingame.TAG[0])
            save(rel, root)
    # a coach's view of the student's health is the tag too (its box, HealthPositioning, has room): its overheal
    rel = 'resource/ui/spectatorcoach.res'
    if os.path.isfile(os.path.join(out, rel)):
        root = load(rel)
        tag = kv.find(body(root), 'StudentGUIHealth')
        if tag is not None and num(kv.get(tag, 'HealthBonusPosAdj', 'x')):
            set_plain(tag, 'HealthBonusPosAdj', round(num(kv.get(tag, 'HealthBonusPosAdj')) * s))
            save(rel, root)
    lay_rel = 'scripts/hudlayout.res'
    lay = load(lay_rel)
    L = kv.find(lay, 'Resource/HudLayout.res')
    main = kv.find(L, 'CMainTargetID')
    for n in ('CMainTargetID', 'CSpectatorTargetID', 'CSecondaryTargetID'):
        blk = kv.find(L, n)
        if blk is None:
            continue
        w, h = num(kv.get(blk, 'wide', '0')), num(kv.get(blk, 'tall', '0'))
        if w:
            set_plain(blk, 'wide', str(round(w * s)))
            set_plain(blk, 'xpos', 'c-%d' % round(w * s / 2))
        if h:
            set_plain(blk, 'tall', str(round(h * s)))
        if n == 'CSecondaryTargetID' and main is not None:
            set_plain(blk, 'ypos', str(round(num(kv.get(main, 'ypos', '0')) + num(kv.get(main, 'tall', '0')) + 3)))
    save(lay_rel, lay)
    copy_fonts(out, write, fonts, s, '_T')
    print(f'  target ID size: x{s} ({len(fonts)} fonts resized)')


OBJ_SIZES = {'s': 0.8, 'm': 1.0, 'l': 1.2}
OBJ_KEYS = re.compile(r'^(xpos|ypos|wide|tall|progress_xpos|progress_wide)(_minmode|_lodef|_hidef)?$', re.I)


def _obj_scale(blk, s, fonts, top=False):
    """Every size and place in a panel times s, in its conditions (if_...) and children too; its fonts to their
    copies. top: the file's own panel, placed on the screen: its centre ('c-') and bottom ('r') stay where they are."""
    for e in blk:
        key, val = e[0], e[1]
        if isinstance(val, list):
            _obj_scale(val, s, fonts, top and key.lower().startswith('if_'))
            continue
        if not OBJ_KEYS.match(key):
            if key.lower() in ('font', 'font_minmode'):
                fonts.add(val)
                e[1] = val + '_O'
            continue
        m = NUM.match(str(val).strip())
        if not m:
            continue
        p, n = m.group(1), float(m.group(2))
        base = key.lower().split('_')[0]
        if p and top and base == 'xpos' and p.lower() == 'c':
            continue       # set from the width below
        e[1] = f'{p}{round(n * s)}' if p else str(round(n * s))
    if top:            # centred: c minus half the new width
        w = num(kv.get(blk, 'wide', 'x'))
        x = str(kv.get(blk, 'xpos', ''))
        if w is not None and x.lower().startswith('c-'):
            set_plain(blk, 'xpos', 'c-%d' % round(w / 2))


def apply_obj(out, write):
    """HUD Settings' OBJECTIVE SIZE: the payload track and the control points (their icons, the capture ring by them)
    smaller or larger. The track keeps its centre and its bottom edge; the game lines the points up at the bottom
    centre itself, from the icons' size and the gaps between them (hudlayout's HudControlPointIcons)."""
    s = OBJ_SIZES.get(picks.get('objsize'), 1.0)
    if s == 1.0:
        return
    fonts = set()
    for rel in ('resource/ui/objectivestatusescort.res', 'resource/ui/controlpointicon.res',
                'resource/ui/controlpointprogressbar.res'):
        path = os.path.join(out, rel)
        if not os.path.isfile(path):
            continue
        root = kv.parse(open(path, encoding='utf-8').read())
        for i, (_, blk, _) in enumerate(body(root)):
            if isinstance(blk, list):
                _obj_scale(blk, s, fonts, top=(i == 0 and rel.endswith('escort.res')))
        write(path, kv.dump(root) + '\n')
    lay_rel = 'scripts/hudlayout.res'
    lay = kv.parse(open(os.path.join(out, lay_rel), encoding='utf-8').read())
    icons = kv.find(kv.find(lay, 'Resource/HudLayout.res'), 'HudControlPointIcons')
    if icons is not None:
        for e in icons:
            if e[0].lower() in ('separator_width', 'separator_height', 'height_offset') and num(e[1]) is not None:
                e[1] = str(round(num(e[1]) * s))
    write(os.path.join(out, lay_rel), kv.dump(lay) + '\n')
    copy_fonts(out, write, fonts, s, '_O')
    print(f'  objective size: x{s} ({len(fonts)} fonts resized)')
