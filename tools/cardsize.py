"""HUD Settings' CARD SIZE (S / M / L): the health and ammo cards smaller or larger, picked like the other update.bat
settings (picks.py). The cards are laid out at M everywhere else; this runs over the built files at the end of the
build and scales them as a whole: every part of the health card about its outer bottom corner (the one away from the
crosshair), the ammo card the same on its side, their fonts with them. The strips over the ammo card (item meters,
the engineer's metal) keep their size and move with the card's top edge. MINMODE is left as it is: its _minmode
keys are written out first wherever a key changes, so it keeps the values it had. On 4:3 and 5:4 a LARGE health card
reaches over the objective at the screen's foot: there both cards end above it (over_flag)."""
import os
import re

import ingame
import kv
import picks
import speedo

SIZES = {'s': 0.85, 'm': 1.0, 'l': 1.2}
UW = 480 * 16 / 9        # a reference width to place 'c' / 'r' values (the groups never mix them, so it cancels out)
NUM = re.compile(r'^([cCrR]?)(-?\d+(?:\.\d+)?)$')
KEYS = ('xpos', 'ypos', 'wide', 'tall')
HEALTH_FILES = ('resource/ui/hudplayerhealth.res', 'resource/ui/hudplayerclass.res',
                'resource/ui/huditemeffectmeter_killstreak.res')
SUFFIX = '_Z'
FLAG_OUT, FLAG_TOP = 111, 419        # CTF's compass, its pointer included: from the screen's middle out, and its top
LOW_HEALTH_SCREEN = ('RK_BWBlock', 'RK_BWStrip', 'RK_BWVig', 'RK_BWCode')   # the near-death screen's parts


def scale():
    return SIZES.get(picks.get('cardsize'), 1.0)


def inner_room():
    """From the screen's middle to the health card's inner end, at its own size (it keeps its outer end)."""
    return ingame.card_room() - ingame.CARD[2] * (scale() - 1)


def over_flag():
    """A LARGE health card reaches as far as CTF's compass (4:3 and 5:4), which has a control point and the payload's
    start about it too."""
    return scale() > 1 and inner_room() < FLAG_OUT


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


def place(blk, s, ax, ay, fonts, up=0):
    """Scale a screen-placed panel about (ax, ay): its corner maps, its size scales; up: and that much higher."""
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
        set_plain(blk, 'ypos', from_abs(ay + (y - ay) * s - up, kv.get(blk, 'ypos', '0'), 'y'))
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
    up = hay - FLAG_TOP if over_flag() else 0
    inside = lambda x, y: zone[0] <= x <= zone[2] and zone[1] <= y <= zone[3]

    def health_panels(node):
        for name, blk, _ in node:
            if not isinstance(blk, list) or name.startswith(LOW_HEALTH_SCREEN):
                continue
            if full_screen(blk):
                health_panels(blk)       # a full-screen holder (the low-health gate): its parts are on the screen
                continue
            x, y, _, _ = box(blk)
            # the overheal's image is far wider than the card (ingame.OVER_WIDE)
            if kv.get(blk, 'pin_to_sibling') or name == 'PlayerStatusHealthBonusImage' or (
                    x is not None and y is not None and inside(x, y)):
                place(blk, s, hax, hay, fonts, up)

    for rel in HEALTH_FILES[:2]:
        root = cls if rel == HEALTH_FILES[1] else load(rel)
        health_panels(body(root))
        hp, level, gauge = (kv.find(body(root), n) for n in
                            ('HudPlayerHealth', 'PlayerStatusHealthBonusImage', 'RK_HealthMul'))
        if hp is not None and num(kv.get(hp, 'HealthBonusPosAdj', 'x')):
            # PILLAR's overheal: its foot on the gauge's, its rise the gauge's height, whatever the rounding made of
            # them (a pixel more, and the line stuck out either side of the column's top)
            tall = num(kv.get(gauge, 'tall'))
            set_plain(level, 'ypos', round(num(kv.get(gauge, 'ypos')) + tall))
            set_plain(hp, 'HealthBonusPosAdj', ingame.overheal_adj(tall, (ingame.GAUGE[1] - ingame.CAP_TOP) * s))
        save(rel, root)
    # the kill streak row: a meter placed on the screen inside the card, its parts inside it
    ks = HEALTH_FILES[2]
    if os.path.isfile(os.path.join(out, ks)):
        root = load(ks)
        b = body(root)
        for name, blk, _ in b:
            if isinstance(blk, list):
                if name == 'HudItemEffectMeter':
                    place(blk, s, hax, hay, fonts, up)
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
    place(ammo, s, aax, aay, fonts, up)
    a_left_d = (aax - aw * s) - ax0          # how far the card's left and top edges moved
    a_top_d = (aay - ah * s) - ay0 - up
    # the strips over the card: in CENTRED left-aligned with its inner (left) edge, which moves; in CORNERS and
    # CORNERS+ right-aligned with its outer edge at the screen's side, which stays (ingame.strip_box)
    strip_dx = 0 if picks.get('spread') in ('corners', 'cornersplus') else a_left_d
    h_top_d = (hay - hh * s) - hy - up
    h_right_d = (hax + hw * s if not outer_right else hax) - (hx + hw)
    for n in ('HudItemEffectMeter', 'CHudAccountPanel'):
        blk = kv.find(L, n)
        if blk is not None:
            shift(blk, strip_dx, a_top_d)
    dis = kv.find(L, 'DisguiseStatus')
    if dis is not None and not str(kv.get(dis, 'ypos')).startswith('r'):      # over the card (ingame.patch_hudlayout)
        shift(dis, 0, h_top_d)
    # by the card's inner end: the microphone, and in CORNERS+ MvM's credits and the Halloween spell; over it: the
    # health a hit gives you
    low = ingame.SPREAD_MODE == 'cornersplus'
    aside = max(0, h_right_d) * low
    mic = 2 if s < 1 else h_top_d * low      # LARGE in CORNERS+: under the status icons, over a LARGE payload track
    for n, dx, dy in (('HudVoiceSelfStatus', h_right_d, mic), ('CHealthAccountPanel', 0, h_top_d),
                      ('CurrencyStatusPanel', aside, 0), ('HudSpellMenu', 0, h_top_d * low)):
        blk = kv.find(L, n)
        if blk is not None:
            shift(blk, dx, dy)
    # where a LARGE card leaves the microphone no room by the centre cards (4:3 and 5:4 again), it is by the ammo card
    # instead: in CLOSE and WIDE at the outer end, in CORNERS at the inner one
    blk = kv.find(L, 'HudVoiceSelfStatus')
    if blk is not None and s > 1 and inner_room() - 4 - num(kv.get(blk, 'wide')) < ingame.UBER_CARD[0] / 2 + 2:
        side, x = NUM.match(kv.get(ammo, 'xpos')).groups()
        x = int(x) + (4 + num(kv.get(blk, 'wide')) if side == 'r' else num(kv.get(ammo, 'wide')) + 3)
        for key, v in (('xpos', '%s%d' % (side, x)), ('ypos', '%d' % (num(kv.get(ammo, 'ypos')) + 4))):
            keep_minmode(blk, key)
            set_plain(blk, key, v)
    blk = kv.find(L, 'HudArenaClassLayout')      # arena's classes, over the cards' top (extras.arena_classes)
    if blk is not None:
        shift(blk, 0, min(0, h_top_d))
    blk = kv.find(L, 'HudVoiceStatus')      # its foot over the highest strip
    if blk is not None and a_top_d < 0:
        kv.set(blk, 'tall', round(num(kv.get(blk, 'tall')) + a_top_d))
    if up and kv.find(L, 'HudCloseCaption') is not None:       # captions end where the status icons by the card start
        shift(kv.find(L, 'HudCloseCaption'), 0, -up)
    save(lay_rel, lay)
    # LARGE: the two cards closer: the notices' line smaller between them; and where the cards go up, a notice's card ends
    # over them: closer about its line
    line, folder = s > 1 and picks.get('spread') == 'close', 'resource/ui/notifications/'
    for fn in sorted(os.listdir(os.path.join(out, folder))) if line or up else ():
        root, changed = load(folder + fn), False
        blk = kv.find(body(root), 'Notification_Label')
        if line and blk is not None and kv.get(blk, 'font') in ('RK_NoticeLine', 'RK_NoticeLong'):
            set_plain(blk, 'font', kv.get(blk, 'font') + 'L')       # (on 4:3 and 5:4 they are the smaller ones already)
            changed = True
        if up and fn == 'base_notification.res':
            for n, key, less in (('Notification_Background', 'tall', 10), ('Notification_Icon', 'ypos', 5),
                                 ('Notification_Label', 'ypos', 5)):
                blk = kv.find(body(root), n)
                if blk is not None and num(kv.get(blk, key, 'x')) is not None:
                    keep_minmode(blk, key)
                    set_plain(blk, key, '%d' % (num(kv.get(blk, key)) - less))
                    changed = True
        if changed:
            save(folder + fn, root)
    for rel, between in (('resource/ui/hudpasstimeballstatus.res', ingame.passtime_track),
                         ('resource/ui/hudobjectiveplayerdestruction.res', ingame.destruction_row)):
        if s > 1 and os.path.isfile(os.path.join(out, rel)):      # and what PASS Time and Player Destruction have there
            root = load(rel)
            between(body(root), max(h_right_d, -a_left_d))
            save(rel, root)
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
    # a Spy's disguise card has the same tag, the names right of it: the box grows with the tag about its middle, and
    # the names make room
    rel = 'resource/ui/disguisestatuspanel.res'
    if os.path.isfile(os.path.join(out, rel)):
        root = load(rel)
        b = body(root)
        tag = kv.find(b, 'SpectatorGUIHealth')
        if tag is not None:
            more = [round(v * s) - v for v in ingame.TAG]
            set_plain(tag, 'wide', ingame.TAG[0] + more[0])
            set_plain(tag, 'tall', ingame.TAG[1] + more[1])
            set_plain(tag, 'ypos', round(num(kv.get(tag, 'ypos', '0')) or 0) - more[1] // 2)
            if num(kv.get(tag, 'HealthBonusPosAdj', 'x')):
                set_plain(tag, 'HealthBonusPosAdj', round(num(kv.get(tag, 'HealthBonusPosAdj')) * s))
            for n in ('DisguiseNameLabel', 'WeaponNameLabel'):
                blk = kv.find(b, n)
                if blk is not None and None not in (num(kv.get(blk, k, 'x')) for k in ('xpos', 'wide')):
                    set_plain(blk, 'xpos', round(num(kv.get(blk, 'xpos'))) + more[0])
                    set_plain(blk, 'wide', round(num(kv.get(blk, 'wide'))) - more[0])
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
            # the notices start at the patient's foot (ingame.patch_hudlayout): down with it, they lay on the name
            note = kv.find(L, 'NotificationPanel')
            if note is not None:
                set_plain(note, 'ypos', str(round(num(kv.get(blk, 'ypos')) + num(kv.get(blk, 'tall', '0')))))
            # MINMODE: the Über card starts higher: both up over it
            over = num(kv.get(blk, 'ypos')) + num(kv.get(blk, 'tall', '0')) - (ingame.CENTER[1] - ingame.UBER_CARD[1] // 2)
            if over >= 0:
                for q in (main, blk):
                    set_plain(q, 'ypos_minmode', str(round(num(kv.get(q, 'ypos')) - over - 1)))
                health = load(HEALTH_FILES[0])
                if speedo.make_room(body(health), num(kv.get(main, 'ypos_minmode'))):
                    save(HEALTH_FILES[0], health)
    save(lay_rel, lay)
    copy_fonts(out, write, fonts, s, '_T')
    print(f'  target ID size: x{s} ({len(fonts)} fonts resized)')


OBJ_SIZES = {'s': 0.8, 'm': 1.0, 'l': 1.2}
TWO_CARTS = 'resource/ui/objectivestatusmultipleescort.res'
OBJ_KEYS = re.compile(r'^(xpos|ypos|wide|tall|progress_xpos|progress_wide)(_minmode|_lodef|_hidef)?$', re.I)


# ---- the objective under the centre cards (the Medic's Über, the Demoman's stickies and charge bar): what the game
# shows of the point or the cart you are at has the room between those cards' foot and the screen's
CARD_TOP = ingame.CENTRE_LINE - ingame.UBER_CARD[1] // 2
CARD_FOOT = CARD_TOP + ingame.UBER_CARD[1]
CP_ROOM = 480 - ingame.CP_GAP - 33 - CARD_FOOT - 1      # over the points' icons (33 tall): the ring, or the note
OBJ_GAP = 2                                             # and under them in SMALL and LARGE
NOTE_FOOT = CARD_TOP - 2                                # the cart's note: over those cards
NOTE_TOP_MM = ingame.CENTER[1] + ingame.STRIP[3] + 2 + ingame.CHARGE_H + 5      # MINMODE: under them, and the plates
TWO_DOWN, TWO_LIFT = 12, 30                             # payload race (build.two_carts)
TWO_TOPS = (304, 320)                                   # the stock's two tracks: their panels' top edges


def obj_size():
    return OBJ_SIZES.get(picks.get('objsize'), 1.0)


def cp_room(s):
    """OBJECTIVE SIZE s: the height of the capture ring's panel over the points' icons, and its note's box (cp_places).
    LARGE: the ring keeps to the room under the centre cards, the note's text is as it was."""
    import build_art
    w, h = build_art.CP_NOTE
    if s > 1:
        return 480 - OBJ_GAP - round(ingame.CP_ICON * s) - CARD_FOOT - 1, (w, h)
    return round(CP_ROOM * s), (round(w * s), round(h * s))


def cp_places(wide, room, note):
    """The capture ring, in a panel wide x room units (the game stands it on the point's icon): the ring fills it, the
    note lies across the ring and is at least as tall: the ring is always there, and showed over and under a lower card.
    The middle is half a unit right of the panel's, as in the stock."""
    mid = wide / 2 + 0.5
    odd = lambda v: 2 * round((v - 1) / 2) + 1
    rim = odd(room - 1)
    pie = odd(rim * 0.8)
    nw, nh = note[0], max(rim, min(note[1], room))
    return {name: (round(x), top, w, h) for name, x, top, w, h in (
        ('RK_CpRim', mid - rim / 2, 0, rim, rim), ('ProgressBar', mid - pie / 2, (rim - pie) // 2, pie, pie),
        ('Blocked', mid - nw / 2, 0, nw, nh), ('ProgressText', mid - nw / 2 + 1, -2, nw - 2, nh + 4))}


def cp_ring(body, s=1):
    room, note = cp_room(s)
    kv.set(body[0][1], 'tall', room)
    spot = cp_places(num(kv.get(body[0][1], 'wide')), room, note)
    if ingame.card_alpha() < 255:      # one box for both, so they fit to the pixel on any screen (build_art.cp_shade)
        spot['RK_CpRim'] = spot['Blocked']
    for name, (x, y, w, h) in spot.items():
        kv.setmany(kv.find(body, name), xpos=x, ypos=y, wide=w, tall=h)


def hang_notes(body, tops=TWO_TOPS):
    """Payload: the reason the cart does not move, over the centre cards whatever the track's size (in MINMODE, where
    they stand higher, under them), and the arrow by the cart's badge. tops: the two tracks' panels in a race."""
    item = kv.find(body, 'EscortItemPanel')
    drop, badge = kv.find(item, 'EscortTeardrop'), kv.find(item, 'EscortItemImage')
    get = lambda blk, key: int(num(kv.get(blk, key)))
    sign, arrow = kv.find(drop, 'Blocked'), kv.find(drop, 'Capping')
    top = 480 - int(str(kv.get(body[0][1], 'ypos')).lstrip('rR')) + get(item, 'ypos')
    note = {'ypos': NOTE_FOOT - get(sign, 'tall') - top, 'ypos_minmode': NOTE_TOP_MM - top}
    by = get(badge, 'ypos') + round(get(badge, 'tall') * 0.3) - get(arrow, 'tall') // 2      # the badge's head
    kv.set(arrow, 'xpos', get(badge, 'xpos') + get(badge, 'wide') - 1)
    for key, y in note.items():
        kv.set(drop, key, y)
        kv.set(arrow, key, by - y)
    kv.set(drop, 'tall', by - note['ypos'] + get(arrow, 'tall'))
    two = 'if_multiple_trains'
    tall = get(kv.find(sign, two), 'tall')
    kv.set(kv.find(drop, two), 'tall', tall)
    kv.set(kv.find(arrow, two), 'ypos', 0)
    for part, y0 in zip(('_top', '_bottom'), tops):
        y0 += get(kv.find(item, two), 'ypos')
        if kv.find(drop, two + part) is None:
            drop.append([two + part, [], None])
        kv.setmany(kv.find(drop, two + part), ypos=NOTE_FOOT - tall - y0, ypos_minmode=NOTE_TOP_MM - y0)
    return raise_track(body)


def raise_track(body):
    """The note stays over the centre cards when the track is SMALL, higher than the track's panel and the cart's in it
    reach, and the game draws nothing of a panel outside its parent: the card lost its top. Both panels grow upward by
    what is missing; all that is in them stays where it is on the screen. Returns a race's part, for the two panels'
    places in its own file (apply_obj)."""
    two = 'if_multiple_trains'
    own, item = body[0][1], kv.find(body, 'EscortItemPanel')

    def heights(blk):
        return [e for e in blk if e[0].lower() in ('ypos', 'ypos_minmode') and num(e[1]) is not None]

    def parts(blk, race):
        """What a block says for a race, or for one cart: its own keys and the other conditions'."""
        subs = [b for c, b, _ in blk if isinstance(b, list) and c.lower().startswith('if_')
                and c.lower().startswith(two) == race]
        return subs if race else [blk] + subs

    def missing(race):
        # in fours of units, whole pixels at 720p, 1080p and 1440p: with other steps the track moved by one in the
        # rounding
        note = kv.find(item, 'EscortTeardrop')
        return -(-max([0] + [-round(num(e[1])) for b in parts(note, race) for e in heights(b)]) // 4) * 4
    up = {race: missing(race) for race in (False, True)}
    if not any(up.values()):
        return 0
    for name, blk, _ in body[1:] + item:
        if not isinstance(blk, list) or blk is item or name.lower().startswith('if_'):
            continue
        if not heights(kv.find(blk, two) or []):        # a race takes the lone cart's place
            if kv.find(blk, two) is None:
                blk.append([two, [], None])
            kv.setmany(kv.find(blk, two), **{e[0]: e[1] for e in heights(blk)})
        for race in up:
            for e in [e for b in parts(blk, race) for e in heights(b)]:
                e[1] = str(round(num(e[1])) + up[race])
    kv.set(own, 'ypos', 'r%d' % (int(str(kv.get(own, 'ypos')).lstrip('rR')) + up[False]))
    for blk, race in ((own, False), (item, False), (kv.find(item, two), True)):
        kv.set(blk, 'tall', round(num(kv.get(blk, 'tall'))) + up[race])
    return up[True]


def _obj_scale(blk, s, fonts, top=False, two=None, sx=None):
    """Every size and place in a panel times s, in its conditions (if_...) and children too; its fonts to their
    copies. top: the file's own panel, placed on the screen: its centre ('c-') and bottom ('r') stay where they are.
    two: the scale in a payload race's conditions, their places along the track (sx) as the rest."""
    for e in blk:
        key, val = e[0], e[1]
        if isinstance(val, list):
            if two and key.lower().startswith('if_multiple_trains'):
                _obj_scale(val, two, fonts, sx=s)
            else:
                _obj_scale(val, s, fonts, top and key.lower().startswith('if_'), two)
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
        n = round(n * (sx if sx and base == 'xpos' else s))
        e[1] = f'{p}{n}' if p else str(n)
    if top:            # centred: c minus half the new width
        w = num(kv.get(blk, 'wide', 'x'))
        x = str(kv.get(blk, 'xpos', ''))
        if w is not None and x.lower().startswith('c-'):
            set_plain(blk, 'xpos', 'c-%d' % round(w / 2))


def apply_obj(out, write):
    """HUD Settings' OBJECTIVE SIZE: the payload track and the control points (their icons, the capture ring by them)
    smaller or larger. The track keeps its centre and its bottom edge; the game lines the points up at the bottom
    centre itself, from the icons' size and the gaps between them (hudlayout's HudControlPointIcons).
    LARGE: under the centre cards there is room for a track and points a fifth larger, but not for the cart's badge,
    the race's two tracks and the capture ring: the first two grow by a tenth, the ring keeps to the room left."""
    s = obj_size()
    if s == 1.0:
        return
    big = s > 1
    s_in = 1.1 if big else s
    fonts = set()
    load = lambda rel: kv.parse(open(os.path.join(out, rel), encoding='utf-8').read())
    save = lambda rel, root: write(os.path.join(out, rel), kv.dump(root) + '\n')
    have = lambda rel: os.path.isfile(os.path.join(out, rel))

    # a race's two tracks: the lowest thing, the lower badge, stays; LARGE: it goes down to the screen's foot
    foot = lambda y0, k: y0 + (48 + TWO_DOWN + 71 + 24) * k
    low = 478 if big else foot(TWO_TOPS[1], 1)
    lower = round(low - foot(0, s_in))
    tops = (lower - round((TWO_TOPS[1] - TWO_TOPS[0]) * s_in), lower)
    up = 0

    rel = 'resource/ui/objectivestatusescort.res'
    if have(rel):
        root = load(rel)
        b = body(root)
        own, item = b[0][1], kv.find(b, 'EscortItemPanel')
        for _, blk, _ in b:
            if isinstance(blk, list):
                _obj_scale(blk, s_in if blk is item else s, fonts, top=blk is own, two=None if blk is item else s_in)
        if big:      # the strip 10 units lower, the badge's tip on the track again
            tip = 6
            kv.set(own, 'ypos', 'r%d' % (round(150 * s) - 10))
            kv.set(item, 'ypos', round(125 * s - tip * s_in - (77 + 40) * s_in))
        up = hang_notes(b, tops)
        save(rel, root)

    if have(TWO_CARTS):      # the first panel is the screen itself, the two tracks on it are placed by this file
        root = load(TWO_CARTS)
        for _, blk, _ in body(root)[1:]:
            if isinstance(blk, list):
                _obj_scale(blk, s, fonts, top=True)
                kv.set(blk, 'ypos', 'r%d' % (480 - tops[1] + up))
                kv.set(blk, 'tall', round(200 * s_in) + up)
                for cond, sub, _ in blk:
                    if isinstance(sub, list) and cond.lower().endswith('_is_top'):
                        kv.set(sub, 'ypos', 'r%d' % (480 - tops[0] + up))
        save(TWO_CARTS, root)

    rel = 'resource/ui/controlpointicon.res'
    if have(rel):
        root = load(rel)
        for _, blk, _ in body(root):
            if isinstance(blk, list):
                _obj_scale(blk, s, fonts)
        # rounded apart, its place and its width left it a unit out of the icon
        size, count = num(kv.get(body(root)[0][1], 'wide')), kv.find(body(root), 'CapNumPlayers')
        kv.set(count, 'xpos', round(size - num(kv.get(count, 'wide'))))
        save(rel, root)

    lay_rel = 'scripts/hudlayout.res'
    lay = load(lay_rel)
    icons = kv.find(kv.find(lay, 'Resource/HudLayout.res'), 'HudControlPointIcons')
    if icons is not None:
        for e in icons:
            if e[0].lower() in ('separator_width', 'height_offset') and num(e[1]) is not None:
                e[1] = str(round(num(e[1]) * s))
            elif e[0].lower() == 'separator_height':
                e[1] = str(OBJ_GAP)
    count = kv.find(kv.find(lay, 'Resource/HudLayout.res'), 'HudArenaCapPointCountdown')
    if count is not None:       # on the icon's middle (ingame.patch_hudlayout)
        kv.set(count, 'ypos', round(480 - OBJ_GAP - ingame.CP_ICON * s / 2 - num(kv.get(count, 'tall')) / 2))
    save(lay_rel, lay)

    rel = 'resource/ui/controlpointprogressbar.res'
    if have(rel):
        root = load(rel)
        b = body(root)
        if big:      # the note's text as it was
            for n in (b[0][0], 'Teardrop', 'TeardropSide'):
                blk = kv.find(b, n)
                kv.set(blk, 'wide', round(num(kv.get(blk, 'wide')) * s))
        else:
            for _, blk, _ in b:
                if isinstance(blk, list):
                    _obj_scale(blk, s, fonts)
        cp_ring(b, s)
        save(rel, root)
    copy_fonts(out, write, fonts, s, '_O')
    print(f'  objective size: x{s} ({len(fonts)} fonts resized)')
