"""In-game HUD of the Reaper HUD, laid out element for element from docs/style-ingame.jpg.

Every box here is the style preview's own pixel box at 1920 x 1080 (tools/style/preview_game.py) turned into HUD units
(480 units = the screen's height, so 2.25 px per unit at 1080p). The card textures are drawn with the preview's own
shapes, fonts and colours at those sizes, so the game shows the preview's pixels; what the game draws itself (digits,
names, bars, the 3D model) goes into the boxes and fonts the preview gives it.

What the game cannot do the preview's way is said where it happens (search for "game:").
"""
import math
import os
import zlib

import numpy as np
from PIL import Image, ImageFilter

import kv
from build_art import Tex, c, chamfer, linear_alpha, to_blue, PANEL, RED, HOT, RED_DIM, WHITE, GREY, INK

PX = 2.25                    # screen pixels per HUD unit at 1080p
T = 'replay/thumbnails/rk/'
TEAM_RED, TEAM_BLU = (255, 120, 104), (112, 164, 232)
PANEL_A = 226                # the preview's glass (214 over its darkened shot) reads the same over the live game at 226
# the health and ammo cards are opaque, in the dark the glass showed over the usual floor and walls in game: so the
# pieces of the card over the gauge's sides and the digits' sheets match the card exactly whatever is behind it
CARD_FILL = (18, 18, 22)


def u(px):
    return int(round(px / PX))


# ------------------------------------------------------------------ fonts
# vgui asks Windows for a font whose cell (win ascent + descent) is the scheme's "tall", so a font's em is its cell
# over this ratio; text sits in the middle of its label with the baseline `ascent` down the cell
METRICS = {'Rajdhani': (1.276, 930 / 1276), 'Rajdhani SemiBold': (1.276, 930 / 1276),
           'Share Tech Mono': (1.127, 885 / 1127), 'Bahnschrift SemiCondensed': (1.207, 0.8),
           'Tektur SemiBold': (1.3, 0.769)}


def em(family, tall):
    """Glyph size in px at 1080p of a scheme font this tall."""
    return int(tall * PX) / METRICS[family][0]


def top_for_baseline(family, tall, baseline_px):
    """Top (px) of a label exactly one cell tall whose text baseline lands on baseline_px."""
    return baseline_px - int(tall * PX) * METRICS[family][1]


def font_block(name, tall, weight=400, **extra):
    keys = dict(name=name, tall=tall, weight=weight, additive=0, antialias=1, italic=0, outline=0, dropshadow=0)
    keys.update(extra)
    return [['1', [[k, str(v), None] for k, v in keys.items()], None]]


# ChatFont: the game draws the chat's typing line in it at its pixel size, not scaled to the screen (11 was 11 px
# at 1080p, the history 24), so like the stock font it gets a size per screen height, each about the history's
CHAT_BANDS = ((480, 599, 12), (600, 767, 15), (768, 1023, 19), (1024, 1199, 24), (1200, 1439, 28),
              (1440, 1599, 33), (1600, 2159, 37), (2160, 10000, 50))


def chat_font_block():
    out = []
    for i, (lo, hi, tall) in enumerate(CHAT_BANDS, 1):
        keys = dict(name='Tektur SemiBold', tall=tall, weight=600, yres='%d %d' % (lo, hi), additive=0, antialias=1,
                    italic=0, outline=0, dropshadow=1)
        out.append([str(i), [[k, str(v), None] for k, v in keys.items()], None])
    return out


DIGITS_T = 44     # health / ammo digits: the preview's 78 px Rajdhani Bold
MAXNUM_T = 14     # "/ 200": 24 px Rajdhani SemiBold
RESERVE_T = 16    # "/ 20": 28 px
FONTS = {
    'RK_Digits': font_block('Rajdhani', DIGITS_T, 700),
    # the soft red bloom under the digits (the preview's glow): the same digits blurred, drawn additively
    'RK_DigitsGlow': font_block('Rajdhani', DIGITS_T, 700, blur=4, additive=1),
    # the cyan copy of the digits a unit to the right (the red one is the ghost to the left): added, not drawn over
    'RK_DigitsSplit': font_block('Rajdhani', DIGITS_T, 700, additive=1),
    'RK_MaxNum': font_block('Rajdhani SemiBold', MAXNUM_T, 600),
    'RK_ReserveNum': font_block('Rajdhani SemiBold', RESERVE_T, 600),
    'RK_StreakNum': font_block('Rajdhani', 9, 700),           # "03": 16 px
    'RK_StripNum': font_block('Rajdhani', 11, 700),
    'RK_FloatNum': font_block('Rajdhani', 15, 700, outline=1),      # health and metal gained or spent: over the scene
    'RK_Hint': font_block('Share Tech Mono', 8, 400, outline=1),
    'RK_UberNum': font_block('Rajdhani', 15, 700),            # the Über card's percent: 44 px           # counts on the meter strips: 19 px
    'RK_StripLabel': font_block('Share Tech Mono', 7, 400),   # the game's meter names: 14 px mono
    # under the timer, straight over the scene (the sky, more often than not): the time a capture adds
    'RK_TimeAdd': font_block('Rajdhani', 11, 700, outline=1),
    # target ID: its card is mostly see-through, so the lettering carries a shadow of its own
    'RK_TidName': font_block('Tektur SemiBold', 11, 600, dropshadow=1),   # the name: 20 px
    # its second line (a Medic's ÜberCharge, a building's upgrade progress...): the name's face, 18 px
    'RK_TidData': font_block('Tektur SemiBold', 8, 600, dropshadow=1),
    'RK_TidHealth': font_block('Rajdhani', 15, 700, outline=1),        # the health chip's number: 26 px
    # kill feed names: Tektur (build.GAME_FACE), 24 px. Rajdhani and Share Tech Mono have no Cyrillic, and names in
    # them would come out as boxes; Tektur does
    'RK_Feed': font_block('Tektur SemiBold', 11, 600),
    'RK_Timer': font_block('Rajdhani', 18, 700),                      # round timer: 32 px
    'RK_TimerHalf': font_block('Rajdhani', 11, 700),                  # KOTH in a match: two times in one box
    'RK_Captures': font_block('Rajdhani', 14, 700),                   # CTF: a team's captures, two figures to a cell
    'RK_Limit': font_block('Rajdhani', 8, 700),                       # CTF on GLASS: the capture limit (tex_ctf_glass)
    'RK_SlotTime': font_block('Rajdhani', 7, 700, outline=1),         # respawn seconds on a teammate's slot
    'RK_QueueLine': font_block('Rajdhani', 10, 700, outline=1),       # "Searching for a match" (extras.queue_status)
    'RK_EventBig': font_block('Rajdhani', 22, 700, outline=1),        # PASS Time's events (patch_passtime)
    'RK_Event': font_block('Rajdhani', 14, 700, outline=1),
    # the tracked achievements, straight over the scene at the top left: the stock's were drawn additively, so they
    # faded away over a bright sky
    'AchievementTracker_Name': font_block('Rajdhani', 9, 700, outline=1),
    'AchievementTracker_NameGlow': font_block('Rajdhani', 9, 700, additive=1, blur=3),      # lies on the name
    'AchievementTracker_Desc': font_block('Tektur SemiBold', 7, 600, outline=1),
    'RK_Damage': font_block('Rajdhani', 14, 700, outline=1),          # damage numbers: 24 px
    'RK_DamageBig': font_block('Rajdhani', 17, 700, outline=1),       # 30 px
    # chat history: 23 px with a shadow (17 read too small). Its own name, set in basechat.res, so ChatFont can
    # follow the game's sizes below
    'RK_Chat': font_block('Tektur SemiBold', 11, 600, dropshadow=1),
    'ChatFont': chat_font_block(),
}
import minmode  # noqa: E402  the MINMODE layout (cl_hud_minmode 1)
FONTS.update(minmode.fonts(font_block))


# ------------------------------------------------------------------ drawing in screen pixels
class Px:
    """A texture for a box wu x hu HUD units, drawn in 1080p screen pixels (the preview's coordinates) at k texture
    pixels per screen pixel."""

    def __init__(self, wu, hu, k=2.0):
        self.W, self.H, self.k = wu * PX, hu * PX, k
        self.t = Tex(max(1, round(self.W * k)), max(1, round(self.H * k)), ss=2)

    def _p(self, pts):
        return [(x * self.k, y * self.k) for x, y in pts]

    def poly(self, pts, fill):
        self.t.poly(self._p(pts), fill)

    def outline(self, pts, fill, width=1.0):
        self.t.outline(self._p(pts), fill, width * self.k)

    def line(self, pts, fill, width=1.0):
        self.t.line(self._p(pts), fill, width * self.k)

    def rect(self, x0, y0, x1, y1, fill):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fill)

    def rects(self, boxes, fill):
        k = self.k
        self.t.rects([(a * k, b * k, x * k, y * k) for a, b, x, y in boxes], fill)

    def text(self, x, y, s, fnt, fill, anchor='la', spacing=0.0):
        return self.t.text(x * self.k, y * self.k, s, (fnt[0], fnt[1] * self.k), fill, anchor, spacing * self.k) / self.k

    def width(self, s, fnt):
        return self.t.width(s, (fnt[0], fnt[1] * self.k)) / self.k

    def mixed(self, x, y, runs, anchor='lm'):
        if anchor[0] == 'r':
            x -= sum(self.width(t, f) for t, f, _ in runs)
        for t, f, col in runs:
            x += self.text(x, y, t, f, col, 'l' + anchor[1])
        return x

    def dots(self, x0, y0, x1, y1, color, alpha, step=4):
        self.rects([(x, y, x + 1, y + 1) for y in range(int(y0) + 2, int(y1) - 1, step)
                    for x in range(int(x0) + 2, int(x1) - 1, step)], c(color, alpha))

    def scan(self, x0, y0, x1, y1, color, alpha, step=3):
        self.rects([(x0, y, x1, y + 1) for y in range(int(y0), int(y1), step)], c(color, alpha))

    def hatch(self, x0, y0, x1, y1, color, alpha, step=6, width=2.0):
        k = self.k
        self.t.hatch(x0 * k, y0 * k, x1 * k, y1 * k, color, alpha, step * k, width * k)

    def brackets(self, x0, y0, x1, y1, arm, color, width=1.0):
        k = self.k
        self.t.brackets(x0 * k, y0 * k, x1 * k, y1 * k, arm * k, color, width * k)

    def result(self):
        return self.t.result()


# Beyond the Wall: the HUD's crimson is torn by the wall's light, a red copy to the left and a cyan one to the right
SPLIT_R = (255, 20, 60)
SPLIT_C = (0, 214, 255)


def scan_in(p, pts, color, alpha, step=3):
    """Scan lines across a convex shape, each clipped to it."""
    ys = [y for _, y in pts]
    for y in np.arange(min(ys) + 1, max(ys) - 1, step):
        xs = []
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
            if (ay - y) * (by - y) <= 0 and ay != by:
                xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
        if len(xs) >= 2:
            p.rect(min(xs) + 1, y, max(xs) - 1, y + 1, c(color, alpha))


def torn(p, pts, seed=1, col=RED, a=150, split=True, gaps=0.22, seg=46, node=2.0):
    """The HUD's hairline round a shape, bitten in places, with a faint red copy left of it and a cyan one right of
    it, and a node on every corner."""
    r = np.random.default_rng(seed)
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        n = max(2, int(math.hypot(bx - ax, by - ay) / seg))
        for i in range(n):
            if r.random() < gaps:
                continue
            t0, t1 = i / n, (i + r.uniform(0.6, 1.0)) / n
            p0 = (ax + (bx - ax) * t0, ay + (by - ay) * t0)
            p1 = (ax + (bx - ax) * t1, ay + (by - ay) * t1)
            if split:
                p.line([(p0[0] - 1.5, p0[1]), (p1[0] - 1.5, p1[1])], c(SPLIT_R, 70), 1)
                p.line([(p0[0] + 1.5, p0[1]), (p1[0] + 1.5, p1[1])], c(SPLIT_C, 45), 1)
            p.line([p0, p1], c(col, a), 1)
    for (x, y) in pts:
        p.rect(x - node, y - node, x + node, y + node, c(col))


def tears(p, x0, y0, x1, y1, n=4, seed=1, col=HOT, alpha=170):
    """Glitch tears: thin bars of crimson and white with a cyan sliver under some (flickered in game; nothing under
    them moves)."""
    r = np.random.default_rng(seed)
    for _ in range(n):
        y = r.uniform(y0, y1)
        h = r.choice([1, 1.5, 2, 2, 3, 4])
        lo = min(24, (x1 - x0) * 0.3)
        xa = r.uniform(x0, x1 - lo)
        w = r.uniform(lo, max(lo + 1, (x1 - x0) * 0.55))
        p.rect(xa, y, min(x1, xa + w), y + h, c(col if r.random() < 0.65 else WHITE, alpha * r.uniform(0.45, 1.0)))
        sx0, sx1 = xa + r.uniform(2, 10), min(x1, xa + w * r.uniform(0.2, 0.6))
        if r.random() < 0.6 and sx1 > sx0 + 1:
            p.rect(sx0, y + h, sx1, y + h + 1, c(SPLIT_C, 110))


def static_bits(p, x0, y0, x1, y1, seed=3, density=0.35, col=RED, cell=2.0):
    """A patch of the wall's static: short runs of cells at random strengths."""
    r = np.random.default_rng(seed)
    boxes = {}
    y = y0
    while y < y1:
        x = x0
        while x < x1:
            if r.random() < density:
                w = cell * r.choice([1, 1, 2, 3, 5])
                a = int(r.uniform(60, 240)) // 30 * 30
                boxes.setdefault(a, []).append((x, y, min(x1, x + w), y + cell))
                x += w
            x += cell
        y += cell
    for a, bs in boxes.items():
        p.rects(bs, c(col, a))


def signal_bars(p, x, y, col=RED, lit=4):
    """SIG and five rising bars: the card's link to the wall."""
    p.text(x, y, 'SIG', ('mono', 9), c(GREY), 'lm')
    for i in range(5):
        h = 3 + i * 2
        p.rect(x + 22 + i * 5, y + 5 - h, x + 25 + i * 5, y + 5, c(col if i < lit else (66, 64, 70)))


def dot_screen(p, x0, y0, x1, y1, cell=3.0, alpha=120):
    """A dot-matrix screen over a picture the game draws (the live model, a class portrait): dark between round
    windows, so what shows through reads as dots."""
    im = p.t.im
    s = im.width / p.W                       # internal px per screen px
    X0, Y0, X1, Y1 = (int(round(v * s)) for v in (x0, y0, x1, y1))
    hh, ww = Y1 - Y0, X1 - X0
    cs = cell * s
    yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
    dx = (xx % cs) - cs / 2 + 0.5
    dy = (yy % cs) - cs / 2 + 0.5
    hole = np.clip(1.2 - np.sqrt(dx * dx + dy * dy) / (cs * 0.46), 0, 1)
    layer = np.zeros((hh, ww, 4), np.uint8)
    layer[..., 3] = np.clip((1 - hole) * alpha, 0, 255).astype(np.uint8)
    im.alpha_composite(Image.fromarray(layer, 'RGBA'), (X0, Y0))


def glass(p, x0, y0, x1, y1, cut=None, cut_px=14, alpha=PANEL_A, edge=150, texture=True, seed=1, fill=PANEL,
          wall='right'):
    """Black glass with faint scan lines, one cut corner and the torn crimson hairline (torn)."""
    cuts = {cut: cut_px} if cut else {}
    shape = chamfer(x0, y0, x1, y1, **cuts)
    p.poly(shape, c(fill, alpha))
    if texture:
        scan_in(p, shape, WHITE, 10)
    if wall and (x1 - x0) >= 150 and (y1 - y0) >= 40:
        wall_in(p, shape, x0, y0, x1, y1, wall)
    inner = {k: max(0.0, v - 0.5) for k, v in cuts.items()}
    torn(p, chamfer(x0 + 0.5, y0 + 0.5, x1 - 0.5, y1 - 0.5, **inner), seed=seed, a=min(255, edge + 50))
    # the cut corner hot
    for key, (cx, cy, dx, dy) in (('tl', (x0, y0, 1, 1)), ('tr', (x1, y0, -1, 1)), ('br', (x1, y1, -1, -1)),
                                  ('bl', (x0, y1, 1, -1))):
        k = cuts.get(key, 0)
        if k:
            p.line([(cx + dx * (k + 22), cy + dy * 0.8), (cx + dx * k, cy + dy * 0.8), (cx + dx * 0.8, cy + dy * k),
                    (cx + dx * 0.8, cy + dy * (k + 22))], c(HOT, 255), 1.6)


def wall_in(p, shape, x0, y0, x1, y1, side='right', strength=0.5):
    """The Blackwall's pattern (build_art.wall_texture) inside a shape, fading in towards one side."""
    from build_art import wall_texture
    from PIL import ImageChops, ImageDraw
    im = p.t.im
    s = p.k * p.t.ss
    X0, Y0, X1, Y1 = (int(round(v * s)) for v in (x0, y0, x1, y1))
    ww, hh = max(1, X1 - X0), max(1, Y1 - Y0)
    pat = wall_texture().resize((ww, hh), Image.BICUBIC)
    ramp = Image.new('L', (ww, 1))
    px = ramp.load()
    for x in range(ww):
        f = x / max(1, ww - 1)
        px[x, 0] = int(255 * strength * (f if side == 'right' else 1 - f) ** 1.3)
    clip = Image.new('L', (ww, hh), 0)
    ImageDraw.Draw(clip).polygon([((px_ * s) - X0, (py_ * s) - Y0) for px_, py_ in shape], fill=255)
    pat.putalpha(ImageChops.multiply(ImageChops.multiply(pat.split()[3], ramp.resize((ww, hh))), clip))
    im.alpha_composite(pat, (X0, Y0))


_TABLE = []


def wall_glyphs(p, x, y, n, size=18, seed=1, color=RED, alpha=235, step=None):
    """A row of the Blackwall's own glyphs (Cyberpunk 2077's blackwall_character_table, an 8 x 8 sheet), n of them
    from (x, y) in the painter's pixels; the same ones every build."""
    if not _TABLE:
        _TABLE.append(Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'art', 'cp2077',
                                              'blackwall_character_table.png')).convert('L'))
    s = p.k * p.t.ss
    px = max(1, round(size * s))
    for i in range(n):
        v = zlib.crc32(('%d|%d' % (seed, i)).encode())
        col, row = v % 8, 2 + (v >> 5) % 6
        g = _TABLE[0].crop((col * 64, row * 64, col * 64 + 64, row * 64 + 64)).resize((px, px), Image.LANCZOS)
        im = Image.new('RGBA', (px, px), color + (0,))
        im.putalpha(g.point(lambda q: int(q * alpha / 255)))
        p.t.im.alpha_composite(im, (round((x + i * (step or size + 2)) * s), round(y * s)))


def tag_label(p, x, y, en, jp=None, color=RED):
    """ui_kit.label: ■ 体力 // HEALTH."""
    p.rect(x, y - 3.5, x + 7, y + 3.5, c(color))
    runs = []
    if jp:
        runs += [(jp, ('jp5', 11), c(color)), ('  //  ', ('mono', 11), c(color, 150))]
    runs.append((en, ('mono', 12), c(color)))
    return p.mixed(x + 13, y, runs)


def vsegs(p, x0, y0, x1, y1, n, color, alpha, gap=2.0):
    h = (y1 - y0 - gap * (n - 1)) / n
    p.rects([(x0, y1 - i * (h + gap) - h, x1, y1 - i * (h + gap)) for i in range(n)], c(color, alpha))


def hsegs(p, x0, y0, x1, y1, n, color, alpha, gap=2.0):
    w = (x1 - x0 - gap * (n - 1)) / n
    p.rects([(x0 + i * (w + gap), y0, x0 + i * (w + gap) + w, y1) for i in range(n)], c(color, alpha))


def mul_texture(wu, hu, n, vertical=False, gap=2.0, k=4.0, thirds=False, color=RED):
    """Modulate sheet for a bar the game paints white: crimson windows (white x crimson = the preview's crimson, the
    grey track goes deep crimson) with black gaps between n segments. Opaque: the shader only multiplies.
    thirds: the sheet is three times the bar's width and only its middle third has windows (see GAUGE_FILL)."""
    p = Px(wu, hu, k)
    p.rect(0, 0, p.W, p.H, c((0, 0, 0)))
    x0, x1 = (p.W / 3, p.W * 2 / 3) if thirds else (0, p.W)
    (vsegs if vertical else hsegs)(p, x0, 0, x1, p.H, n, color, 255, gap)
    return p.result()


# ------------------------------------------------------------------ geometry
# health card: the preview's (56, 818)-(476, 964); everything inside is placed from the card's top-left in units
CARD = (25, 364, 187, 65)
PHOTO = (4, 4, 55, 57)                        # the portrait, 8 px in
LX = 65                                       # the text column (preview x0 + 146)
DIGITS = (LX, u(top_for_baseline('Rajdhani', DIGITS_T, 102)), 57, DIGITS_T)      # "142": baseline 102 px down
SLASH_W = 5                                   # "/" column of the slash borders
MAX_X = u(274)                                # "/ 200" starts 128 px right of the digits
MAX_TOP = u(top_for_baseline('Rajdhani SemiBold', MAXNUM_T, 100))
MAX_NUM_X = u(274 + 15.84)                    # the number after "/ " (Rajdhani SemiBold 24.7 px: "/ " = 15.8 px)
GAUGE = (176, 14, 5, 44)                      # (396, 32)-(408, 132) px: 16 segments
# game: the health fill is the material hud/health_color, which sv_pure servers (Valve's) keep stock: a cross. So the
# fill panel is three gauges wide, centred on the gauge: the middle third, the cross's upright, is a straight bar on
# every server, and the outer thirds (the cross's arms; our own plain fill there off Valve's servers) are covered by
# two opaque pieces of the card cut from the card's own art (GAUGE_SIDES), so they vanish into it. The gauge's Modulate
# sheet covers the gauge alone: lit segments in the team's colour, the unlit ones dim, thin black gaps; no box round it
GAUGE_FILL = (GAUGE[0] - GAUGE[2], GAUGE[1], GAUGE[2] * 3, GAUGE[3])
# the pieces either side are pinned to the gauge's sheet (pin_to_sibling): vgui cuts every position and size to whole
# pixels on its own, and a piece placed by its own numbers could stop a pixel short of the gauge and let a line of
# the fill through. The left one reaches 2 units past the fill, the right one to the card's edge
GAUGE_SIDES = {'l': (GAUGE[0] - GAUGE[2] - 2, GAUGE[1], GAUGE[2] + 2, GAUGE[3]),
               'r': (GAUGE[0] + GAUGE[2], GAUGE[1], CARD[2] - GAUGE[0] - GAUGE[2], GAUGE[3])}
# HUD Settings' HEALTH BAR (picks.py 'hpbar', through update.bat): CLASSIC, the thin 16-segment gauge above, or
# PILLAR, a wider column in the card's right end (same card, same size): a liquid fill with scanlines and glitch
# slices, framed, with a 75 / 50 / 25 scale beside it. The game fills it the same way (the middle third of a panel
# three gauges wide, the outer thirds under pieces of the card)
GAUGES = {'classic': (176, 14, 5, 44), 'pillar': (167, 12, 9, 47)}
HPBAR = 'classic'
# PILLAR's overheal is a second level in the column, over the health's: the game grows PlayerStatusHealthBonusImage
# from its own box by up to HealthBonusPosAdj on every side, in step with the overheal (none at full health, all at the
# most a Medic gives). Its box is a flat line on the column's foot, OVER_WIDE column heights wide, and its picture is
# clear but for a band down the middle of its upper half (tex_overheal): the band climbs the column from the foot to the
# top. The box is that wide so its growth sideways hardly widens the band: it always covers the column's width, and
# what it gains goes under the side pieces. A bright line with its light rides on the band's top edge
# (tex_overheal_line: pinned to the game's panel, which vgui follows as it grows). The game's panel itself has a place
# of its own, no pin: the game moves it by code, and a pinned panel goes the other way (GAUGE_PINS).
# The game grows the same image near death too (tf_hud_playerstatus.cpp), so there the HUD's animations keep it unseen
# (HudHealthDyingPulse alpha 0, HudHealthBonusPulse 255).
OVER_WIDE = 10
OVER_SPARE = 1.5   # the band is this many units wider than the column either side
# HealthBonusPosAdj is a plain int in the game: screen pixels, not HUD units (overheal_adj). The player's screen height,
# when the build knows it (set_screen)
SCREEN_H = None


def overheal_adj(units, room=0):
    """HealthBonusPosAdj for a growth of `units` HUD units on this build's screen (SCREEN_H). When the build does not
    know the screen: as much as stays inside `units` and the `room` above them that hides the rest on a screen of
    720 lines, the lowest anyone plays on (on a higher one the level then stops short of the top)."""
    if SCREEN_H:
        return max(1, int(units * SCREEN_H / 480))
    return max(1, int((units + room) * 720 / 480))


def overheal_box(gauge):
    """The overheal image's box: a flat line on the gauge's foot, centred on it (see OVER_WIDE)."""
    x, y, w, h = gauge
    return x - OVER_WIDE * h // 2, y + h, w + OVER_WIDE * h, 0


# the tags' sheet over the gauge reaches this many units past it either side, and the dark track under it on all sides,
# both under the plate. vgui cuts each place and size to whole pixels on its own: as large as the gauge, they could end
# a pixel before the plate's window does, and there the white fill, three gauges wide, or the game's world showed as a
# thin bright line (at 1600x900 and 1680x1050)
SHEET_SPARE = 1


def sheet_spare(img, wu):
    """A gauge's sheet, wu units wide, with its edges drawn out by SHEET_SPARE units on both sides."""
    a = np.asarray(img)
    n = round(a.shape[1] * SHEET_SPARE / wu)
    return Image.fromarray(np.pad(a, ((0, 0), (n, n), (0, 0)), 'edge'), 'RGBA')


def track_box(gauge):
    """The dark track's box under a tag's gauge (gauge_track)."""
    x, y, w, h = gauge
    return dict(xpos=x - SHEET_SPARE, ypos=y - SHEET_SPARE, wide=w + 2 * SHEET_SPARE, tall=h + 2 * SHEET_SPARE)


def gauge_track(gauge, marks):
    """A tag's gauge under its fill, opaque dark, SHEET_SPARE units larger than it on all sides: marks(p, x0, y0, x1, y1)
    draws the empty gauge's faint marks where the gauge is."""
    n = SHEET_SPARE
    p = Px(gauge[2] + 2 * n, gauge[3] + 2 * n, k=4)
    p.rect(0, 0, p.W, p.H, c(CARD_FILL))
    marks(p, n * PX, n * PX, p.W - n * PX, p.H - n * PX)
    return p.result()


# how each piece round the gauge is pinned to it: (its own corner, the gauge's), corner on corner with no offset.
# vgui counts a pinned panel's xpos / ypos outward from the corner it is pinned to: at a sibling's left or top edge a
# positive one goes left / up, at its right or bottom edge right / down. So an offset at a left or top corner has the
# sign turned round (patch_targetid), and a panel the game moves by code gets no pin there: it would move the wrong way.
# 't' and 'b' (PILLAR) are caps over and under the column. After a change to a lower resolution without an update the
# overheal can climb past the column's top (HealthBonusPosAdj is in pixels), and goes under the first, which ends short
# of the card's cut corner; the light under the overheal's line reaches past the column's foot while there is only a
# little overheal, and goes under the second: it stood out there as a white stub, wider than the column
GAUGE_PINS = {'l': ('PIN_TOPRIGHT', 'PIN_TOPLEFT'), 'r': ('PIN_TOPLEFT', 'PIN_TOPRIGHT'),
              't': ('PIN_CENTER_BOTTOM', 'PIN_CENTER_TOP'), 'b': ('PIN_CENTER_TOP', 'PIN_CENTER_BOTTOM')}
CAP_SIDE = 2       # the caps reach this far past the column either side
CAP_TOP = 1        # and up or down to here from the card's edge, inside its outline


def set_hpbar(mode):
    global GAUGE, GAUGE_FILL, GAUGE_SIDES, HPBAR
    HPBAR = mode if mode in GAUGES else 'classic'
    GAUGE = GAUGES[HPBAR]
    GAUGE_FILL = (GAUGE[0] - GAUGE[2], GAUGE[1], GAUGE[2] * 3, GAUGE[3])
    GAUGE_SIDES = {'l': (GAUGE[0] - GAUGE[2] - 2, GAUGE[1], GAUGE[2] + 2, GAUGE[3]),
                   'r': (GAUGE[0] + GAUGE[2], GAUGE[1], CARD[2] - GAUGE[0] - GAUGE[2], GAUGE[3])}
    if HPBAR == 'pillar':
        foot = GAUGE[1] + GAUGE[3]
        GAUGE_SIDES['t'] = (GAUGE[0] - CAP_SIDE, CAP_TOP, GAUGE[2] + 2 * CAP_SIDE, GAUGE[1] - CAP_TOP)
        GAUGE_SIDES['b'] = (GAUGE[0] - CAP_SIDE, foot, GAUGE[2] + 2 * CAP_SIDE, CARD[3] - CAP_TOP - foot)


import picks as _picks
set_hpbar(_picks.get('hpbar'))   # the default until the build reads the pick (previews, mockup.py)
# the digits' bloom and their offset ghost are drawn white, and a Modulate sheet in the team's colour over them (under
# the white digits) turns them crimson on RED and azure on BLU: labels cannot change colour with the team, pictures
# can. Round its core it fades to white (no change). Multiplied, the dark card round the digits would go near black
# too, a dark box behind them; an additive sheet over the same box first adds back what the multiply takes from the
# card (tex_team_add), so the card looks the same under it and only the white lettering takes the colour
DIGITS_MUL = (60, 14, 127 - 60, 54 - 14)      # card-local units: the bloom and ghost of up to three digits
DIGITS_FEATHER = (2, 5, 6, 6)                 # left (the portrait is close), top, right, bottom
STREAK = (LX, 52, 104, 9)                     # the 撃破 STREAK 03 row, centred 18 px over the card's foot
STREAK_NUM_X = u(24.47 + 38.91 + 7.03)        # after "撃破 " (jp 11) + "STREAK" (mono 12) + "  " (Rajdhani 16)
# ammo card: (1508, 856)-(1864, 964), 56 px from the right edge
AMMO = (183, 380, 158, 48)                    # xpos is from the right edge
AMMO_DIGITS = (0, u(top_for_baseline('Rajdhani', DIGITS_T, 92)), u(238), DIGITS_T)   # right edge 118 px in from the card's
RES_X = u(250)                                # "/ 20" 106 px in from the card's right edge
RES_TOP = u(top_for_baseline('Rajdhani SemiBold', RESERVE_T, 90))
RES_NUM_X = u(250 + 18.09)
AMMO_NOCLIP_DX = 18                             # see patch_ammo
AMMO_DIGITS_MUL = (46, 10, 110 - 46, 48 - 10)  # the team sheet over the clip's bloom and ghost (see DIGITS_MUL)
AMMO_FEATHER = (7, 5, 2, 5)                     # left, top, right ("/ 20" is close), bottom
# item meter strip: (1612, 818)-(1864, 848); more meters stack up from it
STRIP = (137, 364, 112, 13)
STRIP_STEP = 15
STRIP_LABEL = (5, 3, 40, 7)
STRIP_BAR = (46, 5, 60, 4)                    # (104, 11)-(240, 19) px: 22 segments
STRIP_NUM = (46, 1, 60, 11)
KART_COUNT_W = 24                             # the count beside a bar (the Halloween kart's damage, "150%")
STRIP_COUNT = (0, 1, 112, 11)                 # a strip's count (stickies, metal, revenge...): centred on the strip
CENTER = ('c-56', 340)                        # MINMODE: sticky / ÜberCharge centred between the plates (minmode.MM_Y)
CHARGE_H = 4                                  # the charge-up bar under the centre strip, as long as the strip
# target ID: (806, 600)-(1114, 648)
TID_Y, TID_H = u(600), u(48)
TID_SIGN = 6   # the picture before a killstreak's or a clip's number on the second line (patch_targetid)
# Two layouts, picked in HUD Settings (cl_hud_minmode). The boxes above are the preview's: the cards in the bottom
# corners, the old CORNERS layout; since 0.9 the *_minmode keys hold MINMODE instead (minmode.py). The default, CENTRED, pulls both cards in toward the
# crosshair, their inner edges INNER units either side of the screen's centre, at the same height (plain keys). As in
# the Hueco Mundo HUD: health from c-347 to c-160, ammo from c160 to c318 (Hueco's blocks span c-365..c-159 and
# c188..c318), clear of the payload bar (c-149..c149) and the CTF rings between them.
INNER = 160
# In CENTRED the two cards sit on one line, their middles at CENTRE_LINE (the corner layout keeps the preview's: both
# cards' feet on its bottom line), low like Hueco's (its health box centred at 381, ammo's foot at 410) and above
# the objective strip at the bottom; the centre strip sits on the same line between them. At 396 the health card is as
# high as in the corner layout (386 read as too high in the game); a Spy's disguise card under it stays clear.
CENTRE_LINE = 396
CP_GAP = 3                      # units between the control points' icons and the screen's foot, and between two rows of them
CP_ICON = 33                    # their size (controlpointicon.res, the game's own)
HEALTH_DY = round(CENTRE_LINE - (CARD[1] + CARD[3] / 2))
AMMO_DY = round(CENTRE_LINE - (AMMO[1] + AMMO[3] / 2))
# HUD Settings' DISTANCE (picks.py, through update.bat) moves the CENTRED cards: CLOSE (INNER 160, the default), WIDE
# (195), or CORNERS, the cards at the screen's sides (CORNER_EDGE, left / right anchored) at the preview's height (feet on
# its bottom line, clear of a Spy's disguise card under the health card), the item strips over the ammo card. On 16:9
# the three are about 35 units apart. MINMODE is not changed by it.
SPREADS = {'close': 160, 'wide': 195}
CORNERS = False
CORNER_EDGE = 8                               # CORNERS: the cards this far from the screen's sides
CORNER_PULL = CARD[0] - CORNER_EDGE           # how far out of the preview's boxes (25 from the edge) they move


SPREAD_MODE = 'close'
# The player's screen width in units (480 high), when the build knows it (extras.screen_units: TF2's video.txt). CLOSE
# and WIDE are offsets from the centre made for widescreen: on 4:3 (640 units) and 5:4 (600) the health card's outer end
# went off the left side (27 / 47 units, half the portrait). There the cards come in until the wider (health) card ends
# CORNER_EDGE in from the side; a card size change keeps that outer end (cardsize.py), so every size fits.
SCREEN_W = None
INNER_MIN = 70                                # not closer than this to the crosshair (the Über card spans c-60..c60)


def set_screen(units, height=None):
    global SCREEN_W, SCREEN_H
    SCREEN_W = units
    SCREEN_H = height


def set_spread(mode):
    """CORNERS+ ('cornersplus'): CORNERS down at the screen's foot (CORNER_EDGE up from it); a Spy's disguise card,
    under the health card otherwise, goes over it (patch_hudlayout). LARGE cards have no room down there beside the
    objective on 4:3 and 5:4 (the health card lay on a flag, a control point, the payload's start): CORNERS then, all
    but MINMODE's plates (minmode.LOW)."""
    global INNER, CORNERS, HEALTH_DY, AMMO_DY, SPREAD_MODE
    CORNERS = mode in ('corners', 'cornersplus')
    INNER = SPREADS.get(mode, 160)
    if SCREEN_W and not CORNERS:
        INNER = max(INNER_MIN, min(INNER, int(SCREEN_W / 2 - CORNER_EDGE - CARD[2])))
    import cardsize
    if mode == 'cornersplus' and cardsize.over_flag():
        mode = 'corners'
    SPREAD_MODE = mode
    if mode == 'cornersplus':
        HEALTH_DY = 480 - CORNER_EDGE - (CARD[1] + CARD[3])
        AMMO_DY = 480 - CORNER_EDGE - (AMMO[1] + AMMO[3])
    else:
        HEALTH_DY = 0 if CORNERS else round(CENTRE_LINE - (CARD[1] + CARD[3] / 2))
        AMMO_DY = 0 if CORNERS else round(CENTRE_LINE - (AMMO[1] + AMMO[3] / 2))


# ------------------------------------------------------------------ textures
def card_alpha(glassy=None):
    """The health and ammo cards' alpha: opaque, or HUD Settings' PANELS: GLASS (picks.GLASS_A)."""
    import picks
    if glassy is None:
        glassy = picks.get('panels') == 'glass'
    return picks.GLASS_A if glassy else 255


def tex_health(glassy=None):
    x, y, w, h = CARD
    p = Px(w, h)
    # opaque and even (CARD_FILL): the pieces either side of the gauge are cut from it and the digits' sheets are
    # worked out for it, so neither shows as a box. PANELS: GLASS lets the scene through, all but the gauge's
    # housing (gauge_housing), which stays opaque so the pieces over it still match the card
    alpha = card_alpha(glassy)
    glass(p, 0, 0, p.W, p.H, cut='tr', cut_px=18, seed=11, alpha=alpha, fill=CARD_FILL, texture=False)
    tag_label(p, LX * PX, 18, 'INTEGRITY', '完全性')
    # game: the HUD is not told the player's class; the corner carries the card's link to the wall instead
    signal_bars(p, p.W - 92, 18)
    # the gauge's unlit segments: the gauge's sheet multiplies them into dim slots of the team's colour; the fill
    # (white under the sheet) covers them as it rises
    gx, gy, gw, gh = (v * PX for v in GAUGE)
    if HPBAR == 'pillar':
        pillar_frame(p, gx, gy, gw, gh)
    else:
        vsegs(p, gx, gy, gx + gw, gy + gh, 16, WHITE, 70)
    lx = LX * PX
    p.line([(lx, p.H - 32), (lx + 120, p.H - 32)], c(RED, 70), 1)
    p.line([(lx + 134, p.H - 32), (p.W - 40, p.H - 32)], c(RED, 70), 1)
    wall_glyphs(p, p.W - 132, p.H - 27, 4, 16, seed=41)    # the wall's glyphs at the foot, right of the streak
    im = p.result()
    return gauge_housing(im) if alpha < 255 else im


HOUSING_RAMP = 26   # units over which the glass thickens into the gauge's housing


def gauge_housing(im):
    """PANELS: GLASS: the card's right end is opaque, from the gauge's left side piece to the edge (the pieces over the
    stock cross's arms are opaque and must match the card under them), as SOLID draws it. Left of it the glass
    thickens into it over HOUSING_RAMP units: a hard edge there cut through the SIG meter and read as a box."""
    k = im.width / (CARD[2] * PX)
    a = np.asarray(im, np.float32) / 255
    x = (np.arange(im.width) + 0.5) / (PX * k)
    t = np.clip((x - (GAUGE_SIDES['l'][0] - 1 - HOUSING_RAMP)) / HOUSING_RAMP, 0, 1)
    under = (t * t * (3 - 2 * t))[None, :, None] * (a[..., 3:4] > 0)     # the opaque card's strength under the art
    fill = np.array(CARD_FILL, np.float32) / 255
    alpha = a[..., 3:4] + under * (1 - a[..., 3:4])
    rgb = (a[..., :3] * a[..., 3:4] + fill * under * (1 - a[..., 3:4])) / np.maximum(alpha, 1e-4)
    out = np.dstack([np.where(alpha > 0, rgb, a[..., :3]), alpha])
    return Image.fromarray((out * 255 + 0.5).clip(0, 255).astype(np.uint8), 'RGBA')


def pillar_frame(p, gx, gy, gw, gh):
    """PILLAR's part of the card (px): the empty column's faint scanlines (dim in the team's colour under the sheet),
    a frame round it and the 75 / 50 / 25 scale on its right (25 hot: the danger line), HP at its foot."""
    p.rect(gx, gy, gx + gw, gy + gh, c(WHITE, 22))
    p.rects([(gx, y, gx + gw, y + 1) for y in np.arange(gy + 1, gy + gh, 3)], c(WHITE, 26))
    p.outline([(gx - 2, gy - 2), (gx + gw + 2, gy - 2), (gx + gw + 2, gy + gh + 2), (gx - 2, gy + gh + 2)],
              c(RED, 170), 1)
    for pct in (75, 50, 25):
        y = gy + gh * (1 - pct / 100)
        col = HOT if pct == 25 else RED
        p.line([(gx + gw + 3, y), (gx + gw + 7, y)], c(col, 230), 1)
        p.text(gx + gw + 8, y, str(pct), ('mono', 8), c(HOT if pct == 25 else GREY, 235), 'lm')
    p.text(gx + gw + 6, gy + gh - 2, 'HP', ('mono', 8), c(WHITE, 220), 'ls')


def pillar_mul(wu, hu, k=4.0):
    """PILLAR's Modulate sheet: the white fill turns into the column's liquid, hot at the top fading to crimson at
    the foot, darker scanlines every 3 px and a few hot glitch slices. Opaque: the shader only multiplies."""
    p = Px(wu, hu, k)
    W, H = p.W, p.H
    for y in np.arange(0, H, 1.0):
        t = y / H
        col = tuple(int(HOT[i] * (1 - t) * 0.6 + RED[i] * (0.4 + t * 0.6)) for i in range(3))
        if int(y) % 3 == 0:
            col = tuple(int(v * 0.62) for v in col)
        p.rect(0, y, W, y + 1, c(col))
    r = np.random.default_rng(4)
    for _ in range(5):
        y = r.uniform(4, H - 4)
        x0 = r.choice([0.0, W * 0.35])
        p.rect(x0, y, x0 + W * 0.65, y + 2, c(HOT))
    return p.result()


# how white the overheal's band is from its top (0) to its foot (1): the health card's, under the line that rides on it
# (tex_overheal_line), and the tag's, whose own top is the line: a line of its own would show at the gauge's foot, in
# the plate's window, on the screens where vgui's rounding ends the gauge a pixel early (no animation hides it there)
OVER_BAND = (0, 0.06, 0.25, 1), (0.9, 0.52, 0.2, 0.02)
TAG_OVER_BAND = (0, 0.16, 0.22, 0.5, 1), (0.97, 0.97, 0.6, 0.28, 0.06)


def tex_overheal(gauge, band=OVER_BAND, w=512, h=128):
    """PILLAR's overheal (OVER_WIDE): a band down the middle of the picture's upper half, over the health's liquid:
    white hot at its top, cooling into the liquid's own colour toward the foot. White: the game makes the panel itself,
    a plain image that cannot follow the team."""
    half = (gauge[2] / 2 + OVER_SPARE) / (gauge[2] + OVER_WIDE * gauge[3])     # of the picture's width
    y = (np.arange(h) + 0.5) / (h / 2)                                         # 0 at the level's top, 1 at the foot
    x = np.abs((np.arange(w) + 0.5) / w - 0.5)
    a = np.where(y < 1, np.interp(y, *band), 0)
    img = np.full((h, w, 4), 255, np.float32)
    img[..., 3] = 255 * a[:, None] * np.clip((half - x) * w + 0.5, 0, 1)[None, :]
    return Image.fromarray(np.rint(img).astype(np.uint8), 'RGBA')


def tex_overheal_line(wu, hu, at, thick=1.3, k=8):
    """The overheal's surface, wu x hu units: a white line `at` units down with a soft light round it, in two pictures:
    the light over the line, and the line with the light under it (patch_health puts both on the level's top edge)."""
    w, h = round(wu * k), round(hu * k)
    y = (np.arange(h) + 0.5) / k - at
    line = np.clip(np.minimum(y + 0.5 / k, thick - y) * k + 0.5, 0, 1)
    light = np.exp(-(np.where(y < 0, -y, np.maximum(0, y - thick)) / 1.9) ** 2) * 0.62
    light *= np.clip(np.minimum(y + at, hu - at - y) / 1.2, 0, 1)              # gone at the picture's edges
    a = np.maximum(line, light)
    img = np.full((h, w, 4), 255, np.float32)
    img[..., 3] = 255 * a[:, None]
    img, cut = np.rint(img).astype(np.uint8), round(at * k)
    return Image.fromarray(img[:cut], 'RGBA'), Image.fromarray(img[cut:], 'RGBA')


OVER_FRAME = (8, 8, 8, 6)     # the lit frame's light: how far past the column (left, top, right, bottom)


def tex_overheal_frame(k=4):
    """PILLAR, while overhealed: the column's frame lit up in the team's colour, its light on the card round it, and
    the liquid's scanlines in the team's colour over the overheal's white."""
    from PIL import ImageDraw, ImageFilter
    l, t, r, b = (v * PX * k for v in OVER_FRAME)
    gw, gh = GAUGE[2] * PX * k, GAUGE[3] * PX * k
    W, H = round(l + gw + r), round(t + gh + b)
    m = Image.new('L', (W, H), 0)
    e = 1.5 * k                                    # the frame's line: 2 px off the column (pillar_frame)
    ImageDraw.Draw(m).rectangle([l - e - k / 2, t - e - k / 2, l + gw + e + k / 2, t + gh + e + k / 2], outline=255,
                                width=round(1.4 * k))
    line = np.asarray(m, np.float32) / 255
    near = np.asarray(m.filter(ImageFilter.GaussianBlur(1.6 * k)), np.float32) / 255 * 1.5
    wide = np.asarray(m.filter(ImageFilter.GaussianBlur(4.5 * k)), np.float32) / 255 * 2.6
    x, y = np.arange(W) + 0.5, np.arange(H) + 0.5
    edge = np.clip(np.minimum(np.minimum(x, W - x)[None, :], np.minimum(y, H - y)[:, None]) / (5 * k), 0, 1)
    a = np.maximum(line, np.clip(near + wide, 0, 0.85) * edge)
    img = np.zeros((H, W, 4), np.float32)
    img[..., :3] = np.array(HOT, np.float32) + (255 - np.array(HOT, np.float32)) * line[..., None] * 0.55
    inside = (x > l)[None, :] * (x < l + gw)[None, :] * ((y > t) * (y < t + gh))[:, None]
    lines = (((y - t) / k).astype(int) % 3 == 0)[:, None] * inside             # as pillar_mul's
    img[..., :3] = np.where(inside[..., None], np.array(RED, np.float32), img[..., :3])
    img[..., 3] = 255 * np.where(inside, lines * 0.6, a)
    return Image.fromarray(np.rint(img).clip(0, 255).astype(np.uint8), 'RGBA')


def gauge_mul():
    """The gauge's Modulate sheet for the picked HEALTH BAR."""
    if HPBAR == 'pillar':
        return pillar_mul(GAUGE[2], GAUGE[3])
    return mul_texture(GAUGE[2], GAUGE[3], 16, vertical=True)


def card_with_gauge(card, frac):
    """HUD Settings' previews: the health card with its gauge filled to frac, as the game draws it (the white fill
    under the gauge's sheet)."""
    k = card.width / (CARD[2] * PX)
    gx, gy, gw, gh = (round(v * PX * k) for v in GAUGE)
    out = card.copy()
    region = np.asarray(out.crop((gx, gy, gx + gw, gy + gh)).convert('RGBA'), np.float32)
    rgb = region[..., :3] * region[..., 3:4] / 255 + np.array(CARD_FILL, np.float32) * (1 - region[..., 3:4] / 255)
    top = round(gh * (1 - frac))
    rgb[top:] = 255
    sheet = np.asarray(gauge_mul().convert('RGB').resize((gw, gh), Image.LANCZOS), np.float32)
    rgb = rgb * sheet / 255
    piece = np.dstack([rgb, np.full((gh, gw), 255, np.float32)]).astype(np.uint8)
    out.paste(Image.fromarray(piece, 'RGBA'), (gx, gy))
    return out


def tex_critical():
    """Near death (HudHealthDyingPulse flickers it in): the wall breaks into the health card. A hot glow inside its
    outline, static and tears over it, the label struck out by INTEGRITY CRITICAL. In the team's colour (a team
    picture): crimson on RED, azure on BLU."""
    x, y, w, h = CARD
    p = Px(w, h)
    p.t.im.alpha_composite(tex_flash(w, h, HOT, 'tr').resize(p.t.im.size, Image.LANCZOS))
    static_bits(p, 4, 4, p.W - 4, p.H - 4, seed=71, density=0.05, col=HOT, cell=1.5)
    tears(p, 0, 30, p.W, p.H - 10, n=9, seed=73)
    lx = LX * PX
    # the warning over the card's label (all of it), short of its SIG meter (p.W - 92), which stays as it is
    label_end = lx + 13 + sum(p.width(t, f) for t, f in (('完全性', ('jp5', 11)), ('  //  ', ('mono', 11)),
                                                         ('INTEGRITY', ('mono', 12))))
    for size, txt in ((12, '  //  INTEGRITY CRITICAL'), (11, '  //  INTEGRITY CRITICAL'), (10, '  //  INTEGRITY CRITICAL'),
                      (12, '  //  CRITICAL')):
        runs = [('警告', ('jp9', 11), c(INK)), (txt, ('mono', size), c(INK))]
        end = lx + 6 + sum(p.width(t, f) for t, f, _ in runs) + 8
        if end <= p.W - 100:
            break
    p.rect(lx - 2, 9, max(end, label_end + 6), 27, c(HOT))
    p.mixed(lx + 6, 18, runs, 'lm')
    return gauge_hole(clip_card(p, 'tr'))


def gauge_hole(im):
    """A health card overlay (near death, overheal) with the gauge cut out of it: it covers the card round the
    gauge, the pieces either side included, and the gauge itself stays clear."""
    k = im.width / CARD[2]
    x, y, w, h = GAUGE
    a = np.asarray(im, np.uint8).copy()
    a[max(0, round((y - 0.5) * k)):round((y + h + 0.5) * k), max(0, round((x - 0.5) * k)):round((x + w + 0.5) * k), 3] = 0
    return Image.fromarray(a, 'RGBA')


def tex_edge_danger():
    """Near death, over the whole screen (stretched from 1024 x 512): the wall seeping in at the edges, a red
    vignette with streaks of static along the left and right edges and rows of it at the top and bottom."""
    w, h = 1024, 512
    x = np.linspace(-1, 1, w, dtype=np.float32)[None, :]
    y = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    d = np.clip((np.maximum(np.abs(x), np.abs(y) * 1.05) - 0.76) / 0.24, 0, 1) ** 1.8
    img = np.zeros((h, w, 4), np.float32)
    img[..., :3] = RED_DIM
    img[..., 3] = d * 150
    out = Image.fromarray(img.astype(np.uint8), 'RGBA')
    t = Tex(w, h, ss=1)
    t.im.alpha_composite(out)
    r = np.random.default_rng(5)
    for _ in range(60):
        yy = r.uniform(0, h)
        ln = r.uniform(12, 80)
        hh = r.choice([1, 1, 2, 3])
        xx = r.uniform(0, 22) if r.random() < 0.5 else w - r.uniform(0, 22) - ln
        t.rect(xx, yy, xx + ln, yy + hh, c(HOT if r.random() < 0.3 else RED, r.uniform(70, 210)))
    for y0 in (0, h - 3):
        for _ in range(140):
            xx = r.uniform(0, w)
            t.rect(xx, y0, xx + r.choice([1, 2, 4, 7]), y0 + 3, c(HOT, r.uniform(60, 200)))
    return t.result()


def tex_gauge_sides(card):
    """The pieces of the card round the gauge (GAUGE_SIDES), cut out of the card's own art: those either side, over the
    fill's outer thirds they hide the stock cross's arms and look like the card itself, which is opaque too
    (CARD_FILL), so they match it over any floor."""
    k = card.width / (CARD[2] * PX)
    out = {}
    for side, (x, y, w, h) in GAUGE_SIDES.items():
        box = tuple(round(v * PX * k) for v in (x, y, x + w, y + h))
        a = np.asarray(linear_alpha(card.crop(box)), np.float32)   # the alpha the game draws it with
        a[..., :3] = a[..., :3] * a[..., 3:4] / 255                 # the glass over black: what the screen shows
        a[..., 3] = 255
        out[side] = Image.fromarray(a.astype(np.uint8), 'RGBA')
    return out


BLU_ACCENT = to_blue(Image.new('RGBA', (1, 1), tuple(RED) + (255,))).getpixel((0, 0))[:3]   # crimson on BLU


def sheet_mask(w, h, feather_px):
    """0..1 over a w x h px sheet: 1 in its core, 0 at its edge, over feather = (left, top, right, bottom) px with
    round corners."""
    fl, ft, fr, fb = (max(0.01, f) for f in feather_px)
    x = np.arange(w)[None, :] + 0.5
    y = np.arange(h)[:, None] + 0.5
    dx = np.maximum(np.maximum((fl - x) / fl, (x - (w - fr)) / fr), 0)
    dy = np.maximum(np.maximum((ft - y) / ft, (y - (h - fb)) / fb), 0)
    t = np.clip(1 - np.sqrt(dx * dx + dy * dy), 0, 1)
    return t * t * (3 - 2 * t)


def sheet_factor(t, col):
    """The sheet's colour as a factor per channel: the team colour in its core, white (1) at its edge."""
    return 1 + (np.array(col, np.float32) / 255 - 1) * t[..., None]


def tex_team_mul(wu, hu, feather, col, k=2.0):
    """Modulate sheet over white lettering (the digits' bloom and ghost): the team colour col in its core, fading to
    white (no change) over feather = (left, top, right, bottom) units round it (see DIGITS_MUL)."""
    w, h = max(2, round(wu * PX * k)), max(2, round(hu * PX * k))
    t = sheet_mask(w, h, [f * PX * k for f in feather])
    img = np.zeros((h, w, 4), np.float32)
    img[..., :3] = sheet_factor(t, col) * 255
    img[..., 3] = 255
    return Image.fromarray(np.clip(np.rint(img), 0, 255).astype(np.uint8), 'RGBA')


def tex_team_add(wu, hu, feather, col, k=2.0):
    """Additive sheet over the same box as tex_team_mul, drawn just before it: in linear light (as the game blends)
    the card shows CARD_FILL there and the team sheet multiplies it by f, so adding CARD_FILL * (1 - f) / f first
    leaves the card as it was. The white lettering under it clips at white first and comes out in the team's colour."""
    w, h = max(2, round(wu * PX * k)), max(2, round(hu * PX * k))
    t = sheet_mask(w, h, [f * PX * k for f in feather])
    f = sheet_factor(t, col) ** 2.2
    g = (np.array(CARD_FILL, np.float32) / 255) ** 2.2
    img = np.zeros((h, w, 4), np.float32)
    img[..., :3] = np.clip(g * (1 - f) / np.maximum(f, 1e-4), 0, 1) ** (1 / 2.2) * 255
    img[..., 3] = 255
    return Image.fromarray(np.clip(np.rint(img), 0, 255).astype(np.uint8), 'RGBA')


def tex_photo_bg(glassy=None):
    """Behind the class picture: a dark window with a red glow. PANELS: GLASS: the glow alone, over the card's glass."""
    p = Px(PHOTO[2], PHOTO[3])
    if card_alpha(glassy) == 255:
        p.rect(0, 0, p.W, p.H, c((26, 5, 10), 255))
    yy = np.linspace(0, 1, p.t.im.height)[:, None]
    glow = np.clip(np.exp(-((yy - 0.75) / 0.45) ** 2) * 70, 0, 255) * np.ones((1, p.t.im.width))
    g = Image.new('RGBA', p.t.im.size, c(RED, 0))
    g.putalpha(Image.fromarray(glow.astype(np.uint8)))
    p.t.im.alpha_composite(g)
    return p.result()


def tex_photo_fx():
    """Over the live 3D model: a crimson wash, a dot-matrix screen (the model reads as dots), a few thin tears, the
    ID brackets and its proxy tag."""
    p = Px(PHOTO[2], PHOTO[3])
    p.rect(0, 0, p.W, p.H, c(RED, 70))
    dot_screen(p, 0, 0, p.W, p.H, cell=3.0, alpha=130)
    tears(p, 0, 0, p.W, p.H, n=3, seed=60, alpha=120)
    p.brackets(4, 4, p.W - 4, p.H - 4, 10, c(WHITE, 200), 1)
    p.text(8, p.H - 10, 'PROXY 0451', ('mono', 10), c(WHITE, 170), 'lm')
    return p.result()


def tex_streak(p=None, x=0, grey=None):
    p = p or Px(STREAK[2], STREAK[3])
    p.mixed(x * PX, p.H / 2, [('撃破 ', ('jp5', 11), c(RED)), ('STREAK', ('mono', 12), c(grey or name_grey()))], 'lm')
    return p.result()


def tex_slash(tall, em_px, grey=None):
    """Border art for the "/" in front of the max health / reserve: the glyph in the left column of a 9-slice
    texture (src corners 64 px), the rest clear. The label it sits on is only as wide as the number it shadows,
    so the slash shows exactly when the game shows that number."""
    p = Px(SLASH_W, tall, k=8)
    asc = int(tall * PX) * METRICS['Rajdhani SemiBold'][1]
    p.text(0, asc, '/', ('raj6', em_px), c(grey or name_grey()), 'ls')
    col = p.result().resize((64, 128), Image.LANCZOS)
    out = Image.new('RGBA', (128, 128), (0, 0, 0, 0))
    out.alpha_composite(col, (0, 0))
    return out


def tex_ammo(glassy=None):
    x, y, w, h = AMMO
    p = Px(w, h)
    glass(p, 0, 0, p.W, p.H, cut='tl', cut_px=18, seed=12, alpha=card_alpha(glassy), fill=CARD_FILL, texture=False, wall='left')  # as tex_health
    for a, b in ((0, 30), (36, 74), (80, p.H)):   # the crimson edge, broken
        p.rect(p.W - 3, a, p.W, b, c(RED))
    tag_label(p, 30, 18, 'ROUNDS', '弾薬')
    wall_glyphs(p, 30, 40, 5, 18, seed=42)                 # the wall's glyphs where the card is empty
    static_bits(p, 30, p.H - 24, 140, p.H - 16, seed=9, density=0.42)
    return p.result()


def tex_ammo_low():
    """Low ammo (HudLowAmmoPulse flickers it in): the card's hairline burns, LOW over its label, tears across it."""
    x, y, w, h = AMMO
    p = Px(w, h)
    p.t.im.alpha_composite(tex_flash(w, h, HOT, 'tl').resize(p.t.im.size, Image.LANCZOS))
    torn(p, chamfer(0.5, 0.5, p.W - 0.5, p.H - 0.5, tl=17.5), seed=12, col=HOT, a=240)
    p.rect(180, 9, 236, 27, c(HOT))
    p.text(208, 18, 'LOW', ('raj7', 15), c(INK), 'mm')
    tears(p, 0, 30, p.W, p.H - 6, n=6, seed=83)
    return p.result()


IDLE_FPS, IDLE_FRAMES = 5, 35      # the passing glitch's flipbook: a 7 s loop


def clip_card(p, cut, cut_px=18):
    """What a painter drew, cut to its card's outline: nothing of an overlay shows in the scene past the cut corner."""
    from PIL import ImageChops, ImageDraw
    im = p.result()
    s = 4 * im.width / p.W
    m = Image.new('L', (im.width * 4, im.height * 4), 0)
    ImageDraw.Draw(m).polygon([(x * s, y * s) for x, y in chamfer(0, 0, p.W, p.H, **{cut: cut_px})], fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel('A'), m.resize(im.size, Image.LANCZOS)))
    return im


def tex_idle_tears(box, cut, seed, n=8):
    """One frame of the Wall's passing glitch over a card: torn bars of crimson, white and cyan across it and a couple of
    solid slabs, nothing else. cut: the card's cut corner."""
    x, y, w, h = box
    p = Px(w, h)
    tears(p, 0, 4, p.W, p.H - 4, n=n, seed=seed, alpha=235)
    tears(p, p.W * 0.1, p.H * 0.3, p.W * 0.9, p.H * 0.75, n=3, seed=seed + 7, alpha=200)
    r = np.random.default_rng(seed)
    for _ in range(2):
        bx, by = r.uniform(0, p.W * 0.7), r.uniform(p.H * 0.2, p.H * 0.8)
        p.rect(bx, by, bx + r.uniform(30, 90), by + r.uniform(3, 7), c(HOT, 170))
    return clip_card(p, cut)


def idle_flipbook(box, cut, seed, start):
    """The passing glitch as a looping flipbook (it plays by itself, no animation event needed: the events the game
    starts on a respawn do not reach both cards): clear frames, and at `start` a flicker of three glitch frames
    (on, off, on with other tears). 256 x 128 per frame."""
    blank = Image.new('RGBA', (256, 128), (0, 0, 0, 0))
    on = {start: tex_idle_tears(box, cut, seed), start + 2: tex_idle_tears(box, cut, seed + 11, n=5)}
    return [on[i].resize((256, 128), Image.LANCZOS) if i in on else blank for i in range(IDLE_FRAMES)]


def tex_flash(wu, hu, color, cut, cut_px=18):
    """Low ammo / overheal / low health pulse: a soft glow hugging the inside of the card's outline."""
    p = Px(wu, hu)
    m = Image.new('L', p.t.im.size, 0)
    from PIL import ImageDraw, ImageFilter
    pts = [(xx * p.k * 2, yy * p.k * 2) for xx, yy in chamfer(0, 0, p.W, p.H, **{cut: cut_px})]
    ImageDraw.Draw(m).line(pts + [pts[0]], fill=255, width=int(6 * p.k * 2))
    m = m.filter(ImageFilter.GaussianBlur(7 * p.k * 2))
    inside = Image.new('L', p.t.im.size, 0)
    ImageDraw.Draw(inside).polygon(pts, fill=255)
    a = np.minimum(np.asarray(m, np.float32) * 1.6, np.asarray(inside, np.float32))
    img = np.dstack([np.full(a.shape, v, np.float32) for v in color] + [a])
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), 'RGBA').resize(p.result().size, Image.LANCZOS)


LIGHT_GREY = (196, 191, 196)


def name_grey():
    """The grey of a strip's name and of the reserve and max health, lighter on PANELS: GLASS, where the scene lights up
    the glass behind it."""
    return LIGHT_GREY if _picks.get('panels') == 'glass' else GREY


def tex_strip(label_txt=None, icon=None):
    """The BUFF BANNER strip: black glass; centre strips carry their own label (the item ones get the game's)."""
    import picks
    p = Px(STRIP[2], STRIP[3])
    glass(p, 0, 0, p.W, p.H, seed=zlib.crc32(('%s|%s' % (label_txt, icon)).encode()) % 997,  # the same every build
          alpha=picks.panel_a(PANEL_A))   # PANELS: GLASS: the scene through it (the game's bar is opaque over its slot)
    x = 12
    if icon == 'cross':
        m, s = 15, 5.5
        p.rect(m - s, m - 2, m + s, m + 2, c(WHITE, 230))
        p.rect(m - 2, m - s, m + 2, m + s, c(WHITE, 230))
        x = 34
    if label_txt:
        p.text(x, p.H / 2, label_txt, ('mono', 11), c(name_grey()), 'lm')
    return p.result()


def tex_strip_name(txt):
    """A strip's name alone, at tex_strip's place, for a strip whose glass is another panel's (patch_pipes)."""
    p = Px(STRIP[2], STRIP[3])
    p.text(12, p.H / 2, txt, ('mono', 11), c(name_grey()), 'lm')
    return p.result()


def tex_tid(team, bg='see'):
    """Target ID card, (806, 600)-(1114, 648). The game stretches it to the name and draws it at a third of its
    alpha (tf_hud_target_id_alpha 100), so it is a soft haze behind the name rather than a black bar: feathered at
    the ends and edges, lighter to the right, a crimson glow at its left, a hot mark there and a crimson line under
    the name that fades out (azure on BLU)."""
    w, h = 600, round(TID_H * PX * 2)
    x = np.linspace(0, 1, w)[None, :]
    y = np.linspace(0, 1, h)[:, None]

    def ramp(v, a, b):
        t = np.clip((v - a) / (b - a), 0, 1)
        return t * t * (3 - 2 * t)
    # a shadow, not a box: soft all round, deepest behind the start of the name
    alpha = 200 * ramp(x, 0, 0.16) * (1 - 0.75 * ramp(x, 0.35, 1)) * ramp(y, 0, 0.45) * (1 - ramp(y, 0.6, 1))
    if bg in ('solid', 'glass'):
        # HUD Settings' TARGET ID BACKGROUND: SOLID, a dark card behind the lines; GLASS, the same card at the panels'
        # glass alpha (picks.GLASS_A), the scene through it (both with the game's alpha at 255)
        import picks
        top = 240 if bg == 'solid' else picks.GLASS_A
        alpha = top * ramp(x, 0, 0.015) * (1 - 0.2 * ramp(x, 0.85, 1)) * ramp(y, 0, 0.05) * (1 - ramp(y, 0.95, 1))
    # the HUD's crimson (azure on BLU, to_blue below; grey with no team): a deep crimson glow at the left that fades
    # into black to the right, a crimson line under the lines that fades out, a hot mark at the left
    neutral = team not in ('red', 'blue')
    col = np.array(GREY if neutral else RED, np.float32)
    mark = np.array(GREY if neutral else HOT, np.float32)
    glow = (1 - ramp(x, 0.0, 0.6))[..., None]
    deep = np.array((40, 40, 44) if neutral else (120, 12, 30), np.float32)
    img = np.zeros((h, w, 4), np.float32)
    img[..., :3] = np.array((10, 10, 12), np.float32) * (1 - glow) + deep * glow
    img[..., 3] = alpha
    ly0, ly1 = h - 7, h - 4
    fade = 255 * (1 - ramp(x[0], 0.25, 0.95))
    img[ly0:ly1, :, :3] = col
    img[ly0:ly1, :, 3] = np.maximum(img[ly0:ly1, :, 3], fade * ramp(x[0], 0.0, 0.03))
    img[round(h * 0.1):ly1, 4:10, :3] = mark
    img[round(h * 0.1):ly1, 4:10, 3] = 255
    im = Image.fromarray(np.clip(np.rint(img), 0, 255).astype(np.uint8), 'RGBA')
    return to_blue(im) if team == 'blue' else im


# the health tag: a building's in the target ID, and the one the game floats over the head of the player you look at.
# Black glass with the number on it and, right of the number, a gauge that fills from the bottom in the team's colour
TAG = (31, 16)
TAG_GAUGE = (25, 2, 4, 12)    # x, y, w, h in the tag: 6 segments
TAG_GAUGE_FILL = (TAG_GAUGE[0] - TAG_GAUGE[2], TAG_GAUGE[1], TAG_GAUGE[2] * 3, TAG_GAUGE[3])   # see GAUGE_FILL
TAG_SEGS, TAG_GAP = 6, 1.5
# the bright line on top of the card's overheal (tex_overheal_line): width, height, the line's place in it
OVER_LINE = (int(GAUGES['pillar'][2] + 2 * OVER_SPARE), 9, 4)


def tag_overheal_adj():
    """PILLAR: the tag's HealthBonusPosAdj, the level at the gauge's top at the most overheal; what climbs past it is
    under the plate. Over a player's head the game gives the plain max health as the most (CFloatingHealthIcon::OnTick),
    so there any overheal fills the gauge."""
    return overheal_adj(TAG_GAUGE[3], TAG_GAUGE[3] // 2)


def tag_plate_z():
    """The tag's plate: over the gauge's sheet (3), and with PILLAR over the overheal (4) too."""
    return 5 if HPBAR == 'pillar' else 4


def tex_tag_track():
    """The tag's gauge, under the fill: opaque dark, its six segments faint in white, which the Modulate sheet over
    the gauge turns into dim slots of the team's colour. PILLAR: the health card's empty column instead, faint
    scanlines (pillar_frame)."""
    def marks(p, x0, y0, x1, y1):
        if HPBAR == 'pillar':
            p.rect(x0, y0, x1, y1, c(WHITE, 22))
            p.rects([(x0, y, x1, y + 1) for y in np.arange(y0 + 1, y1, 3)], c(WHITE, 26))
        else:
            vsegs(p, x0, y0, x1, y1, TAG_SEGS, WHITE, 70, gap=TAG_GAP)
    return gauge_track(TAG_GAUGE, marks)


def tag_mul():
    """The tag's gauge sheet for the picked HEALTH BAR: six segments, or PILLAR's liquid (pillar_mul)."""
    if HPBAR == 'pillar':
        return pillar_mul(TAG_GAUGE[2], TAG_GAUGE[3])
    return mul_texture(TAG_GAUGE[2], TAG_GAUGE[3], TAG_SEGS, vertical=True, gap=TAG_GAP)


def tex_tag_plate():
    """Over the fill: the tag's black glass, opaque so the stock cross's arms either side of the gauge vanish under
    it, with a cut corner, the torn hairline in the team's colour, a white tick at its foot and a window over the
    gauge, a little inside it so vgui's rounding to whole pixels never shows the fill beside it."""
    p = Px(*TAG, k=4)
    glass(p, 0, 0, p.W, p.H, cut='tl', cut_px=7, alpha=255, edge=210, texture=False, seed=23, fill=CARD_FILL)
    p.line([(2 * PX, p.H - 2.5), (9 * PX, p.H - 2.5)], c(WHITE, 220), 1.5)
    img = p.result()
    a = np.asarray(img).copy()
    s = a.shape[1] / p.W
    gx, gy, gw, gh = (v * PX for v in TAG_GAUGE)
    ix, iy = 0.5 * PX, 0.3 * PX
    a[round((gy + iy) * s):round((gy + gh - iy) * s), round((gx + ix) * s):round((gx + gw - ix) * s), 3] = 0
    return Image.fromarray(a, 'RGBA')


def tex_tag_dead():
    """The killcam tag's mark for a dead killer (patch_killer_health): LOST over the number's place, as on a dead
    teammate's slot. It lies under the cover (tex_tag_cover), which the game hides once the killer's health is 0."""
    p = Px(*TAG, k=4)
    p.text((TAG_GAUGE[0] + 0.5) * PX / 2, p.H / 2, 'LOST', ('mono', 10), c(HOT), 'mm')
    return p.result()


def tex_tag_cover():
    """The killcam tag's cover over its LOST mark: the plate's own pixels over the number's place, so while the
    killer lives it vanishes into the plate. It is a plain picture, the same on RED and BLU (the game hides it, and
    only a plain ImagePanel of its own does that), so it takes only what both plates share: their opaque glass and
    white tick, not the hairline in the team's colour; a few pixels inside any other pixel, so its soft edge falls on
    even glass."""
    red = np.asarray(tex_tag_plate())
    blu = np.asarray(to_blue(Image.fromarray(red, 'RGBA')))
    ok = (red[..., 3] == 255) & (np.abs(red.astype(np.int16) - blu).max(-1) <= 1)
    s = red.shape[1] / (TAG[0] * PX)
    ok[:, round((TAG_GAUGE[0] - 1) * PX * s):] = False
    ok[0], ok[-1], ok[:, 0] = False, False, False
    for _ in range(3):
        ok = ok & np.roll(ok, 1, 0) & np.roll(ok, -1, 0) & np.roll(ok, 1, 1) & np.roll(ok, -1, 1)
    a = red.copy()
    a[..., 3] = np.where(ok, 255, 0)
    return Image.fromarray(a, 'RGBA')


# a player's box (patch_player_boxes) has the health tag too, smaller: the number and a gauge on a black plate
BOX_TAG = (24, 13)
BOX_GAUGE = (19, 2, 3, 9)   # x, y, w, h in it
BOX_SEGS, BOX_GAP = 6, 1.2


def tex_box_track():
    """The box's gauge, under its fill (patch_tournament_health)."""
    return gauge_track(BOX_GAUGE, lambda p, x0, y0, x1, y1: vsegs(p, x0, y0, x1, y1, BOX_SEGS, WHITE, 70, gap=BOX_GAP))


def tex_box_plate():
    """Over the fill: the plate, opaque so the stock cross's arms either side of the gauge vanish under it, with a cut
    corner and a window over the gauge, as in the tag's (tex_tag_plate). No hairline and no short line at its foot: the
    box has a frame, and in a row of twelve the line looks left over."""
    p = Px(*BOX_TAG, k=4)
    p.poly(chamfer(0, 0, p.W, p.H, tl=6), c(CARD_FILL))
    a = np.asarray(p.result()).copy()
    s = a.shape[1] / p.W
    gx, gy, gw, gh = (v * PX for v in BOX_GAUGE)
    ix, iy = 0.4 * PX, 0.3 * PX
    a[round((gy + iy) * s):round((gy + gh - iy) * s), round((gx + ix) * s):round((gx + gw - ix) * s), 3] = 0
    return Image.fromarray(a, 'RGBA')


TIMER = (38, 26)     # the round timer's box at the top centre, units
CTF_BOX = (62, 26)   # CTF's box behind it: a team's captures at each end, either side of the timer's (patch_flag_scores)
TIME_W = 59          # the time's label: wider than its box, or a long one (300:00) is cut off with dots
TIMER_CORE = 12, 19  # units from the middle: SOLID's boxes are opaque up to the first, as dark as its panels from the second


def middle_only(im, wide, side=None):
    """The middle of an opaque box (TIMER_CORE), soft at its sides, over `side`: nothing, or the same box in glass."""
    if side is None:
        side = im.copy()
        side.putalpha(0)
    x = np.abs((np.arange(im.width) + 0.5) / im.width - 0.5) * wide
    t = np.clip((TIMER_CORE[1] - x) / (TIMER_CORE[1] - TIMER_CORE[0]), 0, 1)
    mask = np.tile((255 * t * t * (3 - 2 * t) + 0.5).astype(np.uint8), (im.height, 1))
    return Image.composite(im, side, Image.fromarray(mask, 'L'))


def box_glass(p, alpha):
    """A box at the top centre: black glass with scan lines, its lower corners cut."""
    shape = chamfer(0, 0, p.W, p.H, bl=12, br=12)
    p.poly(shape, c(PANEL, alpha))
    scan_in(p, shape, WHITE, 10)


def box_edge(p, seed):
    torn(p, chamfer(0.5, 0.5, p.W - 0.5, p.H - 0.5, bl=11.5, br=11.5), seed=seed, a=170)


def tex_timer():
    """Round timer box at the top centre, its lower corners cut, the hairline torn. CTF's box is behind it
    (patch_flag_scores): its capture limit does not show round the time under an opaque middle. PANELS: GLASS: glass all
    over, without the caption: CTF's box has its limit at that place (tex_ctf_glass)."""
    def box(alpha, caption=True):
        p = Px(*TIMER)
        box_glass(p, alpha)
        box_edge(p, 21)
        if caption:
            p.text(p.W / 2, 48, 'ROUND TIME', ('mono', 9), c(name_grey()), 'mm')
        return p.result()
    if card_alpha() < 255:
        return box(card_alpha(), caption=False)
    return middle_only(box(255), TIMER[0], box(236))


CTF_CELL = (CTF_BOX[0] - TIMER[0]) // 2   # a team's end of the box: as wide as the timer's box leaves it


def tex_ctf_box(goal, blue=False):
    """CTF's box at the top (patch_flag_scores): a cell in each team's colour at its ends, for the captures, fading into
    the black towards the middle; the hairline in the player's team's colour (blue: on BLU). In the middle, the round
    timer's place when there is one: the capture limit's caption (goal: its number is the game's), and only that middle,
    to go over the other of the two, which has an infinity sign there: no limit. PANELS: GLASS: tex_ctf_glass."""
    cell, mid = CTF_CELL * PX, CTF_BOX[0] / 2 * PX
    fade = round(mid - cell - 6 * PX)                       # the colour is gone 6 units from the middle
    p, lines = Px(*CTF_BOX), Px(*CTF_BOX)                   # lines: what takes the player's team's colour
    box_glass(p, 255)
    for side, corner, deep, color, name in ((-1, 'bl', (18, 40, 84), TEAM_BLU, 'BLU'),
                                            (1, 'br', (104, 18, 26), TEAM_RED, 'RED')):
        def span(a, b):                                     # from a to b in from this end of the box
            return sorted((mid + side * (mid - a), mid + side * (mid - b)))
        x0, x1 = span(0, cell)
        p.poly(chamfer(x0, 0, x1, p.H, **{corner: 12}), c(deep, 246))
        p.rect(x0, 0, x1, 1.5, c(color))
        p.text((x0 + x1) / 2, 48, name, ('mono', 9), c(color), 'mm')
        for i in range(fade):
            (x0, x1), a = span(cell + i, cell + i + 1), (1 - i / fade) ** 2
            p.rect(x0, 1.5, x1, p.H, c(deep, 246 * a))
            p.rect(x0, 0, x1, 1.5, c(color, 255 * a))
    p.text(mid, 48, 'PLAYING TO' if goal else 'NO LIMIT', ('mono', 9), c(name_grey()), 'mm')
    box_edge(lines, 21)
    if goal:
        for side in (-1, 1):                                # a short line either side of the number, clear of 100
            x0, x1 = mid + side * 10 * PX, mid + side * 13 * PX
            lines.line([(x0, 25), (x1, 25)], c(RED, 230), 1.5)
            lines.rect(x1 - 1.5, 23.5, x1 + 1.5, 26.5, c(HOT))
    else:
        for t in np.linspace(0, 2 * math.pi, 241):          # the sign, in round dots: a line's joints left notches in it
            k = 1 + math.sin(t) ** 2
            x, y = mid + 16 * math.cos(t) / k, 25 + 20 * math.sin(t) * math.cos(t) / k
            p.poly([(x + 1.5 * math.cos(b), y + 1.5 * math.sin(b)) for b in np.linspace(0, 2 * math.pi, 13)[:-1]], c(WHITE))
    im, over = p.result(), lines.result()
    im.alpha_composite(to_blue(over) if blue else over)
    return middle_only(im, CTF_BOX[0]) if goal else im


CTF_MIDDLE = 100             # PANELS: GLASS: the alpha of the middle of CTF's box: a timer's glass comes over it
CTF_LIMIT = (10, 17, 14, 8)  # GLASS: the capture limit's number, after its caption: from the middle, y, wide, tall (units)
CTF_PALE = 0.65              # GLASS: how far the teams' names under the scores go from their colour to white


def as_glass(col):
    """The alpha at which `col` lets as much of the scene through as the panels' black glass (linear_alpha darkens the
    scene the less, the brighter the colour)."""
    def through(a, of):
        return (1 - a) - ((1 - (1 - a) ** 2.2) - a) * (1 - max(of) / 255)
    want, a = through(card_alpha() / 255, PANEL), 0.0
    while a < 1 and through(a, col) > want:
        a += 0.002
    return 255 * min(1, a)


def tex_ctf_glass(goal, blue=False):
    """tex_ctf_box on PANELS: GLASS: nothing opaque, so a round timer's box does not hide what is behind it. Only what may
    show through round the time stands there: the kanji for a score, faint, and at the foot, clear of the digits, the line
    with the limit (goal: its caption, over a soft shade as long as the line). The glass thins out towards the middle, for
    a timer's comes over it there."""
    cell, mid = CTF_CELL * PX, CTF_BOX[0] / 2 * PX
    p, lines = Px(*CTF_BOX), Px(*CTF_BOX)
    shape = chamfer(0, 0, p.W, p.H, bl=12, br=12)
    if goal:
        x1 = mid + CTF_LIMIT[0] * PX - 4.5
        p.rect(x1 - 50, 45, x1 + 14, 52, c(INK, 235))
        p.t.im = p.t.im.filter(ImageFilter.GaussianBlur(5 * p.k * p.t.ss))
        p.text(x1, 48, 'PLAYING TO', ('mono', 9), c(WHITE), 'rm')
        return p.result()
    p.poly(shape, (255, 255, 255, 255))
    a = np.asarray(p.result(), np.float32).copy()
    x = (np.arange(a.shape[1]) + 0.5) / a.shape[1] * p.W
    far = np.clip((np.minimum(x, p.W - x) - cell) / (mid - cell - 6 * PX), 0, 1)     # 0 in the cells, 1 in the middle
    far = (far * far * (3 - 2 * far))[:, None]
    deep = np.where(x[:, None] < mid, (14, 34, 74), (92, 15, 22))
    level = np.where(x[:, None] < mid, as_glass((14, 34, 74)), as_glass((92, 15, 22)))
    a[..., :3] = deep * (1 - far) + np.array(PANEL) * far
    a[..., 3:] *= (level * (1 - far) + CTF_MIDDLE * far) / 255
    p = Px(*CTF_BOX)
    p.t.im = Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8), 'RGBA').resize(p.t.im.size, Image.LANCZOS)
    scan_in(p, shape, WHITE, 10)
    fade = round(mid - cell - 6 * PX)
    for side, color, name in ((-1, TEAM_BLU, 'BLU'), (1, TEAM_RED, 'RED')):
        def span(a, b):
            return sorted((mid + side * (mid - a), mid + side * (mid - b)))
        x0, x1 = span(0, cell)
        p.rect(x0, 0, x1, 1.5, c(color))
        pale = tuple(round(v + (255 - v) * CTF_PALE) for v in color)    # the team's own colour is lost over a bright wall
        p.text((x0 + x1) / 2, 48, name, ('mono', 9), c(pale), 'mm')
        for i in range(fade):
            x0, x1 = span(cell + i, cell + i + 1)
            p.rect(x0, 0, x1, 1.5, c(color, 255 * (1 - i / fade) ** 2))
    p.text(mid, 25, '得点', ('jp5', 21), c(RED, 150), 'mm')
    box_edge(lines, 21)
    im, over = p.result(), lines.result()
    im.alpha_composite(to_blue(over) if blue else over)
    return im


TIMER_LIT = (TIMER[0] + 6, 30)   # KOTH's lit frame, units: 3 past the timer box at the sides, 4 under it


def tex_timer_lit():
    """KOTH outside a match: the frame the game puts behind the timer that is running (ActiveTimerBG, it blinks in),
    a white rim round the box and its light outside it. Nothing where the box is: a glass one would show it."""
    p = Px(*TIMER_LIT)
    x0, x1, y1 = 3 * PX, (3 + TIMER[0]) * PX, TIMER[1] * PX
    box = chamfer(x0, -8, x1, y1, bl=12, br=12)
    light = Px(*TIMER_LIT)
    light.poly(chamfer(x0 - 1.5, -8, x1 + 1.5, y1 + 1.5, bl=12, br=12), c(WHITE, 210))
    im = light.t.im.filter(ImageFilter.GaussianBlur(1.6 * PX * p.t.im.width / p.W))
    rim = Px(*TIMER_LIT)
    rim.poly(chamfer(x0 - 1.6, -8, x1 + 1.6, y1 + 1.6, bl=12.6, br=12.6), c(WHITE, 235))
    im.alpha_composite(rim.t.im)
    hole = Px(*TIMER_LIT)
    hole.poly(box, (255, 255, 255, 255))
    a = np.asarray(im).copy()
    a[..., :3] = 255
    a[..., 3] = (a[..., 3].astype(np.uint16) * (255 - np.asarray(hole.t.im)[..., 3]) // 255).astype(np.uint8)
    p.t.im.alpha_composite(Image.fromarray(a, 'RGBA'))
    return p.result()


ROUND_WIN = (3, 2)   # a round's mark on the timer box's top edge, units


def tex_round_win(color, a):
    """A round to win (a dim bar) or won (one in the team's colour), see patch_roundcounter."""
    p = Px(*ROUND_WIN, k=4)
    p.rect(0, 0, p.W, p.H, c(color, a))
    return p.result()


def tex_timer_state():
    """The plate of the timer's state line (patch_timepanel)."""
    p = Px(STATE_W, ROW_H)
    p.poly(chamfer(0, 0, p.W, p.H, bl=8, br=8), c(PANEL, card_alpha()))
    p.outline(chamfer(0.5, 0.5, p.W - 0.5, p.H - 0.5, bl=7.5, br=7.5), c(RED, 190), 1)
    return p.result()


def tex_countdown():
    """The plate of Player Destruction's countdown under the timer (patch_player_destruction)."""
    import picks
    p = Px(*PD_COUNT)
    p.poly(chamfer(0, 0, p.W, p.H, bl=10, br=10), c(PANEL, picks.panel_a(236)))
    p.outline(chamfer(0.5, 0.5, p.W - 0.5, p.H - 0.5, bl=9.5, br=9.5), c(RED, 190), 1)
    return p.result()


def tex_slot():
    import picks
    p = Px(*SLOT, k=4)
    p.rect(0, 0, p.W, p.H, c(PANEL, picks.panel_a(220)))
    return p.result()


def tex_slot_x():
    """A dead player's slot (TeamStatus_PlayerDead flickers it in): the game's grey portrait of their class shows
    through a thin veil of static, so the strip says which classes are down; the respawn seconds the game writes
    sit in its bottom right corner (patch_teamstatus), and LOST under it (no team colour: it marks both teams'
    dead)."""
    p = Px(*SLOT, k=4)
    ph = (1 + PORTRAIT_H) * PX
    p.rect(0, PX, p.W, ph, c(INK, 60))
    static_bits(p, 0, PX, p.W, ph, seed=41, density=0.08, col=RED, cell=2.0)
    tears(p, 0, ph - 4 * PX, p.W * 0.6, ph, n=1, seed=42, alpha=120)  # low on the left: clear of the face
    p.rect(0, ph, p.W, p.H, c(INK, 175))
    p.text(p.W / 2, ph + (p.H - ph) / 2, 'LOST', ('mono', 8), c(HOT), 'mm')
    return p.result()


def tex_slot_dots():
    """Over a teammate's class portrait (the game's picture): the dot-matrix screen of the HUD's own portrait."""
    p = Px(SLOT[0], PORTRAIT_H, k=4)
    dot_screen(p, 0, 0, p.W, p.H, cell=2.5, alpha=120)
    return p.result()


UBER_CARD = (120, 26)                          # 0.9: ÜberCharge is a card under the crosshair (smaller: it took too much screen)
UBER_BAR = (7, 15, 70, 5)                     # its 22-segment bar under the label
UBER_PCT = (78, 3, 38, 20)                    # the percent, large, at its right
UBER_PCT_W = 8                                 # the small "%" after it
UBER_LABEL_X = 19                             # the label, clear of the resist icon (0-16)


def tex_uber_card():
    """The Über card: the cards' black glass with the Wall from the left, ÜBERCHARGE // ユーバー, the bar's slot."""
    import picks
    p = Px(*UBER_CARD)
    glass(p, 0, 0, p.W, p.H, cut='tr', cut_px=10, seed=17, alpha=picks.panel_a(245), fill=CARD_FILL, texture=False,
          wall='left')
    if picks.panel_a(245) < 245:   # PANELS: GLASS: the bar's slot stays opaque, under the Vaccinator's four bars' gaps
        bx, by, bw, bh = (v * PX for v in UBER_BAR)   # (the bar's sheet multiplies all of the slot)
        p.rect(bx, by, bx + bw, by + bh, c(CARD_FILL))
    p.rect(p.W - 3, 10, p.W, p.H, c(RED))
    bx, by, bw, bh = (v * PX for v in UBER_BAR)
    hsegs(p, bx, by, bx + bw, by + bh, 1, WHITE, 24, gap=0)
    return p.result()


def tex_uber_name():
    """The card's label, a picture of its own: at a full charge READY takes its place (tex_uber_ready). No ユーバー: the
    smaller card has no room for it. It starts right of the Vaccinator's resist icon, which the game puts at the card's
    top left (patch_uber: 16 units)."""
    p = Px(*UBER_CARD)
    tag_label(p, UBER_LABEL_X * PX, 13, 'ÜBERCHARGE')
    return p.result()


def tex_uber_ready():
    """ÜberCharge ready (HudMedicCharged flickers it in, and takes the label away: blackwall.anims): the card's hairline
    burns, READY in the label's place. The game leaves it on until the charge is spent, so it must not cover the
    percent, which counts down meanwhile."""
    p = Px(*UBER_CARD)
    p.t.im.alpha_composite(tex_flash(UBER_CARD[0], UBER_CARD[1], HOT, 'tr', cut_px=10).resize(p.t.im.size,
                                                                                            Image.LANCZOS))
    x = UBER_LABEL_X * PX
    p.rect(x, 8, x + 9, 21, c(WHITE))
    p.text(x + 15, 15.5, 'READY', ('raj7', 24), c(WHITE), 'lm')
    return p.result()


def tex_uber_pct():
    """The "%" after the ÜberCharge's number, drawn as the border of the number's own label (patch_uber)."""
    x, y, w, h = UBER_PCT
    p = Px(w + UBER_PCT_W - 6, h, k=8)
    asc = 6 * PX + int(9 * PX) * METRICS['Rajdhani'][1] + 1
    p.text((w - 6) * PX, asc, '%', ('raj7', em('Rajdhani', 9)), c(name_grey()), 'ls')
    return p.result()


MODULATE = {'ig_gauge_mul', 'ig_bar_mul', 'ig_box_mul', 'ig_uber_mul', 'ig_tag_mul',
            'ig_digits_mul', 'ig_ammo_digits_mul'}
TEAM_TEXTURES = MODULATE - {'ig_box_mul'}   # these also get a BLU twin (b/<name>)
ADDITIVE = {'ig_digits_add', 'ig_ammo_digits_add'}   # added to what is under them (and their BLU twins)


def chat_well():
    """The open chat's history well frame (its border, set in chatscheme.res: the game paints it only while the chat
    is open): faint scanlines, a thin frame, crimson corner brackets top left and bottom right. No text (a tag would
    sit behind the chat lines). No fill: the well's own background colour is its ink."""
    w, h = CHAT[2] - 2 * CHAT_PAD, CHAT_WELL_H
    p = Px(w, h)
    W, H = p.W, p.H
    p.rects([(0, y, W, y + 1) for y in range(0, int(H), 4)], (255, 255, 255, 7))
    for (x0, y0, x1, y1) in ((0, 0, W, 1), (0, H - 1, W, H), (0, 0, 1, H), (W - 1, 0, W, H)):
        p.rect(x0, y0, x1, y1, (70, 66, 72, 170))
    L, T = 34, 2.5
    p.rect(0, 0, L, T, c(RED)); p.rect(0, 0, T, L * 0.6, c(RED))
    p.rect(W - L, H - T, W, H, c(RED)); p.rect(W - T, H - L * 0.6, W, H, c(RED))
    return p.result()


def textures(out):
    minmode.art(out)
    out.thumb('chat_well', chat_well())
    card = tex_health()
    out.thumb('ig_health', card, team=True)
    for side, im in tex_gauge_sides(card).items():
        out.thumb('ig_gauge_side_' + side, im, mips=False, team=True)
    out.thumb('ig_photo_bg', tex_photo_bg(), team=True)
    out.thumb('ig_photo_fx', tex_photo_fx(), team=True)
    out.thumb('ig_streak', tex_streak(), team=True)
    out.thumb('ig_slash14', tex_slash(MAXNUM_T, em('Rajdhani SemiBold', MAXNUM_T)), mips=False)
    out.thumb('ig_slash16', tex_slash(RESERVE_T, em('Rajdhani SemiBold', RESERVE_T)), mips=False)
    out.thumb('ig_slash_mm', tex_slash(RESERVE_T, em('Rajdhani SemiBold', RESERVE_T), LIGHT_GREY), mips=False)
    out.thumb('ig_ammo', tex_ammo(), team=True)
    out.thumb('ig_ammo_low', tex_ammo_low(), team=True)              # low ammo: the team's colour
    out.thumb('ig_health_glow', gauge_hole(tex_flash(CARD[2], CARD[3], RED, 'tr')), team=True)   # overheal: team
    out.thumb('ig_health_danger', tex_critical(), team=True)     # near death: the team's colour
    # the passing glitch, every 7 s: the health card at the loop's start, the ammo card half way through it
    out.anim('ig_health_tears', idle_flipbook(CARD, 'tr', 31, 0), IDLE_FPS)
    out.anim('ig_ammo_tears', idle_flipbook(AMMO, 'tl', 57, IDLE_FRAMES // 2), IDLE_FPS)
    out.thumb('ig_edge_danger', tex_edge_danger(), team=True)    # near death, round the screen's edges
    out.thumb('ig_slot_dots', tex_slot_dots(), mips=False)
    out.thumb('ig_uber_ready', tex_uber_ready(), team=True)
    out.thumb('ig_uber_card', tex_uber_card(), team=True)
    out.thumb('ig_uber_name', tex_uber_name(), team=True)
    out.thumb('ig_uber_pct', tex_uber_pct(), mips=False)
    out.thumb('ig_strip', tex_strip(), team=True)
    out.thumb('ig_strip_metal', tex_strip('METAL'), team=True)
    for name in ('sticky', 'charge'):
        out.thumb('ig_name_' + name, tex_strip_name(name.upper()), mips=False)
    import picks
    for team in ('red', 'blue', 'ink'):
        out.thumb('ig_tid_' + team, tex_tid(team, picks.get('tidbg')))
    out.thumb('ig_box_track', tex_box_track(), mips=False)
    out.thumb('ig_box_plate', tex_box_plate(), mips=False)
    out.thumb('ig_tag_track', tex_tag_track(), mips=False)
    out.thumb('ig_tag_mul', sheet_spare(tag_mul(), TAG_GAUGE[2]), mips=False, team=True)
    if HPBAR == 'pillar':
        out.thumb('ig_overheal', tex_overheal(GAUGE), mips=False)
        for name, image in zip(('light', 'line'), tex_overheal_line(*OVER_LINE)):
            out.thumb('ig_overheal_' + name, image, mips=False)
        out.thumb('ig_overheal_frame', tex_overheal_frame(), team=True)
        out.thumb('ig_tag_overheal', tex_overheal(TAG_GAUGE, TAG_OVER_BAND), mips=False)
    out.thumb('ig_tag_plate', tex_tag_plate(), mips=False, team=True)
    out.thumb('ig_tag_dead', tex_tag_dead(), mips=False)
    out.thumb('ig_tag_cover', tex_tag_cover(), mips=False)
    out.thumb('ig_timer', tex_timer(), team=True)
    out.thumb('ig_timer_lit', tex_timer_lit())
    out.thumb('ig_timer_state', tex_timer_state(), team=True)
    out.thumb('ig_countdown', tex_countdown(), team=True)
    ctf = tex_ctf_box if card_alpha() == 255 else tex_ctf_glass
    for name, goal in (('ig_ctf_box', False), ('ig_ctf_goal', True)):
        out.thumb(name, ctf(goal))
        out.thumb('b/' + name, ctf(goal, blue=True))
    for name, color, a in (('ig_round_off', WHITE, 70), ('ig_round_red', TEAM_RED, 255), ('ig_round_blue', TEAM_BLU, 255)):
        out.thumb(name, tex_round_win(color, a), mips=False)
    out.thumb('ig_slot', tex_slot(), mips=False)
    out.thumb('ig_slot_x', tex_slot_x(), mips=False)
    out.thumb('ig_gauge_mul', gauge_mul(), mips=False, team=True)
    for name, color in (('ig_bar_mul', RED), ('b/ig_bar_mul', BAR_BLU)):    # 0.9: one smooth bar
        out.thumb(name, mul_texture(STRIP_BAR[2], STRIP_BAR[3], 1, gap=0, color=color), mips=False)
    out.thumb('ig_uber_mul', mul_texture(UBER_BAR[2], UBER_BAR[3], 1, gap=0), mips=False, team=True)
    # the digits' team sheets and the additive ones under them, worked out per team (the pair must match exactly)
    for team, col in (('', RED), ('b/', BLU_ACCENT)):
        for name, box, feather in (('ig_digits', DIGITS_MUL, DIGITS_FEATHER), ('ig_ammo_digits', AMMO_DIGITS_MUL,
                                                                                AMMO_FEATHER)):
            out.thumb(team + name + '_mul', tex_team_mul(*box[2:], feather, col), mips=False)
            out.thumb(team + name + '_add', tex_team_add(*box[2:], feather, col), mips=False)
    out.thumb('ig_box_mul', sheet_spare(mul_texture(BOX_GAUGE[2], BOX_GAUGE[3], BOX_SEGS, vertical=True, gap=BOX_GAP),
                                        BOX_GAUGE[2]), mips=False)
    out.thumb('ig_white', Image.new('RGBA', (16, 16), (255, 255, 255, 255)), mips=False)  # our hud/health_color
    names = list(MODULATE) + ['b/' + n for n in TEAM_TEXTURES]
    for name in names:  # these multiply what is under them (Modulate shader) instead of covering it
        with open(os.path.join(out.root, 'materials/vgui/replay/thumbnails/rk', name + '.vmt'), 'w',
                  encoding='utf-8') as f:
            f.write('"Modulate"\n{\n\t"$basetexture"\t"vgui/replay/thumbnails/rk/%s"\n\t"$mod2x"\t"0"\n'
                    '\t"$ignorez"\t"1"\n}\n' % name)
    for name in list(ADDITIVE) + ['b/' + n for n in ADDITIVE]:
        with open(os.path.join(out.root, 'materials/vgui/replay/thumbnails/rk', name + '.vmt'), 'w',
                  encoding='utf-8') as f:
            f.write('"UnlitGeneric"\n{\n\t"$basetexture"\t"vgui/replay/thumbnails/rk/%s"\n\t"$additive"\t"1"\n'
                    '\t"$vertexcolor"\t"1"\n\t"$vertexalpha"\t"1"\n\t"$no_fullbright"\t"1"\n\t"$ignorez"\t"1"\n}\n'
                    % name)


# ------------------------------------------------------------------ scheme borders
def _border(image, corner, draw_w, draw_h, tall=None):
    return [['bordertype', 'scalable_image', None], ['backgroundtype', '2', None], ['image', T + image, None],
            ['src_corner_height', str(corner if tall is None else tall), None], ['src_corner_width', str(corner), None],
            ['draw_corner_width', str(draw_w), None], ['draw_corner_height', str(draw_h), None]]


BORDERS = {
    # the slash as tall as its label (no corners up and down): in two corners of a fixed height CARD SIZE L tore it apart
    'RK_Slash14': _border('ig_slash14', 64, SLASH_W, 0, 0),
    'RK_Slash16': _border('ig_slash16', 64, SLASH_W, 0, 0),
    'RK_SlashMM': _border('ig_slash_mm', 64, SLASH_W, 0, 0),
    'RK_Timer': _border('ig_timer', 0, 0, 0),
    'RK_ChargeName': _border('ig_name_charge', 0, 0, 0),   # patch_pipes
    'RK_UberPct': _border('ig_uber_pct', 0, 0, 0),
}


# ------------------------------------------------------------------ .res helpers
def img(name, x, y, w, h, image, z=1, **extra):
    e = {'ControlName': 'ImagePanel', 'fieldName': name, 'xpos': x, 'ypos': y, 'zpos': z, 'wide': w, 'tall': h,
         'visible': 1, 'enabled': 1, 'scaleImage': 1, 'image': T + image, 'mouseinputenabled': 0}
    e.update(extra)
    return e


def team_keys(image):
    """A CTFImagePanel's keys: `image` on RED (and for spectators), its BLU twin (b/<image>, build_art.to_blue) on BLU.
    The game swaps the picture itself when the local player changes team (localplayer_changeteam), so the HUD's
    crimson turns azure on BLU wherever it is a picture."""
    return dict(image=T + image, teambg_1=T + image, teambg_2=T + image, teambg_3=T + 'b/' + image)


def timg(name, x, y, w, h, image, z=1, **extra):
    """img() in the local player's team colour (CTFImagePanel, team_keys)."""
    e = img(name, x, y, w, h, image, z, **extra)
    e.update(ControlName='CTFImagePanel', **team_keys(image))
    return e


def lbl(name, x, y, w, h, text, font, fg, align='west', z=5, **extra):
    e = {'ControlName': 'CExLabel', 'fieldName': name, 'xpos': x, 'ypos': y, 'zpos': z, 'wide': w, 'tall': h,
         'visible': 1, 'enabled': 1, 'labelText': text, 'textAlignment': align, 'font': font, 'fgcolor': fg,
         'textinsetx': 0, 'mouseinputenabled': 0}
    e.update(extra)
    return e


def centred(x):
    """A corner-layout x -> the CENTRED layout's: the health card's family (left-anchored numbers) moves so the card ends
    INNER left of the centre, the ammo card's family ('rN', from the right edge) so the card starts INNER right of it."""
    if CORNERS:
        if isinstance(x, int):
            return x - CORNER_PULL
        if x.startswith('r'):
            return 'r%d' % (int(x[1:]) - CORNER_PULL)
        return x
    if isinstance(x, int):
        return 'c%d' % (x - CARD[0] - INNER - CARD[2])
    if x.startswith('r'):
        return 'c%d' % (INNER + AMMO[0] - int(x[1:]))
    return x


def put(node, x, y, w=None, h=None, alt=True, **extra):
    """Set a box given in the corner layout: the CENTRED twin goes in the plain keys, the corner one in *_minmode keys
    (cl_hud_minmode 1). alt=False: one box for both."""
    if kv._none(node, record=True):     # a panel gone from TF2's own file (kv.py)
        return
    for key in ('xpos_minmode', 'ypos_minmode'):
        kv.remove(node, key)
    dy = (HEALTH_DY if isinstance(x, int) else AMMO_DY if str(x).startswith('r') else 0) if alt else 0
    kv.setmany(node, xpos=centred(x) if alt else x, ypos=y + dy, **extra)
    if w is not None:
        kv.set(node, 'wide', w)
    if h is not None:
        kv.set(node, 'tall', h)
    if alt:
        node.append(['xpos_minmode', str(x), None])
        node.append(['ypos_minmode', str(y), None])
    return node


def add(body, entries, alt=True):
    blk = kv.add_block(body, entries['fieldName'], {k: v for k, v in entries.items()})
    if alt:
        put(blk, entries['xpos'], entries['ypos'])
    return blk


def at(local, origin=CARD):
    """Card-local box -> screen box."""
    x, y, w, h = local
    return origin[0] + x, origin[1] + y, w, h


def find(body, name):
    blk = kv.find(body, name)
    if blk is None:
        if not name.startswith('RK_'):   # one of TF2's the build lays out, gone from its file (kv.MISSING)
            kv.missing(name)
        blk = kv.add_block(body, name, {'fieldName': name})
    return blk


# ------------------------------------------------------------------ health card + portrait
def patch_health(root):
    body = kv.find(root, 'Resource/UI/HudPlayerHealth.res')
    # drawn over HudPlayerClass (zpos 1), which holds the card itself under the portrait (patch_class)
    pillar = HPBAR == 'pillar'
    kv.setmany(kv.find(body, 'HudPlayerHealth'), xpos=0, ypos=0, zpos=2, wide='f0', tall=480,
               HealthBonusPosAdj=overheal_adj(GAUGE[3], GAUGE[1] - CAP_TOP) if pillar else 0,
               HealthDeathWarning='0.49', HealthDeathWarningColor='255 255 255 255')
    x0, y0 = CARD[:2]
    # the game's fill (white: ours, or the stock cross sv_pure keeps) rises bottom-up in a panel three gauges wide;
    # the gauge's own Modulate sheet over its middle cuts it into the preview's 16 segments in the team's colour, the
    # card's unlit segments dim under it, and two opaque pieces of the card hide the fill's outer thirds (GAUGE_FILL)
    gx, gy, gw, gh = at(GAUGE)
    put(kv.find(body, 'PlayerStatusHealthImageBG'), gx, gy, gw, gh, zpos=1, image=T + 'blank')
    put(kv.find(body, 'PlayerStatusHealthImage'), *at(GAUGE_FILL), zpos=2)
    add(body, timg('RK_HealthMul', gx, gy, gw, gh, 'ig_gauge_mul', z=3))
    for side, box in GAUGE_SIDES.items():  # pinned to the gauge's sheet, edge to edge (see GAUGE_SIDES)
        ours, theirs = GAUGE_PINS[side]
        kv.remove(body, 'RK_GaugeSide_' + side)
        kv.add_block(body, 'RK_GaugeSide_' + side, timg(
            'RK_GaugeSide_' + side, 0, 0, box[2], box[3], 'ig_gauge_side_' + side, z=6, pin_to_sibling='RK_HealthMul',
            pin_corner_to_sibling=ours, pin_to_sibling_corner=theirs))
    # overheal and near death: the game pulses this panel (HudHealthBonusPulse / HudHealthDyingPulse), a plain image
    # it makes itself, so it stays empty (PILLAR: the overheal's level, OVER_WIDE) and the HUD's animations (build.py
    # ANIMS) pulse two of ours instead, both in the team's colour. Over the gauge's side pieces and the digits' sheets
    # (under those they came out as dark boxes), under the digits; the gauge is cut out of them (gauge_hole)
    bonus = kv.find(body, 'PlayerStatusHealthBonusImage')
    if pillar:   # over the gauge's sheet, under its side pieces, the line on its top edge, the lit frame over all
        put(bonus, *at(overheal_box(GAUGE)), zpos=4, image=T + 'ig_overheal', visible=0, alpha=0)
        lw, lh, up = OVER_LINE
        for name, image, tall, ours in (('RK_OverLight', 'ig_overheal_light', up, 'PIN_CENTER_BOTTOM'),
                                        ('RK_OverLine', 'ig_overheal_line', lh - up, 'PIN_CENTER_TOP')):
            kv.remove(body, name)
            kv.add_block(body, name, img(name, 0, 0, lw, tall, image, z=5, alpha=0,
                                         pin_to_sibling='PlayerStatusHealthBonusImage', pin_corner_to_sibling=ours,
                                         pin_to_sibling_corner='PIN_CENTER_TOP'))
        l, t, r, b = OVER_FRAME
        add(body, timg('RK_OverFrame', gx - l, gy - t, gw + l + r, gh + t + b, 'ig_overheal_frame', z=7, alpha=0))
    else:
        put(bonus, x0, y0, CARD[2], CARD[3], zpos=1, image=T + 'blank', visible=0)
    add(body, timg('RK_HealthFlash', x0, y0, CARD[2], CARD[3], 'ig_health_glow', z=9, alpha=0))
    add(body, timg('RK_HealthDanger', x0, y0, CARD[2], CARD[3], 'ig_health_danger', z=9, alpha=0))
    add(body, img('RK_HealthTears', x0, y0, CARD[2], CARD[3], 'ig_health_tears', z=10))
    # near death the wall also seeps in round the screen's edges (HudHealthDyingPulse); the panel is the screen
    kv.remove(body, 'RK_EdgeDanger')
    kv.add_block(body, 'RK_EdgeDanger', timg('RK_EdgeDanger', 0, 0, 'f0', 480, 'ig_edge_danger', z=0, alpha=0))
    dx, dy, dw, dh = at(DIGITS)
    put(kv.find(body, 'PlayerStatusHealthValue'), dx, dy, dw, dh, zpos=11, font='RK_Digits', fgcolor='RK_Text',
        textAlignment='west', textinsetx=0)
    # the bloom and the ghost are white under the team's sheet (DIGITS_MUL): crimson on RED, azure on BLU; the
    # additive sheet before it keeps the card round them as it is
    # PANELS: GLASS: no sheets (worked out for the opaque card, over glass they showed as a red box round the
    # digits); the bloom and ghost are drawn crimson themselves, the ghost as the split's red side
    glassy = card_alpha() < 255
    add(body, lbl('RK_HealthGlow', dx, dy, dw, dh, '%Health%', 'RK_Digits' + 'Glow',
                  '224 26 46 90' if glassy else '255 255 255 150', z=5))
    add(body, lbl('RK_HealthGhost', dx - 1, dy, dw, dh, '%Health%', 'RK_Digits',
                  '255 20 60 140' if glassy else '255 255 255 170', z=6))
    # near death the digits flash in the team's colour: a label cannot follow the team, so the white digits fade out
    # for a moment over this copy of them, white under the team's sheet like the ghost (HudHealthDyingPulse)
    add(body, lbl('RK_HealthHot', dx, dy, dw, dh, '%Health%', 'RK_Digits', '255 255 255 0', z=6))
    if not glassy:
        add(body, timg('RK_DigitsAdd', *at(DIGITS_MUL), 'ig_digits_add', z=7))
        add(body, timg('RK_DigitsMul', *at(DIGITS_MUL), 'ig_digits_mul', z=8))
    # the chromatic split: the ghost is its red side, this cyan copy over the sheet its other
    add(body, lbl('RK_HealthSplit', dx + 1, dy, dw, dh, '%Health%', 'RK_DigitsSplit', '0 214 255 110', z=10))
    # "/ 200". game: TF2 sends the max health only while health is 5 or more under it (tf_hud_playerstatus.cpp,
    # SetHealth), so "/ 200" shows whenever you are hurt; the slash is the border of an invisible copy of the number,
    # sized to it (auto_wide_tocontents), so it comes and goes with the number
    add(body, lbl('RK_MaxSlash', x0 + MAX_X, y0 + MAX_TOP, 0, MAXNUM_T, '%MaxHealth%', 'RK_Digits', '0 0 0 0', z=12,
                  auto_wide_tocontents=1, border='RK_Slash14', paintborder=1, paintbackground=0))
    put(kv.find(body, 'PlayerStatusMaxHealthValue'), x0 + MAX_NUM_X, y0 + MAX_TOP, 40, MAXNUM_T, zpos=12,
        font='RK_MaxNum', fgcolor='%d %d %d 255' % name_grey(), textAlignment='west', textinsetx=0)
    for ent in body:  # bleed, milk, marked for death...: beside the card's top right
        if isinstance(ent[1], list) and (ent[0].startswith('PlayerStatus_') or ent[0] in STATUS_ICONS):
            put(ent[1], x0 + CARD[2] + 4, y0, 18, 18)


STATUS_ICONS = ('PlayerStatusBleedImage', 'PlayerStatusHookBleedImage', 'PlayerStatusMilkImage', 'PlayerStatusGasImage',
                'PlayerStatusMarkedForDeathImage', 'PlayerStatusMarkedForDeathSilentImage', 'PlayerStatusSlowed')

# the 3D model framed like the preview's portrait: head and shoulders down to the waist. The stock camera data per
# class is kept (distance, side offset, turn) and the height and field of view are worked out so the view spans
# HEAD_TOP + 5 down to HEAD_TOP + 5 - 2 * HALF world units: (head top above the feet, half the view's height)
FRAME = {'Scout': (76, 23), 'Soldier': (82, 24), 'Pyro': (80, 25), 'Demoman': (78, 24), 'Heavy': (86, 28),
         'Engineer': (74, 23), 'Medic': (84, 24), 'Sniper': (84, 24), 'Spy': (82, 23)}


def frame_model(panel):
    data = kv.find(panel, 'customclassdata')
    if data is None:
        return
    aspect = PHOTO[2] / PHOTO[3]
    for cls, (top, half) in FRAME.items():
        blk = kv.find(data, cls)
        if blk is None:
            continue
        dist = float(kv.get(blk, 'origin_x') or 150)
        fov = 2 * math.degrees(math.atan(half * aspect / dist))
        kv.setmany(blk, fov='%.1f' % fov, origin_z='%d' % -round(top + 5 - half))


def patch_class(root):
    body = kv.find(root, 'Resource/UI/HudPlayerClass.res')
    # the health card lives here, under the portrait; the digits and gauge draw over it from HudPlayerHealth (zpos 2)
    kv.setmany(kv.find(body, 'HudPlayerClass'), xpos=0, ypos=0, zpos=1, wide='f0', tall=480)
    add(body, timg('RK_HealthCard', CARD[0], CARD[1], CARD[2], CARD[3], 'ig_health', z=0))
    px, py, pw, ph = at(PHOTO)
    add(body, timg('RK_PhotoBG', px, py, pw, ph, 'ig_photo_bg', z=1))
    model = kv.find(body, 'classmodelpanel')
    put(model, px, py, pw, ph, zpos=2)
    frame_model(model)
    # 2D mode (HUD Settings > PLAYER CHARACTER, cl_hud_playerclass_use_playermodel 0): the class art fills the
    # portrait's lower square
    put(kv.find(body, 'PlayerStatusClassImage'), px, py + ph - pw, pw, pw, zpos=2)
    for n in ('classmodelpanelBG', 'PlayerStatusClassImageBG'):
        put(kv.find(body, n), 0, 0, 0, 0, alt=False)
    for n in ('PlayerStatusSpyImage', 'PlayerStatusSpyOutlineImage'):
        put(kv.find(body, n), px + 2, py + ph - 28, 26, 26, zpos=4)
    add(body, timg('RK_PhotoFx', px, py, pw, ph, 'ig_photo_fx', z=3))


def patch_killstreak(root):
    """The 撃破 STREAK 03 row of the health card. game: the count has no leading zero."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    x, y, w, h = at(STREAK)
    put(kv.find(body, 'HudItemEffectMeter'), x, y, w, h, zpos=3)  # over the health card
    kv.setmany(kv.find(body, 'ItemEffectMeterBG'), xpos=0, ypos=0, zpos=0, wide=w, tall=h, **team_keys('ig_streak'))
    kv.setmany(kv.find(body, 'ItemEffectMeterCount'), xpos=STREAK_NUM_X, ypos=0, zpos=2, wide=20, tall=h,
               font='RK_StreakNum', textAlignment='west', fgcolor='RK_Text', textinsetx=0)
    kv.setmany(kv.find(body, 'ItemEffectMeterLabel'), xpos=0, ypos=0, wide=0, tall=0, visible=0)


# ------------------------------------------------------------------ ammo card
def patch_ammo(root):
    body = kv.find(root, 'Resource/UI/HudAmmoWeapons.res')
    w, h = AMMO[2], AMMO[3]
    blk = kv.find(body, 'HudWeaponAmmoBG')
    kv.setmany(blk, xpos=0, ypos=0, zpos=0, wide=w, tall=h, scaleImage=1, **team_keys('ig_ammo'))
    for key in ('teambg_2_lodef', 'teambg_3_lodef'):
        kv.remove(blk, key)
    # low ammo: the game finds this panel as a plain image (it would not find a team one) and runs HudLowAmmoPulse on
    # it; it stays empty and the HUD's pulse (build.py ANIMS) flashes RK_AmmoFlash, in the team's colour, instead
    low = kv.find(body, 'HudWeaponLowAmmoImage')
    kv.setmany(low, xpos=0, ypos=0, zpos=1, wide=w, tall=h, image=T + 'blank', scaleImage=1)
    for key in ('teambg_1', 'teambg_2', 'teambg_3', 'teambg_2_lodef', 'teambg_3_lodef'):
        kv.remove(low, key)
    # over the digits' sheets (under them it came out as a dark box), under the digits
    kv.add_block(body, 'RK_AmmoFlash', timg('RK_AmmoFlash', 0, 0, w, h, 'ig_ammo_low', z=9, alpha=0))
    kv.add_block(body, 'RK_AmmoTears', img('RK_AmmoTears', 0, 0, w, h, 'ig_ammo_tears', z=13))
    x, y, dw, dh = AMMO_DIGITS
    big = dict(font='RK_Digits', textAlignment='east', textinsetx=0)
    # a weapon without a clip (flamethrower, minigun, medigun...) has no "/ 20" after its number: that number
    # (AmmoNoClip) moves right, into the middle of the card's free side, instead of ending where the clip's does
    for n, dx, z, col in (('AmmoInClip', 0, 11, 'RK_Text'), ('AmmoNoClip', AMMO_NOCLIP_DX, 11, 'RK_Text'),
                          ('AmmoInClipShadow', 1, 10, '0 214 255 110'),
                          ('AmmoNoClipShadow', AMMO_NOCLIP_DX + 1, 10, '0 214 255 110')):
        kv.setmany(kv.find(body, n), xpos=x + dx, ypos=y, wide=dw, tall=dh, zpos=z, fgcolor=col, **big)
        if 'Shadow' in n:  # the cyan split copy, back: each clip label's own shadow, so it follows that label
            kv.set(kv.find(body, n), 'font', 'RK_DigitsSplit')
    # the shared bloom (one %Ammo% label for both clip labels) would stay behind the moved number: gone; the cyan
    # copy is the shadow labels now (above)
    kv.remove(body, 'RK_AmmoGlow')
    kv.remove(body, 'RK_AmmoSplit')
    if card_alpha() == 255:   # PANELS: GLASS: no sheets (see patch_health)
        kv.add_block(body, 'RK_AmmoAdd', timg('RK_AmmoAdd', *AMMO_DIGITS_MUL, 'ig_ammo_digits_add', z=7))
        kv.add_block(body, 'RK_AmmoMul', timg('RK_AmmoMul', *AMMO_DIGITS_MUL, 'ig_ammo_digits_mul', z=8))
    kv.setmany(kv.find(body, 'AmmoInReserve'), xpos=RES_NUM_X, ypos=RES_TOP, wide=36, tall=RESERVE_T, zpos=12,
               font='RK_ReserveNum', fgcolor='%d %d %d 255' % name_grey(), textAlignment='west', textinsetx=0)
    # "/ 20": the reserve's shadow label is shown and hidden with the reserve, so it carries the slash (see patch_health)
    shadow = kv.find(body, 'AmmoInReserveShadow')
    kv.setmany(shadow, xpos=RES_X, ypos=RES_TOP, wide=0, tall=RESERVE_T, zpos=12, font='RK_Digits', fgcolor='0 0 0 0',
               textAlignment='west', textinsetx=0, auto_wide_tocontents=1, border='RK_Slash16', paintborder=1,
               paintbackground=0)


def ammo_box(alt=False):
    """alt: the corner layout."""
    x, y, w, h = AMMO
    return ('r%d' % x, y, w, h) if alt else (centred('r%d' % x), y + AMMO_DY, w, h)


# ------------------------------------------------------------------ meter strips
# Every item meter is the preview's BUFF BANNER strip: the game's own name for it on the left (game: painted white by
# the game), its bar cut into 22 crimson segments (a Modulate sheet over the white bar the game paints) or its count.
# Several meters can show at once, so each file has a fixed row stacking up from the first strip; files one class
# can show together sit in different rows (checked against the game's per-class meter list, CreateHudElementsForClass):
#   0  the generic file (Sandman, the Heavy's foods, Jarate, Razorback, banners, cloak, Gas Passer, Dragon's Fury),
#      the Bison, the Vita-Saw and the engineer's metal (patch_account)
#   1  a class's own weapon meter: Bonk / Mad Milk / Cleaver, minigun, Eyelander, Air Strike, Cow Mangler, Bazaar
#      Bargain, Heatmaker, Diamondback, Frontier Justice, Pomson, the Pyro's Manmelter and Thermal Thruster, the
#      Medic's MvM shield
#   2  the Soda Popper / Baby Face's Blaster (a Scout's primary, over the Sandman and Bonk), the Spy-cicle (over cloak
#      and Diamondback), the Phlogistinator (a Pyro's primary, over the Manmelter or Thermal Thruster)
#   3  the meters any class can have: the MvM canteen, the Halloween kart, the Mannpower powerup
#   4  the Spy's sapper (MvM only: cloak, Diamondback, Spy-cicle and canteen under it)
# The Gas Passer and the Dragon's Fury load the same generic file, so with both on they share its place (in the stock
# HUD too: a file cannot tell its two copies apart).
METER_ROW = {
    'huditemeffectmeter_organs.res': 0, 'huditemeffectmeter_raygun.res': 0,
    'huditemeffectmeter_cleaver.res': 1, 'huditemeffectmeter_scout.res': 1, 'huditemeffectmeter_particlecannon.res': 1,
    'huditemeffectmeter_demoman.res': 1, 'huditemeffectmeter_heavy.res': 1, 'huditemeffectmeter_engineer.res': 1,
    'huditemeffectmeter_pomson.res': 1, 'huditemeffectmeter_sniper.res': 1, 'huditemeffectmeter_sniperfocus.res': 1,
    'huditemeffectmeter_spy.res': 1, 'hudrocketpack.res': 1,
    'huditemeffectmeter_sodapopper.res': 2, 'huditemeffectmeter_spyknife.res': 2, 'huditemeffectmeter_pyro.res': 2,
    'huditemeffectmeter_powerupbottle.res': 3, 'huditemeffectmeter_kartcharge.res': 3, 'hudpowerupeffectmeter.res': 3,
    'huditemeffectmeter_halloweensouls.res': 3,
    'huditemeffectmeter_sapper.res': 4,
}


def strip_box(row=0, alt=False):
    """Item meter strip `row`, stacked over the ammo card: in the corners right-aligned with it (the screen's edge),
    in CENTRED left-aligned with its inner edge, the side toward the crosshair; alt: the corner layout."""
    x, y, w, h = STRIP
    if alt:  # MINMODE: under the ammo plate, more rows going down; the rows the screen has no room for under it
        # (CORNERS+ lowers the plates near the foot: two rows) go over the plate, stacking up
        below = max(1, int((480 - 2 - h - minmode.METER_Y) // STRIP_STEP) + 1)
        if row < below:
            return minmode.ax(0), minmode.METER_Y + row * STRIP_STEP, w, h
        return minmode.ax(0), minmode.MM_Y - 4 - h - (row - below) * STRIP_STEP, w, h
    if CORNERS:  # over the ammo card, at the screen's edge
        return 'r%d' % (x - CORNER_PULL), y + AMMO_DY - row * STRIP_STEP, w, h
    return 'c%d' % INNER, y + AMMO_DY - row * STRIP_STEP, w, h


# The game paints an item meter's fill white, and pulsing red while the item is in use or ready (a banner, the
# Phlogistinator, the Soda Popper, the Heatmaker, the Carbine... CHudItemEffectMeter::ShouldFlash). A sheet only
# multiplies: under one in the HUD's azure that red came out black next to the lit empty track, so on BLU the bar read
# backwards. BLU's bars are an ice blue instead, which leaves the red red, over a darker track.
BAR_BLU = (165, 212, 255)
SHEET_TRACK = '84 82 88 255'   # the empty track under a sheet
# The Cow Mangler's bar goes from red to white when a charged shot is ready: under RED's sheet the two look the same.
# It keeps no sheet: TF2's own white / red fill over a dark track.
NO_SHEET = {'huditemeffectmeter_particlecannon.res'}
BARE_TRACK = '66 64 70 255'    # such a bar's empty track


def patch_meter(root, rel):
    fname = rel.split('/')[-1]
    body = next(e[1] for e in root if isinstance(e[1], list))
    top = find(body, 'HudItemEffectMeter')
    row = METER_ROW.get(fname, 0)
    x, y, w, h = strip_box(row)
    put(top, x, y, w, h, alt=False)   # strip_box gives the layout's own box (CORNERS / CORNERS+ included)
    kv.set(top, 'xpos_minmode', strip_box(row, True)[0])
    kv.set(top, 'ypos_minmode', strip_box(row, True)[1])
    for key in [e[0] for e in top if e[0].lower().startswith(('x_offset', 'y_offset'))]:
        kv.remove(top, key)
    based = any(e[0].lower() == '#base' for e in root)
    if based and kv.find(body, 'ItemEffectMeterBG') is None:
        return  # a #base file (Pyro) takes the generic strip as it is: only its row differs
    bg = find(body, 'ItemEffectMeterBG')
    kv.setmany(bg, xpos=0, ypos=0, zpos=0, wide=w, tall=h, scaleImage=1, visible=1, **team_keys('ig_strip'))
    lx, ly, lw, lh = STRIP_LABEL
    lab = kv.find(body, 'ItemEffectMeterLabel')
    if lab is not None:
        kv.setmany(lab, xpos=lx, ypos=ly, zpos=2, wide=lw, tall=lh, font='RK_StripLabel', textAlignment='west',
                   textinsetx=0, autoResize=0, visible=1)
    lab2 = kv.find(body, 'ItemEffectMeterLabel2')
    if lab2 is not None:
        kv.setmany(lab2, xpos=0, ypos=0, wide=0, tall=0)
    bx, by, bw, bh = STRIP_BAR
    bar = kv.find(body, 'ItemEffectMeter')
    count = kv.find(body, 'ItemEffectMeterCount')
    bar_shown = bar is not None and kv.get(bar, 'visible') != '0'
    if bar_shown and count is not None:    # the Halloween kart: its damage ("150%") right of a shorter bar
        bw = w - bx - KART_COUNT_W - 4
    sheet = fname not in NO_SHEET
    if bar is not None:
        kv.setmany(bar, xpos=bx, ypos=by, zpos=2, wide=bw, tall=bh,
                   bgcolor_override=SHEET_TRACK if sheet else BARE_TRACK, fgcolor_override='255 255 255 255')
    kv.remove(body, 'RK_BarMul')
    if bar_shown and sheet:
        kv.add_block(body, 'RK_BarMul', timg('RK_BarMul', bx, by, bw, bh, 'ig_bar_mul', z=3))
    if count is not None:
        # a count (revenge crits, heads, organs...) in the middle of the strip, clear of the name on its left
        nx, ny, nw, nh = STRIP_COUNT
        align = 'center'
        if bar_shown:
            nx, nw, align = bx + bw, KART_COUNT_W, 'east'
        kv.setmany(count, xpos=nx, ypos=ny, zpos=4, wide=nw, tall=nh, font='RK_StripNum', fgcolor='RK_Text',
                   textAlignment=align, textinsetx=0, autoResize=0)
    for i in range(1, 4):  # heavy kill-combo class icons: small, right of the bar
        blk = kv.find(body, 'KillComboClassIcon%d' % i)
        if blk is not None:
            kv.setmany(blk, xpos=bx + (i - 1) * 9, ypos=by - 1, zpos=4, wide=8, tall=8)
    icon = kv.find(body, 'ItemEffectIcon')  # MvM canteen
    if icon is not None:
        kv.setmany(icon, xpos=bx + bw - 11, ypos=1, wide=11, tall=11, zpos=4)


def center_box(alt=False):
    """The centre strip (sticky bombs, ÜberCharge, metal): in CENTRED on the cards' line between them."""
    return CENTER if alt else (CENTER[0], CENTRE_LINE - STRIP[3] // 2)


def patch_pipes(root):
    """The Demoman's centre strip: STICKY and the count, or with a shield CHARGE and its bar. The game shows one or the
    other (CHudDemomanPipes::OnTick: the sticky panels, or ChargeMeter and ChargeLabel), but never touches the strip's
    background or a panel of ours: so the glass is the background's alone, plain, and each name sits on a panel the
    game swaps. (1.4.7 had the CHARGE strip and the bar's sheet always there under the sticky strip: with PANELS:
    GLASS they showed through it.)"""
    body = next(e[1] for e in root if isinstance(e[1], list))
    w, h = STRIP[2], STRIP[3]
    kv.setmany(kv.find(body, 'background'), xpos=0, ypos=0, zpos=0, wide=w, tall=h, scaleImage=1, visible=1,
               **team_keys('ig_strip'))
    # the word is the border of the game's label, whose text stays empty (as the "/" before the max health)
    kv.setmany(kv.find(body, 'ChargeLabel'), xpos=0, ypos=0, zpos=2, wide=w, tall=h, visible=0, labelText='',
               autoResize=0, border='RK_ChargeName', paintborder=1, paintbackground=0)
    # no sheet over the bar (NO_SHEET): the game paints it green, orange, then red as a charge runs out (it says when
    # the hit is a crit), and BLU's sheet turned red into black
    bx, by, bw, bh = STRIP_BAR
    kv.setmany(kv.find(body, 'ChargeMeter'), xpos=bx, ypos=by, zpos=1, wide=bw, tall=bh, visible=0,
               fgcolor_override='255 255 255 255', bgcolor_override=BARE_TRACK)
    kv.remove(body, 'RK_BarMul')
    for panel, color in (('PipesPresentPanel', 'RK_Text'), ('NoPipesPresentPanel', '%d %d %d 255' % name_grey())):
        pnl = kv.find(body, panel)
        if pnl is None:
            continue
        kv.setmany(pnl, xpos=0, ypos=0, zpos=3, wide=w, tall=h)
        kv.setmany(kv.find(pnl, 'PipeIcon'), xpos=0, ypos=0, wide=0, tall=0)
        kv.remove(pnl, 'RK_PipesStrip')
        kv.add_block(pnl, 'RK_PipesName', img('RK_PipesName', 0, 0, w, h, 'ig_name_sticky', z=0))
        # the count in the middle of the strip (STICKY on its left)
        for n, fg in (('NumPipesLabel', color), ('NumPipesLabelDropshadow', '0 0 0 0')):
            blk = kv.find(pnl, n)
            if blk is not None:
                kv.setmany(blk, xpos=STRIP_COUNT[0], ypos=STRIP_COUNT[1], wide=STRIP_COUNT[2], tall=STRIP_COUNT[3],
                           zpos=2, font='RK_StripNum', fgcolor=fg, textAlignment='center', textinsetx=0)
    # a layout switch reloads the HUD and the game refreshes the count only when it changes: the count panel waits
    # hidden for the game, the none-out panel says 0 by itself
    kv.set(kv.find(body, 'PipesPresentPanel'), 'visible', 0)
    for n in ('NumPipesLabel', 'NumPipesLabelDropshadow'):
        kv.set(kv.find(kv.find(body, 'NoPipesPresentPanel'), n), 'labelText', '0')


def patch_charge(root, track=True):
    """Sticky launcher, Huntsman and Dragon's Fury charge-up (HudDemomanCharge.res, HudBowCharge.res,
    HudFlameRocketCharge.res): a plain white bar, as long as the centre strip above it (patch_hudlayout), the same on
    both teams. The game shows it whenever the weapon is out, empty but for a charge. track: its faint empty track
    shows then (the sticky launcher has none: under the STICKY strip, which is as long, it was a stray bar)."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    kv.setmany(find(body, 'ChargeMeter'), ControlName='ContinuousProgressBar', fieldName='ChargeMeter', xpos=0, ypos=0,
               zpos=1, wide=STRIP[2], tall=CHARGE_H, visible=1, enabled=1, fgcolor_override='236 232 232 255',
               bgcolor_override='236 232 232 45' if track else '0 0 0 0')
    kv.remove(body, 'RK_ChargeMul')


UBER_NUM = (u(68), 1, 14, 11)   # the percent, right of the ÜBER label


def patch_uber(root):
    """ÜberCharge (0.9): the Über card, its 22-segment bar under the label, the percent large at the right. The
    Vaccinator's four charges take the bar's place (the game paints them white; the Modulate sheet turns them
    crimson), its resist icon in the card's top left corner."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    w, h = UBER_CARD
    bg = kv.find(body, 'Background')
    kv.setmany(bg, xpos=0, ypos=0, zpos=0, wide=w, tall=h, scaleImage=1, **team_keys('ig_uber_card'))
    for key in ('teambg_2_lodef', 'teambg_3_lodef'):
        kv.remove(bg, key)
    nx, ny, nw, nh = UBER_PCT
    for n, text in (('ChargeLabel', '%charge%'), ('IndividualChargesLabel', '%charge_count%')):
        kv.setmany(kv.find(body, n), labelText=text, xpos=nx, ypos=ny, zpos=4, wide=nw - 6, tall=nh, font='RK_UberNum',
                   fgcolor='RK_Text', textAlignment='east', textinsetx=0)
    # the "%" is the border of the percent's label, so it goes with it: the Vaccinator has a count of charges there
    # instead ("2", which a "%" of its own made "2%")
    kv.setmany(kv.find(body, 'ChargeLabel'), wide=nw - 6 + UBER_PCT_W, textinsetx=UBER_PCT_W, use_proportional_insets=1,
               border='RK_UberPct', paintborder=1, paintbackground=0)
    kv.remove(body, 'RK_UberPct')
    blk = kv.find(body, 'HealthClusterIcon')
    if blk is not None:
        kv.setmany(blk, xpos=0, ypos=0, wide=0, tall=0)
    bx, by, bw, bh = UBER_BAR
    gap = 1
    seg = (bw - 3 * gap) // 4
    for i in range(4):
        sx = bx + i * (seg + gap)
        blk = kv.find(body, 'ChargeMeter%d' % (i + 1))
        if blk is not None:
            kv.setmany(blk, xpos=sx, ypos=by, zpos=2, wide=seg if i < 3 else bx + bw - sx, tall=bh,
                       bgcolor_override='118 116 120 255')
    kv.setmany(kv.find(body, 'ChargeMeter'), xpos=bx, ypos=by, zpos=2, wide=bw, tall=bh,
               fgcolor_override='255 255 255 255', bgcolor_override='118 116 120 255')
    kv.remove(body, 'RK_UberMul')
    kv.add_block(body, 'RK_UberMul', timg('RK_UberMul', bx, by, bw, bh, 'ig_uber_mul', z=3))
    kv.remove(body, 'RK_UberName')
    kv.add_block(body, 'RK_UberName', timg('RK_UberName', 0, 0, w, h, 'ig_uber_name', z=1, alpha=255))
    kv.remove(body, 'RK_UberReady')
    kv.add_block(body, 'RK_UberReady', timg('RK_UberReady', 0, 0, w, h, 'ig_uber_ready', z=6, alpha=0))
    blk = kv.find(body, 'ResistIcon')
    if blk is not None:  # the game pins it to the panel's top left; over the full-Über flash (6) and breach (7)
        kv.setmany(blk, xpos=0, ypos=0, zpos=8, wide=16, tall=16)


ACCOUNT_RISE = 36   # the metal panel reaches this far above its strip: the +/- metal numbers float up in it
ACCOUNT_SIDE = 40   # and this far past the strip's end: they rise beside it


def account_left():
    """How much of ACCOUNT_SIDE is left of the strip: all in CORNERS, whose strips end at the screen's side."""
    return ACCOUNT_SIDE if CORNERS else 0


def patch_account(root):
    """The engineer's metal: the METAL strip over the ammo card, in the first row of the item meters (the engineer's
    own meters, revenge crits and the Pomson, sit a row up: METER_ROW), the count in its middle; the +/- metal
    floats up beside it, clear of the rows over it and of the reserve on MINMODE's plate (it rose across them)."""
    body = kv.find(root, 'Resource/UI/HudAccountPanel.res')
    w, h, left = STRIP[2], STRIP[3], account_left()
    kv.setmany(kv.find(body, 'CHudAccountPanel'), delta_item_x=8 if left else w + 4, delta_item_start_y=ACCOUNT_RISE - 1,
               delta_item_end_y=2, PositiveColor='236 232 232 255', NegativeColor='255 52 76 255',
               delta_item_font='RK_FloatNum')
    kv.setmany(kv.find(body, 'AccountBG'), xpos=left, ypos=ACCOUNT_RISE, wide=w, tall=h, scaleImage=1,
               **team_keys('ig_strip_metal'))
    kv.setmany(kv.find(body, 'MetalIcon'), xpos=0, ypos=0, wide=0, tall=0)
    nx, ny, nw, nh = STRIP_COUNT
    kv.setmany(kv.find(body, 'AccountValue'), xpos=left + nx, ypos=ACCOUNT_RISE + ny, wide=nw, tall=nh, font='RK_StripNum',
               fgcolor='RK_Text', textAlignment='center', textinsetx=0)


def patch_damage(root):
    body = kv.find(root, 'Resource/UI/HudDamageAccount.res')
    # 0.9 (preview 05): the damage you deal large and white (outlined, it floats over the map), heals in cyan
    kv.setmany(kv.find(body, 'CDamageAccountPanel'), PositiveColor='0 214 255 255', NegativeColor='246 242 242 255',
               delta_lifetime='1.6', delta_item_font='RK_Damage', delta_item_font_big='RK_DamageBig')


# ------------------------------------------------------------------ target ID
def patch_targetid(root):
    """(806, 600)-(1114, 648): the team bar, the name, the second line, the health with its 8-segment gauge.
    game: the game puts the health tile left of the name and sizes the card to the name, so the health block sits at
    the left end instead of the right; the name is drawn white (Label.TextColor) by the game."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    kv.setmany(kv.find(body, 'TargetIDBG'), xpos=0, ypos=0, tall=TID_H, image=T + 'ig_tid_ink',
               teambg_1=T + 'ig_tid_ink', teambg_2=T + 'ig_tid_red', teambg_3=T + 'ig_tid_blue')
    for n, image in (('TargetIDBG_Spec_Blue', 'ig_tid_blue'), ('TargetIDBG_Spec_Red', 'ig_tid_red')):
        blk = kv.find(body, n)
        if blk is not None:
            kv.setmany(blk, image=T + image, tall=TID_H, src_corner_width=0, src_corner_height=0, draw_corner_width=0,
                       draw_corner_height=0)
    # the health tag (a building's; a player's floats over their head, patch_health_icon), centred in the card's height
    kv.setmany(kv.find(body, 'SpectatorGUIHealth'), xpos=2, ypos=(TID_H - TAG[1]) // 2, wide=TAG[0], tall=TAG[1])
    if HPBAR == 'pillar':   # the tag's overheal (patch_spec_health) fills its gauge at the most overheal
        kv.set(kv.find(body, 'SpectatorGUIHealth'), 'HealthBonusPosAdj', tag_overheal_adj())
    kv.setmany(kv.find(body, 'TargetNameLabel'), ypos=1, tall=11, font='RK_TidName', textinsetx=0)
    kv.setmany(kv.find(body, 'TargetDataLabel'), ypos=11, tall=9, font='RK_TidData', textinsetx=0)
    # the second line may be a killstreak or (for a Medic) the patient's clip: a small picture, then the number. The
    # game's text leaves four spaces for it ("    %s1"), 15 px in our font. The stock pictures sat 20 units down, at
    # the foot of our lower card (TID_H), so all that was left of them was their top edge over a lone number. The
    # ammo's follows the line, a unit left of its start and one down (signs: GAUGE_PINS); the killstreak's gets its x
    # from the game, 3 to 9 px right of the line's start (most with an avatar; MINMODE: 6 px left of it to none), so it
    # is pinned to the right foot of a point left of the card, which takes that much back
    ammo, streak = (kv.find(body, n) for n in ('AmmoIcon', 'KillStreakIcon'))
    if ammo is not None:
        kv.setmany(ammo, xpos=1, ypos=-1, wide=TID_SIGN, tall=TID_SIGN, pin_to_sibling='TargetDataLabel',
                   pin_corner_to_sibling='PIN_TOPLEFT', pin_to_sibling_corner='PIN_TOPLEFT')
    if streak is not None:
        kv.add_block(body, 'RK_StreakPin', dict(ControlName='Panel', fieldName='RK_StreakPin', xpos=-5, xpos_minmode=-1,
                                                ypos=-1, wide=1, tall=1, visible=0, enabled=0))
        kv.setmany(streak, xpos=0, ypos=12, wide=TID_SIGN, tall=TID_SIGN, pin_to_sibling='RK_StreakPin',
                   pin_corner_to_sibling='PIN_TOPLEFT', pin_to_sibling_corner='PIN_BOTTOMRIGHT')
    # an engineer looking at a building of theirs: the key that picks it up, in a sub panel the game puts right of
    # the card and makes as tall as the card. The game stacks its pictures up from the key's label (the arrows over
    # it, the building over the arrows); the stock label sat 22 units down, below the card's foot (TID_H), where it
    # was cut off. The label sits in the card's lower half now, the building over it, the arrows left out
    mv = kv.find(body, 'MoveableSubPanel')
    if mv is not None:
        # a plain vgui Label: fgcolor_override (fgcolor is CExLabel only)
        kv.setmany(kv.find(mv, 'MoveableKeyLabel'), ypos=TID_H - 9, tall=8, font='RK_SlotTime',
                   fgcolor_override='RK_Text')
        kv.setmany(kv.find(mv, 'MoveableSymbolIcon'), wide=0, tall=0)
        kv.setmany(kv.find(mv, 'MoveableIcon'), wide=10, tall=10)
    for key in ('font_minmode', 'ypos_minmode', 'xpos_minmode'):
        for n in ('TargetNameLabel', 'TargetDataLabel'):
            kv.remove(kv.find(body, n), key)


def patch_spec_health(root, font='RK_TidHealth'):
    """The health tag (SpectatorGUIHealth.res): the target ID's for buildings and the one the game floats over the
    head of the player you look at (patch_health_icon). The number on black glass and, right of it, a 6-segment gauge
    that fills from the bottom in the team's colour as the health does (crimson on RED, azure on BLU).
    game: the fill is hud/health_color, which Valve's servers keep stock (a cross), and the code paints it white. Its
    panel is three gauges wide, centred on the gauge (see GAUGE_FILL), and the tag's opaque glass goes over it with a
    window on the gauge (tex_tag_plate): only the cross's upright shows, a plain bar, and the arms vanish under the
    glass. Under the fill the gauge's faint segments; over the gauge alone a Modulate sheet that tints it and cuts it
    into segments (the fill's right third, past the tag's edge, is clipped by the tag's panel)."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    w, h = TAG
    gx, gy, gw, gh = TAG_GAUGE
    fx, fy, fw, fh = TAG_GAUGE_FILL
    pillar = HPBAR == 'pillar'
    blk = kv.find(body, 'PlayerStatusHealthBonusImage')
    if blk is not None and pillar:
        # PILLAR's overheal, as on the health card: a level that climbs the gauge (OVER_WIDE) with a bright line on
        # it, over the gauge's sheet (so it stays white), under the plate, which hides all of it outside the gauge
        ox, oy, ow, oh = overheal_box(TAG_GAUGE)
        kv.setmany(blk, zpos=4, image=T + 'ig_tag_overheal', xpos=ox, ypos=oy, wide=ow, tall=oh)
    elif blk is not None:
        kv.setmany(blk, zpos=1, image=T + 'blank', xpos=0, ypos=0, wide=w, tall=h)
    blk = kv.find(body, 'PlayerStatusHealthImageBG')
    if blk is not None:
        kv.setmany(blk, zpos=1, image=T + 'ig_tag_track', **track_box(TAG_GAUGE))
    bld = kv.find(body, 'BuildingStatusHealthImageBG')
    if bld is not None:
        kv.setmany(bld, wide=0, tall=0)
    fill = kv.find(body, 'PlayerStatusHealthImage')
    if fill is not None:
        kv.setmany(fill, zpos=2, xpos=fx, ypos=fy, wide=fw, tall=fh)
        kv.add_block(body, 'RK_HealthMul', timg('RK_HealthMul', gx - SHEET_SPARE, gy, gw + 2 * SHEET_SPARE, gh,
                                                'ig_tag_mul', z=3))
        kv.add_block(body, 'RK_TagPlate', timg('RK_TagPlate', 0, 0, w, h, 'ig_tag_plate', z=tag_plate_z()))
    _health_value(body)
    val = kv.find(body, 'RK_HealthValue')
    if val is not None:  # centred on the glass left of the gauge
        kv.setmany(val, xpos=1, ypos=0, zpos=tag_plate_z() + 1, wide=gx - 1, tall=h, font=font, fgcolor='RK_Text',
                   textAlignment='center', textinsetx=0)
    lvl = kv.find(body, 'PlayerStatusPlayerLevel')
    if lvl is not None:
        kv.setmany(lvl, xpos=0, ypos=0, wide=0, tall=0)


def patch_health_icon(root):
    """HealthIconPanel.res: the panel the game floats over the head of the player you look at (centred on its
    width, its foot over the head), sized to the health tag."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    for name in ('HealthIcon', 'SpectatorGUIHealth'):
        blk = kv.find(body, name)
        if blk is not None:
            kv.setmany(blk, xpos=0, ypos=0, wide=TAG[0], tall=TAG[1])
            if HPBAR == 'pillar':   # the tag's overheal (patch_spec_health)
                kv.set(blk, 'HealthBonusPosAdj', tag_overheal_adj())
            for key in ('xpos_minmode', 'ypos_minmode'):
                kv.remove(blk, key)


def _health_value(body):
    # renamed: the main health digits' flash (HudHealthDyingPulse) finds its label by name; the game fills this one
    # through %Health%, not by name
    for ent in body:
        if ent[0] == 'PlayerStatusHealthValue' and isinstance(ent[1], list):
            ent[0] = 'RK_HealthValue'
            kv.set(ent[1], 'fieldName', 'RK_HealthValue')


def patch_tournament_health(root, font='RK_TidHealth'):
    """A player's box's health (SpectatorTournamentGUIHealth.res; the box: patch_player_boxes): the health tag, smaller:
    the number on a black plate with a gauge right of it, seen through the plate's window. Crimson on both teams: a
    spectator has both on the screen, and the box's own frame is in its team's colour."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    w, h = BOX_TAG
    gx, gy, gw, gh = BOX_GAUGE
    for name, vals in (('PlayerStatusHealthBonusImage', dict(zpos=0, image=T + 'blank', xpos=0, ypos=0, wide=w, tall=h)),
                       ('PlayerStatusHealthImageBG', dict(zpos=1, image=T + 'ig_box_track', **track_box(BOX_GAUGE))),
                       ('BuildingStatusHealthImageBG', dict(wide=0, tall=0)),
                       ('PlayerStatusPlayerLevel', dict(xpos=0, ypos=0, wide=0, tall=0))):
        blk = kv.find(body, name)
        if blk is not None:
            kv.setmany(blk, **vals)
    fill = kv.find(body, 'PlayerStatusHealthImage')
    if fill is not None:   # three gauges wide, the gauge in the middle (see GAUGE_FILL)
        kv.setmany(fill, zpos=2, xpos=gx - gw, ypos=gy, wide=gw * 3, tall=gh)
        kv.add_block(body, 'RK_HealthMul', img('RK_HealthMul', gx - SHEET_SPARE, gy, gw + 2 * SHEET_SPARE, gh,
                                               'ig_box_mul', z=3))
        kv.add_block(body, 'RK_BoxPlate', img('RK_BoxPlate', 0, 0, w, h, 'ig_box_plate', z=4))
    _health_value(body)
    val = kv.find(body, 'RK_HealthValue')
    if val is not None:
        kv.setmany(val, xpos=0, ypos=0, zpos=5, wide=gx, tall=h, font=font, fgcolor='RK_Text', textAlignment='center',
                   textinsetx=0)


# a player's box by its condition: width, then x, y, size of the class picture, x, y of the health, x, y, w of the
# name, x, y, height of the ready mark's square (the stock places, but centred on the health's)
BOXES = {None: (46, (2, 3, 18), (21, 3), (4, 23, 40), (25, 6, 16)),
         'if_mvm': (51, (4, 4, 20), (26, 4), (2, 25, 47), (30, 6, 16)),
         'if_readymode': (51, (4, 4, 20), (26, 4), (2, 25, 47), (30, 6, 16)),
         'if_competitive': (41, (1, 4, 14), (16, 4), (1, 21, 39), (22, 5, 13))}


def patch_player_boxes(root, ready=False):
    """The players' boxes of a tournament spectator and of MvM's death view (spectatortournament.res), and between
    MvM's waves and before a match (hudtournament.res).
    - The game sets them 47, 52 and 42 units apart and the stock ones are 3 wider than that: on glass the strip they
      share came out darker. They end where the next one starts.
    - The health is a plate of its own right of the class picture (patch_tournament_health); it stuck out of the box
      at the top and, in the narrow box, at the right, and both were cut off.
    - A dead player has no number: the seconds to their respawn stand in its place. ready (hudtournament.res): there
      they are a lost player's seconds to come back, and stand in the ready mark's square.
    - A Medic's charge under it, in the HUD's own white instead of the stock green."""
    w, h = BOX_TAG
    for ent in kv.walk(root):
        if ent[0].lower() != 'playerpanels_kv' or not isinstance(ent[1], list):
            continue
        box = ent[1]
        for cond, (wide, pic, tag, name, mark) in BOXES.items():
            own = box if cond is None else kv.find(box, cond)
            if own is None:
                continue
            kv.set(own, 'wide', wide)
            for n, vals in (('classimage', dict(xpos=pic[0], ypos=pic[1], wide=pic[2], tall=pic[2])),
                            ('classimagebg', dict(xpos=pic[0], ypos=pic[1], wide=pic[2], tall=pic[2])),
                            ('HealthIcon', dict(xpos=tag[0], ypos=tag[1], wide=w, tall=h)),
                            ('respawntime', dict(xpos=tag[0], textAlignment='center',
                                                 **(dict(ypos=mark[1], wide=w, tall=mark[2]) if ready else
                                                    dict(ypos=tag[1], wide=BOX_GAUGE[0], tall=h)))),
                            ('chargeamount', dict(xpos=tag[0], ypos=tag[1] + h, wide=w, tall=9, textAlignment='center')),
                            ('ReadyBG', dict(xpos=mark[0])), ('ReadyImage', dict(xpos=mark[0] + 2)),
                            ('playername', dict(xpos=name[0], ypos=name[1], wide=name[2]))):
                blk = kv.find(box, n)
                if blk is None:
                    continue
                if cond is not None:
                    blk = kv.find(blk, cond) or kv.add_block(blk, cond, {})
                kv.setmany(blk, **vals)
        blk = kv.find(box, 'chargeamount')
        if blk is not None:
            kv.set(blk, 'fgcolor', 'RK_Text')


# ------------------------------------------------------------------ top: timer, teammates' slots, CTF scores
SLOT = (18, 20)   # a teammate's slot: the class portrait, and under it a 3-unit health bar on a crimson track
PORTRAIT_H = 14   # the portrait's height in it


def patch_matchstatus(root):
    body = next(e[1] for e in root if isinstance(e[1], list))
    frame = kv.find(body, 'BGFrame')
    if frame is not None:
        # the match's frame is bare: the timer box is the timer's own picture (patch_timepanel)
        kv.remove(frame, 'border')
        kv.setmany(frame, xpos='cs-0.5', ypos=0, wide=59, tall=26, paintborder=0, paintbackground=0)
        kv.remove(body, 'RK_MatchBox')
    timer = kv.find(body, 'ObjectiveStatusTimePanel')
    if timer is not None:
        # outside a match (community servers) the timer sat 24 units down with the stock plate: now it is the same
        # box at the top, between the teammates' slots (its box is drawn by HudObjectiveTimePanel.res). As wide outside a
        # match as in one, since the box and the state plates stand where a panel this wide has its middle (TIMER_MID)
        kv.setmany(timer, xpos='cs-0.5', ypos=0, wide=TIMER_PANEL)
        m = kv.find(timer, 'if_match')
        if m is not None:
            kv.setmany(m, xpos='cs-0.5', ypos=0, wide=TIMER_PANEL)
        timer_deltas(timer, TIMER_PANEL, TIMER_PANEL)
        val = kv.find(timer, 'TimePanelValue')
        if val is not None:
            kv.setmany(val, proportionaltoparent=1, xpos='cs-0.5', ypos=time_y(), wide=TIME_W, tall=18, font='RK_Timer')
            vm = kv.find(val, 'if_match')
            if vm is not None:
                kv.setmany(vm, xpos='cs-0.5', ypos=time_y(), wide=TIME_W, tall=18, font='RK_Timer')
            kv.set(val, 'fgcolor', 'RK_Text')
    status = kv.find(body, 'TeamStatus')
    if status is None:
        return
    # six a side: 40 px slots either side of the box at the top, as far apart as they are from each other. A full 12 a
    # side squeezes them to fit (the game's own rule), as the stock strip does
    gap = 2
    base = CTF_BOX[0] // 2 + gap
    kv.setmany(status, max_size=SLOT[0], **{'6v6_gap': gap, '12v12_gap': 1}, team1_base_x='c-%d' % base,
               team2_base_x='c%d' % base,
               team1_max_expand=133, team2_max_expand=133)
    pp = kv.find(status, 'playerpanels_kv')
    if pp is None:
        return
    kv.setmany(pp, wide=SLOT[0], tall=SLOT[1], ypos=4, **{
        'color_portrait_bg_red': '255 120 104 255', 'color_portrait_bg_blue': '112 164 232 255',
        'color_portrait_bg_red_dead': '255 120 104 90', 'color_portrait_bg_blue_dead': '112 164 232 90',
        'color_bar_health_high': '236 232 232 255', 'color_bar_health_med': '255 186 40 255',
        'color_bar_health_low': '255 52 76 255', 'color_portrait_blend_dead_red': '200 200 200 255',
        'color_portrait_blend_dead_blue': '200 200 200 255'})  # the game's grey portrait of a dead player's class
    kv.remove(pp, 'RK_PortraitFrame')
    kv.add_block(pp, 'RK_SlotBG', img('RK_SlotBG', 0, 0, 'f0', 'f0', 'ig_slot', z=-1, proportionaltoparent=1))
    # the team bar along the slot's top is the panel the game colours per team
    blk = kv.find(pp, 'classimagebg')
    if blk is not None:
        kv.setmany(blk, xpos=0, ypos=0, wide='f0', tall=1, zpos=1, proportionaltoparent=1)
    blk = kv.find(pp, 'classimage')
    if blk is not None:
        kv.setmany(blk, xpos='cs-0.5', ypos=1, wide='o1', tall=PORTRAIT_H, zpos=2, proportionaltoparent=1)
    kv.remove(pp, 'RK_SlotDots')
    kv.add_block(pp, 'RK_SlotDots', img('RK_SlotDots', 0, 1, 'f0', PORTRAIT_H, 'ig_slot_dots', z=3,
                                        proportionaltoparent=1))
    # the overheal is a line of its own over the bar, as on the health card. It had the bar's own place, zpos and white:
    # of two panels with one zpos the game paints the later in the file first, so it lay under the full bar, unseen
    for n, y, h, z in (('healthbar', PORTRAIT_H + 2, 3, 4), ('overhealbar', PORTRAIT_H, 1, 5)):
        blk = kv.find(pp, n)
        if blk is not None:
            kv.setmany(blk, xpos=1, ypos=y, wide='f2', tall=h, zpos=z, proportionaltoparent=1)
    blk = kv.find(pp, 'healthbar')
    if blk is not None:
        kv.set(blk, 'bgcolor_override', '74 16 26 255')   # the health they are missing
    blk = kv.find(pp, 'overhealbar')
    if blk is not None:
        kv.set(blk, 'fgcolor_override', '255 255 255 255')
    # a dead player's slot: the game's grey portrait of their class under a thin veil of static (tex_slot_x), a
    # teammate's respawn seconds in its bottom right corner, clear of the face. The game slid the stock death panel
    # and the seconds 19-21 units down (TeamStatus_PlayerDead), off the bottom of our 20-unit slot, so neither
    # showed; the HUD's own TeamStatus events (build.py ANIMS) keep them on the slot. The game also re-sets
    # DeathPanel's picture to its stock plate on every death, so the veil is SkullPanel and DeathPanel stays empty
    blk = kv.find(pp, 'respawntime')
    if blk is not None:
        kv.setmany(blk, xpos=0, ypos=1, wide='f0', tall=PORTRAIT_H, zpos=6, font='RK_SlotTime', fgcolor='RK_Text',
                   textAlignment='south-east', textinsetx=1, proportionaltoparent=1)
    blk = kv.find(pp, 'DeathPanel')
    if blk is not None:
        kv.setmany(blk, xpos=0, ypos=0, wide=0, tall=0, zpos=5, image=T + 'blank', scaleImage=1,
                   proportionaltoparent=1)
    blk = kv.find(pp, 'SkullPanel')
    if blk is not None:
        kv.setmany(blk, xpos=0, ypos=0, wide='f0', tall='f0', zpos=5, image=T + 'ig_slot_x', scaleImage=1,
                   proportionaltoparent=1)


# the round timer's panel and KOTH's two: wider than the longest state line (WAITING FOR PLAYERS), and of the widths near
# this one the one that rounds best: on the usual screens KOTH's lit frame stands evenly round its box
TIMER_PANEL = 158
# What the timer's own file draws is centred in that width by number, not in the panel ('cs-0.5'). The game reads that
# file before it gives the panel its size, and often only once: at its start the panel is still a new one's 64 pixels
# wide, and as the game goes from its one layout to the other (tf_use_match_hud) the panel has the old one's width. The
# box and the state plates stayed centred in that, beside the time
TIMER_MID = f'{TIMER_PANEL // 2}-s0.5'
# KOTH's two outside a match, in a panel 200 wide: their middles as far left of its middle as right of it
KOTH_X = {'BlueTimer': 55 - TIMER_PANEL // 2, 'RedTimer': 145 - TIMER_PANEL // 2}
PANEL_UP = 60      # how far a timer's panel goes up to leave what its own file draws off the screen (panel_up)
TIMER_Y = u(26) - 9


def time_y():
    """The time's label: over the box's caption, on GLASS, whose box has none (tex_timer), in its middle."""
    return TIMER_Y + (card_alpha() < 255)


TIMER_LABELS = ('WaitingForPlayers', 'Overtime', 'SuddenDeath', 'Setup', 'ServerTimeLimit')
ROW_Y, ROW_H = TIMER[1] + 1, 12   # the row right under the timer box: its state (OVERTIME, SETUP...)
STATE_W = 80                      # the state's plate


def timer_deltas(panel, wide, wide_match, cx=0):
    """The time a capture adds ("+3:00"). The game writes it on the timer's panel itself, under every picture on it, so
    from the stock spot it ran behind the box: through a GLASS one it stood between the digits. It starts under the box
    and goes down, in the account's white and red. cx: how far right of the panel's middle, in a match."""
    for blk, x in ((panel, wide / 2), (kv.find(panel, 'if_match'), wide_match / 2 + cx)):
        if blk is not None:
            kv.setmany(blk, delta_item_x=round(x - 11), delta_item_start_y=TIMER[1] + 1, delta_item_end_y=TIMER[1] + 14,
                       PositiveColor='236 232 232 255', NegativeColor='255 52 76 255', delta_item_font='RK_TimeAdd')


def patch_timepanel(root):
    """The round timer's own file, shared by the main timer and KOTH's two. The game paints the stock plate with
    a team-coloured picture of its choosing, so that plate (and its progress ring) goes and the box is an image of
    ours, in a match too (in a match KOTH's two timers share one spot, so their boxes are one). Waiting for players,
    setup, overtime, sudden death and the server's time limit go on a plate of ours right under the box (the game shows
    each label's plate with it)."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    for n in ('TimePanelBG', 'TimePanelProgressBar'):
        blk = kv.find(body, n)
        if blk is not None:
            kv.setmany(blk, wide=0, tall=0)
    kv.add_block(body, 'RK_TimerBG', timg('RK_TimerBG', TIMER_MID, 0, TIMER[0], TIMER[1], 'ig_timer', z=1))
    for name in TIMER_LABELS:
        label = kv.find(body, name + 'Label')
        # the server's time left (tf_hud_show_servertimelimit) stays through overtime and sudden death: behind them, on
        # GLASS under them
        z = 6 if name == 'ServerTimeLimit' else 8
        row = ROW_Y + ROW_H + 1 if name == 'ServerTimeLimit' and card_alpha() < 255 else ROW_Y
        if label is not None:
            kv.setmany(label, xpos=TIMER_MID, ypos=row, wide=STATE_W, tall=ROW_H, zpos=z + 1,
                       font='RK_StripLabel', allcaps=1, textAlignment='center', fgcolor='RK_Text')
            m = kv.find(label, 'if_match')
            if m is not None:
                kv.setmany(m, xpos=TIMER_MID, ypos=row, wide=STATE_W, font='RK_StripLabel')
        plate = kv.find(body, name + ('LabelBG' if name == 'ServerTimeLimit' else 'BG'))
        if plate is not None:
            kv.setmany(plate, xpos=TIMER_MID, ypos=row, wide=STATE_W, tall=ROW_H, zpos=z,
                       image=T + 'ig_timer_state', teambg_1=T + 'ig_timer_state', teambg_2=T + 'ig_timer_state',
                       teambg_3=T + 'b/ig_timer_state', scaleImage=1)
            m = kv.find(plate, 'if_match')
            if m is not None:
                kv.setmany(m, xpos=TIMER_MID, ypos=row, wide=STATE_W, tall=ROW_H)


def patch_passtime(root):
    """PASS Time: the ball's track runs across the screen's foot, 380 units wide, over everything: its ends lay on the
    cards' inner ends in CLOSE (on 4:3 in every layout) and the ball on the middle's card (ÜberCharge, stickies). As
    wide as the room between the cards now, and under the middle's (passtime_track). The events' texts ("... STOLE THE
    BALL") stand straight over the scene: outlined, the title whole (it was taller than its label); in MINMODE over the
    crosshair, the numbers are where the stock has them."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    passtime_track(body)
    title = kv.find(body, 'EventTitleLabel')
    kv.setmany(title, font='RK_EventBig', ypos='c94', fgcolor_override='236 232 232 255')
    if not CORNERS:
        kv.set(title, 'ypos_minmode', 'c-70')
    for n in ('EventBonusLabel', 'EventDetailLabel'):
        kv.setmany(kv.find(body, n), font='RK_Event')


def card_room():
    """From the screen's middle to the inner end of the nearer card, units."""
    return (SCREEN_W or 853) / 2 - CORNER_EDGE - CARD[2] if CORNERS else INNER


def passtime_track(body, less=0):
    """The track and what runs on it, in the room between the cards; less: by how much a LARGE card narrows it on its
    side (cardsize.apply)."""
    room = card_room() - less
    k = min(190, room - 4) / 190
    ball = max(20, min(34, round(42 * k)))
    y = CENTRE_LINE + UBER_CARD[1] // 2 + 1 + ball // 2             # the middle of the track
    half, tall = round(190 * k), 2 * round(24 * k)
    kv.setmany(kv.find(body, 'ProgressLevelBar'), xpos='c-%d' % half, ypos=y - tall // 2, wide=2 * half, tall=tall)
    for n, side in (('BlueProgressEnd', 'c-%d'), ('RedProgressEnd', 'c%d')):
        kv.setmany(kv.find(body, n), xpos=side % round(152 * k), ypos=y)
    for name, blk in [(e[0], e[1]) for e in kv.walk(body) if isinstance(e[1], list)]:
        size = ball if name in ('ProgressBallIcon', 'ProgressSelfPlayerIcon') else \
            round(17 * k) if name.startswith(('GoalBlue', 'GoalRed')) else \
            max(9, round(12 * k)) if name.startswith('playericon') else None
        if size:
            kv.setmany(blk, wide=size, tall=size)
    # the carrier's name under the ball: the place is an offset from the foot of the track's picture (pinned to it)
    kv.setmany(kv.find(body, 'ProgressBallCarrierName'), ypos=ball // 2 - 3 - tall // 2)


PD_COUNT = (64, 24)   # Player Destruction's countdown, units


def patch_player_destruction(root):
    """Player Destruction: the countdown (to the next zone, the saucer...) stood right behind our centre cards, which
    covered its number (the stock has ÜberCharge and stickies at the screen's right), and what you carry in the screen's
    corner, under the health card of WIDE and CORNERS. The first under the timer now, on a plate of its own, the second in
    the middle of the score panel, between what the two teams carry."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    w, h = PD_COUNT
    box = kv.find(body, 'CountdownContainer')
    kv.setmany(box, xpos='cs-0.5', ypos=ROW_Y + ROW_H + 2, wide=w, tall=h)
    # Powerhouse's event builds its own countdown on this file: only keys it sets again itself (no teambg_1, the shadow stays)
    kv.setmany(kv.find(box, 'Background'), xpos=0, ypos=0, wide=w, tall=h, image=T + 'ig_countdown',
               teambg_2=T + 'ig_countdown', teambg_3=T + 'b/ig_countdown')
    kv.setmany(kv.find(box, 'CountdownImage'), xpos=6, ypos=2, wide=20, tall=20)
    for n, off in (('CountdownLabelTime', 0), ('CountdownLabelTimeTimeShadow', 1)):
        kv.setmany(kv.find(box, n), xpos=26 + off, ypos=2 + off, wide=34, tall=20, font='RK_Timer')
    own = kv.find(body, 'CarriedContainer')
    back = kv.find(own, 'WhiteBG')
    x, y, wide = (int(kv.get(back, k)) for k in ('xpos', 'ypos', 'wide'))
    kv.setmany(own, xpos='c-%d' % (x + wide // 2), ypos=413 - y)
    destruction_row(body)


def destruction_row(body, less=0):
    """What each team carries (a picture and a number, at either end of the score panel's top) and the scores under it,
    drawn in where a card would cover them: a LARGE one in CLOSE, both CORNERS on 4:3. less: see passtime_track."""
    room = card_room() - less
    panel = kv.find(body, 'ScoreContainer')
    bars = kv.find(panel, 'ProgressBarContainer')
    by = round(min(51, max(0, 138 - room)))
    for n, blue, red in (('FlagImage%s', 15, 271), ('Escrow%s', 40, 235), ('Escrow%sShadow', 41, 236)):
        kv.set(kv.find(bars, n % 'Blue'), 'xpos', blue + by)
        kv.set(kv.find(bars, n % 'Red'), 'xpos', red - by)
    if SPREAD_MODE == 'cornersplus':      # its cards stand beside the scores too, the others end over them
        by = round(max(0, 120 - room))
        kv.set(kv.find(panel, 'BlueScoreValueContainer'), 'xpos', 80 + by)
        kv.set(kv.find(panel, 'RedScoreValueContainer'), 'xpos', 'r%d' % (140 + by))


def patch_stopwatch(root):
    """The stopwatch (payload and attack / defend in tournament mode): the time to beat is one more panel of the round
    timer's file, so the timer's box with its ROUND TIME and the state plates came with it, across the time (panel_up).
    The line about who has to beat it had a stock picture and lay half on the card: a card of its own under it."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    panel = kv.find(body, 'ObjectiveStatusTimePanel')
    panel_up(panel, kv.find(panel, 'TimePanelValue'))
    comp = kv.find(panel, 'if_comp')       # the layout with the match HUD has the panel at another height
    if comp is not None:
        kv.set(comp, 'ypos', int(kv.get(comp, 'ypos')) - PANEL_UP)
    for n, y, h in (('HudStopWatchDescriptionBG', 37, 13), ('StopWatchDescriptionLabel', 37, 13)):
        blk = kv.find(body, n)
        if blk is None:
            kv.missing(n)
            continue
        kv.setmany(blk, ypos=y, tall=h)
        m = kv.find(blk, 'if_comp')        # the layout with the match HUD: 15 lower
        if m is not None:
            kv.set(m, 'ypos', y + 15)
        if n.endswith('BG'):
            kv.setmany(blk, image=T + 'panel_thin', src_corner_width=23, src_corner_height=23, draw_corner_width=4,
                       draw_corner_height=4)


def patch_roundcounter(root):
    """The round counter's plate (comp_round_timer: a blue and red trapezoid with a tan rim) sat over the timer
    box at the top; the box is ours (RK_TimerBG, or the match status' frame), so the plate goes. The rounds to win
    and the wins, stock's dots and lamps over the plate, stood on the time's digits: they are bars along the box's top
    edge, BLU's left of the middle and RED's right of it, lit in the team's colour once won."""
    body = root[0][1] if root and isinstance(root[0][1], list) else root
    blk = kv.find(body, 'Background')
    if blk is not None:
        kv.setmany(blk, visible=0, wide=0, tall=0, image=T + 'blank')
    blk = kv.find(body, 'RoundCounter')
    if blk is None:
        return
    # up to five a side (the game's own limit) between the middle and the box's corner
    kv.setmany(blk, ypos=0, indicator_start_offset=1, indicator_max_wide=TIMER[0] // 2 - 1)
    for name, image in (('RoundIndicatorPanel_kv', 'ig_round_off'), ('RoundWinPanelRed_kv', 'ig_round_red'),
                        ('RoundWinPanelBlue_kv', 'ig_round_blue')):
        mark = kv.find(blk, name)
        if mark is not None:
            kv.setmany(mark, ypos=1, wide=ROUND_WIN[0], tall=ROUND_WIN[1], image=T + image, scaleimage=1)


# where the game puts ActiveTimerBG for the team whose timer runs (HudLayout): round its box, in the middle of its panel
KOTH_LIT_X = {'blue': KOTH_X['BlueTimer'] + TIMER_PANEL // 2 - TIMER_LIT[0] // 2,
              'red': KOTH_X['RedTimer'] + TIMER_PANEL // 2 - TIMER_LIT[0] // 2}


def panel_up(blk, value):
    """A timer that shows its time and nothing else: its own file (patch_timepanel) draws the box and the state plates in
    the first 40 units of every timer's panel. Hiding them in the block of the panel that holds it did not last: in KOTH
    the game loads the timer's own file again by itself (as KOTH starts, at overtime...), and they were back. So the
    panel goes up, off its parent, with them, and the time (value) as far down again."""
    kv.set(blk, 'ypos', int(kv.get(blk, 'ypos', 0)) - PANEL_UP)
    for k in ('delta_item_start_y', 'delta_item_end_y'):
        if kv.get(blk, k) is not None:
            kv.set(blk, k, int(kv.get(blk, k)) + PANEL_UP)
    if value is not None:
        kv.set(value, 'ypos', int(kv.get(value, 'ypos')) + PANEL_UP)


def patch_koth_timers(root):
    """KOTH's two timers outside a match: the same box (from the timer file), the time in each team's colour since
    the box no longer carries it."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    for name, color in (('BlueTimer', '112 164 232 255'), ('RedTimer', '255 120 104 255')):
        blk = kv.find(body, name)
        if blk is None:
            continue
        kv.setmany(blk, xpos=KOTH_X[name], ypos=0, wide=TIMER_PANEL)
        timer_deltas(blk, TIMER_PANEL, TIMER_PANEL, -15 if name == 'BlueTimer' else 15)
        val = kv.find(blk, 'TimePanelValue')
        if val is not None:
            # alpha: in a match the running time is bright and the other dim (build.py, ActiveTimerHighlight); the file
            # gives it back when the HUD changes to its layout outside a match, which has the lit frame instead
            kv.setmany(val, proportionaltoparent=1, xpos='cs-0.5', ypos=time_y(), wide=TIME_W, tall=18,
                       font='RK_Timer', fgcolor=color, alpha=255)
            # in a match (casual) both timers share one box at the top: its blue half and its red half, each time
            # above the box's ROUND TIME line (the stock spot put them on it, one over the other)
            m = kv.find(val, 'if_match')
            if m is None:
                m = kv.add_block(val, 'if_match', {})
            half = 28        # wider than half the box: a label too narrow for a long time (10:00) cuts it off with dots
            kv.setmany(m, xpos=(TIMER_PANEL // 2 - 1 - half) if name == 'BlueTimer' else TIMER_PANEL // 2 + 1,
                       ypos=time_y(), wide=half, tall=18, font='RK_TimerHalf',
                       textAlignment='east' if name == 'BlueTimer' else 'west')
            for k in ('xpos_minmode', 'wide_minmode', 'font_minmode', 'font_lodef', 'ypos_minmode'):
                kv.remove(m, k)
        match = kv.find(blk, 'if_match')
        if name == 'RedTimer' and match is not None:
            # in a match both timers share the spot: one box (the blue one's) is enough, and the red time goes over it. At
            # the stock file's equal zpos the game paints the later of the two first, and the box hid the red time
            kv.set(blk, 'zpos', 3)
            panel_up(match, kv.path(blk, 'TimePanelValue', 'if_match'))
    lit = kv.find(body, 'ActiveTimerBG')
    if lit is not None:   # stock's yellow plate stuck out under our box
        kv.setmany(lit, ypos=0, wide=TIMER_LIT[0], tall=TIMER_LIT[1], image=T + 'ig_timer_lit', scaleImage=1)


def patch_flag_scores(body):
    """CTF: all of it in one box at the top: a team's captures at each end, PLAYING TO and the capture limit between them.
    A round timer (2Fort, Turbine... with a time limit) has its own box there, which the game draws over the flag panel
    (the match status holds the match-start doors, which have to cover the whole HUD): it comes over the middle of this
    one and leaves the captures in sight on either side of the time. The game shows the number and PlayingToBG only when
    there is a capture limit: the box under them says there is none. Only where the game shows the captures: not in Mann
    vs. Machine, Special Delivery..."""
    box = timg('RK_FlagBox', 'cs-0.5', 0, CTF_BOX[0], CTF_BOX[1], 'ig_ctf_box', z=0, proportionaltoparent=1)
    for cond in ('if_hybrid', 'if_mvm', 'if_specialdelivery', 'if_no_flags'):
        box[cond] = [['visible', '0', None]]
    kv.remove(body, 'RK_FlagBox')
    kv.add_block(body, 'RK_FlagBox', box)
    goal, plate = kv.find(body, 'PlayingTo'), kv.find(body, 'PlayingToBG')
    kv.setmany(goal, xpos='cs-0.5', ypos=TIMER_Y, wide=TIMER[0], tall=18, zpos=5, proportionaltoparent=1,
               labelText='%rounds%', font='RK_Timer', textAlignment='center', fgcolor='RK_Text')
    if card_alpha() < 255:          # after its caption at the box's foot (tex_ctf_glass)
        x, y, w, h = CTF_LIMIT
        kv.setmany(goal, xpos='c%d' % x, ypos=y, wide=w, tall=h, font='RK_Limit', textAlignment='west')
    kv.setmany(plate, xpos='cs-0.5', ypos=0, wide=CTF_BOX[0], tall=CTF_BOX[1], zpos=1, proportionaltoparent=1,
               **team_keys('ig_ctf_goal'))
    for blk in (goal, plate):       # with no flag in play the game shows these two all the same, on their own
        kv.setmany(kv.find(blk, 'if_no_flags'), wide=0, tall=0)
    pad = 4   # past the cell either side: three figures (community servers without a capture limit) still fit
    for n, x in (('BlueScore', -CTF_BOX[0] // 2), ('RedScore', CTF_BOX[0] // 2 - CTF_CELL)):
        blk = kv.find(body, n)
        if blk is not None:
            kv.setmany(blk, xpos='c%d' % (x - pad), ypos=time_y(), wide=CTF_CELL + 2 * pad, tall=18, font='RK_Captures',
                       fgcolor='RK_Text', textAlignment='center', zpos=5)
        sh = kv.find(body, n + 'Shadow')
        if sh is not None:
            kv.setmany(sh, xpos=0, ypos=0, wide=0, tall=0, visible=0)


# ------------------------------------------------------------------ hudlayout
FEED_RIGHT = u(1920 - 1890)


def glass_key(solid):
    """An alpha that goes into a file as a key, not into a picture (linear_alpha): `solid`, or on PANELS: GLASS what the
    panels' pictures end up with. With the panels' own number there (picks.GLASS_A) far more of the scene came through
    than through the panels: the game paints such a colour as it is written."""
    a = _picks.panel_a(solid)
    return a if a == solid else linear_alpha(Image.new('RGBA', (1, 1), (*PANEL, a))).getpixel((0, 0))[3]


def patch_hudlayout(body):
    # The match status keeps the game's zpos (3): it holds the match-start and match-end doors, which have to cover
    # the whole HUD; everything of ours below it draws at 2 or under (the win panel is 4)
    # the disguise card (30 down in its panel, 32 tall) just over the health card: in CORNERS+, and on a narrow screen (at
    # the screen's foot it lay on the payload track's end, or left no room for what is under the card)
    dis = kv.find(body, 'DisguiseStatus')
    if dis is not None and (SPREAD_MODE == 'cornersplus' or narrow()):
        # MINMODE, CORNERS+: over the lowered plates, and over their status icons and the microphone (26 over them)
        kv.setmany(dis, ypos=CARD[1] + HEALTH_DY - 4 - 32 - 30,
                   ypos_minmode=minmode.MM_Y - 26 - 4 - 32 - 30 if minmode.LOW else minmode.STREAK_Y + 12 - 30)
    queue = kv.find(body, 'QueueHUDStatus')     # extras.queue_status: its own file says the same
    if queue is not None:
        kv.set(queue, 'alpha', 255)
    # the stopwatch's card (125 wide, under the left team's slots) clear of the timer's state plate (OVERTIME, SETUP)
    kv.set(kv.find(body, 'HudStopWatch'), 'xpos', 'c-%d' % (STATE_W // 2 + 2 + 125))
    koth = kv.find(body, 'HudKothTimeStatus')
    if koth is not None:
        kv.setmany(koth, blue_active_xpos=KOTH_LIT_X['blue'], red_active_xpos=KOTH_LIT_X['red'])
    x, y, w, h = ammo_box()
    ammo = kv.find(body, 'HudWeaponAmmo')
    kv.setmany(ammo, xpos=x, ypos=y, wide=w, tall=h)
    ax, ay, _, _ = ammo_box(True)
    for key, v in (('xpos_minmode', ax), ('ypos_minmode', ay)):
        kv.set(ammo, key, v)
    cx, cy = center_box()
    acx, acy = center_box(True)
    blk = kv.find(body, 'HudMedicCharge')
    if blk is not None:   # 0.9: the Über card, centred under the crosshair, on the cards' line
        uw, uh = UBER_CARD
        # under what a map or a mode writes there (the stock has the card at the screen's right): VS Saxton Hale's damage
        # stands in its middle, between the label and the percent
        kv.setmany(blk, xpos=f'c-{uw // 2}', ypos=CENTRE_LINE - uh // 2, wide=uw, tall=uh, zpos=-1)
        kv.set(blk, 'xpos_minmode', f'c-{uw // 2}')
        kv.set(blk, 'ypos_minmode', CENTER[1] + STRIP[3] - uh)
    for n in ('HudDemomanPipes',):
        blk = kv.find(body, n)
        if blk is None:
            continue
        # under the win panel (zpos 4): the strip sits where its list of top players goes at the round's end
        kv.setmany(blk, xpos=cx, ypos=cy, wide=STRIP[2], tall=STRIP[3], zpos=2)
        kv.set(blk, 'xpos_minmode', acx)
        kv.set(blk, 'ypos_minmode', acy)
    # the engineer's metal: the first item meter row over the ammo card (patch_account)
    blk = kv.find(body, 'CHudAccountPanel')
    if blk is not None:
        sx, sy, sw, sh = strip_box(0)
        kv.setmany(blk, xpos=left_by(sx, account_left()), ypos=sy - ACCOUNT_RISE, wide=sw + ACCOUNT_SIDE,
                   tall=sh + ACCOUNT_RISE, zpos=2)
        asx, asy, _, _ = strip_box(0, True)
        kv.set(blk, 'xpos_minmode', left_by(asx, account_left()))
        kv.set(blk, 'ypos_minmode', asy - ACCOUNT_RISE)
    # sticky launcher / bow / flame-rocket charge-up: a segmented bar right under the centre strip, as long as it
    # (patch_charge lays the bar out in its panel)
    for n in ('HudDemomanCharge', 'HudBowCharge', 'HudFlameRocketCharge'):
        blk = kv.find(body, n)
        if blk is not None:
            kv.setmany(blk, zpos=2, xpos=cx, ypos=cy + STRIP[3] + 2, wide=STRIP[2], tall=CHARGE_H)
            kv.set(blk, 'xpos_minmode', acx)
            kv.set(blk, 'ypos_minmode', acy + STRIP[3] + 2)
            for key in ('wide_minmode', 'tall_minmode'):
                kv.remove(blk, key)
    meter = kv.find(body, 'HudItemEffectMeter')
    if meter is not None:
        sx, sy, sw, sh = strip_box()
        kv.setmany(meter, xpos=sx, ypos=sy, wide=sw, tall=sh)
    for n, ty in (('CMainTargetID', TID_Y), ('CSpectatorTargetID', TID_Y - 40), ('CSecondaryTargetID', TID_Y + TID_H + 3)):
        blk = kv.find(body, n)
        if blk is not None:
            kv.setmany(blk, ypos=ty, tall=TID_H)
            for key in ('tall_minmode', 'ypos_minmode'):
                kv.remove(blk, key)
            for sub in blk:
                if isinstance(sub[1], list):
                    kv.remove(sub[1], 'ypos')
    # kill feed: right edge 30 px in, from 72 px down, slim rows close together with square ends, in a hard
    # condensed face. The game paints each row as one flat colour from these keys (no pictures, no team of its own),
    # so the look is in the colours: cold ink rows, the names in neon team colours, and your own rows lit up like a
    # selected line, near white with dark lettering. The game draws the weapon icons of your rows dark (its inverted
    # set, made for its light rows), which a dark row hid; and a white row is no team's colour, so it reads the same
    # on RED and BLU. The game blends in linear light, so the ink needs a high alpha to look as dark as designed
    dn = kv.find(body, 'HudDeathNotice')
    kv.setmany(dn, xpos='r%d' % (630 + FEED_RIGHT), ypos=u(72), wide=630, tall=300, MaxDeathNotices=5,
               IconScale='0.35', LineHeight=13, LineSpacing=2, CornerRadius=0, RightJustify=1,
               TextFont='RK_Feed', TeamBlue='58 146 255 255', TeamRed='255 64 86 255',
               IconColor='236 232 232 255', LocalPlayerColor='16 14 20 255',
               BaseBackgroundColor='10 10 15 %d' % glass_key(232),
               LocalBackgroundColor='236 234 242 %d' % glass_key(242))
    # chat: the preview's first line starts 60 px in, the newest one ends 769 px down
    chat = kv.find(body, 'HudChat')
    if chat is not None:
        kv.setmany(chat, xpos=CHAT[0], ypos=CHAT[1], wide=CHAT[2], tall=CHAT[3])
    for n in ('HudVoiceSelfStatus',):
        blk = kv.find(body, n)
        if blk is not None:
            kv.setmany(blk, xpos=centred(CARD[0] + CARD[2] + 4), ypos=CARD[1] + 22 + HEALTH_DY)
            kv.set(blk, 'xpos_minmode', CARD[0] + CARD[2] + 4)
            kv.set(blk, 'ypos_minmode', CARD[1] + 22)
    # what the game keeps for its own bottom corners, clear of the cards by the centre:
    # who is speaking (rows stacking up from the panel's foot): over the ammo card and its strips
    blk = kv.find(body, 'HudVoiceStatus')
    if blk is not None:
        kv.set(blk, 'tall', VOICE_FOOT)
    # the health a hit gives you: rising from the health card, in MINMODE beside its plate (patch_health_account)
    blk = kv.find(body, 'CHealthAccountPanel')
    if blk is not None:
        kv.setmany(blk, xpos=centred(CARD[0] + 90), ypos=CARD[1] + HEALTH_DY - HEAL_RISE, wide=116, tall=HEAL_RISE, zpos=3,
                   xpos_minmode=minmode.hx(minmode.PLATE[0] + 4), ypos_minmode=minmode.MM_Y - HEAL_RISE // 4)
    # the Halloween spell (its x: patch_spell)
    blk = kv.find(body, 'HudSpellMenu')
    if blk is not None:
        (_, y), (_, my) = spell_place()
        kv.setmany(blk, ypos=y, ypos_minmode=my)
    # the control points a little lower: room for the capture ring under the centre cards (cardsize.cp_ring)
    blk = kv.find(body, 'HudControlPointIcons')
    if blk is not None:
        kv.set(blk, 'separator_height', CP_GAP)
    blk = kv.find(body, 'HudArenaCapPointCountdown')        # arena: the seconds until the point opens, on its icon's middle
    if blk is not None:
        kv.set(blk, 'ypos', round(480 - CP_GAP - CP_ICON / 2 - int(kv.get(blk, 'tall')) / 2))
    # the end of a round: the page's foot under those icons' (they stuck out of it) and its heads off the crosshair;
    # arena's in the same column and over the cards as the win panel is (its zpos; screens.arena_winpanel)
    blk = kv.find(body, 'WinPanel')
    if blk is not None:
        kv.set(blk, 'ypos', 223)
    blk = kv.find(body, 'ArenaWinPanel')
    if blk is not None:
        kv.setmany(blk, xpos='c-150', ypos=263, wide=300, tall=217, zpos=4)
    blk = kv.find(body, 'PVEWinPanel')      # a lost MvM wave: the stickies' and the meters' cards lay on its credits
    if blk is not None:
        kv.set(blk, 'zpos', 4)
    blk = kv.find(body, 'HudArenaClassLayout')               # MINMODE: over its plates (extras.arena_classes)
    if blk is not None:
        kv.setmany(blk, ypos=155, ypos_minmode=105)
    # MvM's credits (their chip 14 in, 71 down in the panel): beside the disguise card, which lay on them. Where that
    # stands over the health card, beside a dead player's tip. MINMODE: under a lost wave's page, which is longer there
    blk = kv.find(body, 'CurrencyStatusPanel')
    if blk is not None:
        x = mx = PAST_TIP if narrow() else PAST_DISGUISE
        if SPREAD_MODE == 'cornersplus':      # past the microphone by the card
            x = PAST_DISGUISE + 16
        if minmode.LOW:
            mx = PAST_DISGUISE
        kv.setmany(blk, xpos=x - 14, xpos_minmode=mx - 14, ypos_minmode='r92')
    # captions and notices: between the target IDs and the centre cards; the notices lay on the patient's name
    blk = kv.find(body, 'HudCloseCaption')
    if blk is not None:
        kv.setmany(blk, xpos='c-122', ypos=215, wide=244, tall=136, ypos_minmode=182)
    blk = kv.find(body, 'NotificationPanel')
    if blk is not None:
        kv.setmany(blk, ypos=TID_Y + 2 * (TID_H + 3) - 3, ypos_minmode=364, tall=140)      # its longest cards: 140


VOICE_FOOT = 296             # over the highest item meter strip (METER_ROW), and over minmode's plates
HEAL_RISE = 48
PAST_DISGUISE = 222          # right of a Spy's disguise card (10 to 220), wherever the screen ends
PAST_TIP = 166               # right of the tip while dead (15 to 160)


def narrow():
    """16:10, 4:3, 5:4 (known screens only): right of the disguise card there is the objective already, so there the
    disguise card stands over the health card."""
    return SCREEN_W is not None and SCREEN_W < 790


def spell_place():
    """Where the Halloween spell stands, and in MINMODE: under the health card, beside the disguise card if that is there
    too; in CORNERS+ over the two of them."""
    foot = CARD[1] + CARD[3] + 2
    card, plate = ((centred(CARD[0]), foot), (minmode.hx(0), foot)) if narrow() else ((PAST_DISGUISE, foot),) * 2
    if SPREAD_MODE == 'cornersplus':
        card = centred(CARD[0]), CARD[1] + HEALTH_DY - 36 - 46
    if minmode.LOW:
        plate = PAST_DISGUISE, minmode.MM_Y
    return card, plate


def left_by(x, n):
    """The place x ('c-205', 'r136', 222) n units to the left."""
    if isinstance(x, int):
        return x - n
    return 'r%d' % (int(x[1:]) + n) if x[0] == 'r' else 'c%d' % (int(x[1:]) - n)


def patch_health_account(root):
    """+50 on a hit: the stock's bright green number rose at the left of the screen, where TF2 has its health cross."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    kv.setmany(kv.find(body, 'CHealthAccountPanel'), delta_item_x=0, delta_item_start_y=HEAL_RISE - 20, delta_item_end_y=2,
               PositiveColor='0 214 255 255', NegativeColor='255 52 76 255', delta_item_font='RK_FloatNum')


def patch_spell(root):
    """The Halloween spell in hand: the game's book, a fifth smaller, by the health card (patch_hudlayout), without the
    stock ammo box behind it."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    own = kv.find(body, 'HudSpellMenu')
    (x, _), (mx, _) = spell_place()
    for blk in (own, kv.find(own, 'if_killstreak_visible')):      # (the streak is on the health card)
        kv.setmany(blk, xpos=x, xpos_minmode=mx)
    kv.setmany(kv.find(body, 'ItemEffectMeterBG'), visible=0, wide=0, tall=0)
    kv.setmany(kv.find(body, 'Spellbook'), xpos=0, ypos=0, wide=51, tall=45)
    kv.setmany(kv.find(body, 'SpellIcon'), xpos=5, ypos=12, wide=19, tall=19)
    for n, d in (('CountTextShadow', 1), ('CountText', 0)):
        kv.setmany(kv.find(body, n), xpos=28 + d, ypos=13 + d, wide=18, tall=16, font='RK_FloatNum')
    kv.setmany(kv.find(body, 'ActionText'), xpos=4, ypos=36, wide=90, tall=9, font='RK_Hint')


CHAT = (17, 200, 300, 112)   # ends 48 units above the health card, and above minmode's health plate (it ran onto it)
CHAT_HEAD = 13               # the open chat's header strip (the filters button across its top)
CHAT_PAD = 3                 # the gap around the well: the chat's own (open-only) background showing
CHAT_WELL_H = 72             # the history well's height


def patch_chat(root):
    """The open chat: the chat reads its own scheme, resource/chatscheme.res (build.build_chatscheme): its fonts
    (Tektur), the typing line's dark field, the red scroll bar and the history well's frame come from there. Here:
    its background, painted only while it is open, is a light ink glass, the history well sits inset in it with the
    HUD's frame (crimson corner brackets; the game paints that border only while the chat is open),
    the filters button is a crimson header strip across the top (//  COMMS  //  FILTERS), hot red on hover. No border
    on the chat itself or on the typing line: those are drawn while the chat is closed too."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    kv.setmany(kv.find(body, 'HudChat'), xpos=CHAT[0], ypos=CHAT[1], wide=CHAT[2], tall=CHAT[3])
    kv.setmany(kv.find(body, 'HudChat'), PaintBackgroundType=0, bgcolor_override='8 8 10 150', paintborder=0)
    hist = kv.find(body, 'HudChatHistory')
    if hist is not None:
        kv.setmany(hist, xpos=CHAT_PAD, ypos=CHAT_HEAD + CHAT_PAD, wide=CHAT[2] - 2 * CHAT_PAD, tall=CHAT_WELL_H,
                   bgcolor_override='0 0 0 110', fgcolor_override='236 232 232 255', font='RK_Chat',
                   border='RK_ChatWell')
    line = kv.find(body, 'ChatInputLine')
    if line is not None:
        kv.setmany(line, bgcolor_override='0 0 0 0', fgcolor_override='236 232 232 255')
    btn = kv.find(body, 'ChatFiltersButton')
    if btn is not None:
        # a plain vgui button: the border_* keys of the HUD's own buttons do nothing on it (it drew the stock white
        # outline), so the strip is its flat fill; one label, so COMMS and FILTERS share it
        kv.setmany(btn, xpos=0, ypos=0, wide=CHAT[2], tall=CHAT_HEAD, autoResize=0, textAlignment='west',
                   labelText='//  COMMS  //  FILTERS', textinsetx=6, paintbackground=1, paintborder=0,
                   defaultBgColor_override='150 16 32 235', armedBgColor_override='224 26 46 255',
                   depressedBgColor_override='255 52 76 255', defaultFgColor_override='236 232 232 255',
                   armedFgColor_override='255 255 255 255', depressedFgColor_override='7 7 9 255')


# the chat's filter checklist (FILTERS on the chat's header): the stock file (hl2's, not in tf2_misc), kept here
CHAT_FILTERS_STOCK = r'''"Resource/UI/ChatFilters.res"
{
	"HudChatFilterPanel"
	{
		"ControlName"		"EditablePanel"
		"fieldName"		"HudChatFilterPanel"
		"xpos"			"335"
		"ypos"			"275"
		"zpos"			"0"
		"wide"			"130"
		"tall"			"70"
		"visible"		"0"
		"enabled"		"1"
	}

	"joinleave_button"
	{
		"ControlName"		"CheckButton"
		"fieldName"		"joinleave_button"
		"xpos"			"10"
		"ypos"			"5"
		"wide"			"150"
		"tall"			"10"
		"autoResize"		"1"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"tabPosition"		"0"
		"labelText"		"#filter_joinleave"
		"textAlignment"		"west"
		"dulltext"		"0"
		"brighttext"		"0"
		"Default"		"0"		
	}
	"namechange_button"
	{
		"ControlName"		"CheckButton"
		"fieldName"		"namechange_button"
		"xpos"			"10"
		"ypos"			"15"
		"wide"			"150"
		"tall"			"10"
		"autoResize"		"1"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"tabPosition"		"0"
		"labelText"		"#filter_namechange"
		"textAlignment"		"west"
		"dulltext"		"0"
		"brighttext"		"0"
		"Default"		"0"		
	}
	"publicchat_button"
	{
		"ControlName"		"CheckButton"
		"fieldName"		"publicchat_button"
		"xpos"			"10"
		"ypos"			"25"
		"wide"			"150"
		"tall"			"10"
		"autoResize"		"1"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"tabPosition"		"0"
		"labelText"		"#filter_publicchat"
		"textAlignment"		"west"
		"dulltext"		"0"
		"brighttext"		"0"
		"Default"		"0"		
	}
	"servermsg_button"
	{
		"ControlName"		"CheckButton"
		"fieldName"		"servermsg_button"
		"xpos"			"10"
		"ypos"			"35"
		"wide"			"150"
		"tall"			"10"
		"autoResize"		"1"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"tabPosition"		"0"
		"labelText"		"#filter_servermsg"
		"textAlignment"		"west"
		"dulltext"		"0"
		"brighttext"		"0"
		"Default"		"0"		
	}
	"teamchange_button"
	{
		"ControlName"		"CheckButton"
		"fieldName"		"teamchange_button"
		"xpos"			"10"
		"ypos"			"45"
		"wide"			"150"
		"tall"			"10"
		"autoResize"		"1"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"tabPosition"		"0"
		"labelText"		"#filter_teamchange"
		"textAlignment"		"west"
		"dulltext"		"0"
		"brighttext"		"0"
		"Default"		"0"		
	}
	
	"achivement_button"
	{
		"ControlName"		"CheckButton"
		"fieldName"		"achivement_button"
		"xpos"			"10"
		"ypos"			"55"
		"wide"			"150"
		"tall"			"10"
		"autoResize"		"1"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"tabPosition"		"0"
		"labelText"		"#filter_achievement"
		"textAlignment"		"west"
		"dulltext"		"0"
		"brighttext"		"0"
		"Default"		"0"		
	}
}'''


def chat_filters():
    """resource/ui/chatfilters.res: the checklist as a little Reaper panel (it was the stock grey box): deep crimson
    glass with a crimson header strip (//  CHAT FILTERS) over the check boxes. The panel shows only while it is open,
    so the strip can be its own child. The game sets the panel's colour from its own at 127 alpha, so the glass is
    see-through by nature."""
    root = kv.parse(CHAT_FILTERS_STOCK)
    body = next(e[1] for e in root if isinstance(e[1], list))
    head = 12
    pnl = kv.find(body, 'HudChatFilterPanel')
    kv.setmany(pnl, tall=int(kv.get(pnl, 'tall')) + head, PaintBackgroundType=0, paintbackground=1,
               bgcolor_override='34 6 11 255')
    for name, blk in [(e[0], e[1]) for e in body if isinstance(e[1], list)]:
        if name.endswith('_button'):
            kv.setmany(blk, ypos=int(kv.get(blk, 'ypos')) + head, fgcolor_override='236 232 232 255')
    kv.add_block(body, 'RK_FilterHead', {'ControlName': 'EditablePanel', 'fieldName': 'RK_FilterHead', 'xpos': 0,
                                         'ypos': 0, 'zpos': 1, 'wide': 'f0', 'tall': head - 2, 'visible': 1,
                                         'enabled': 1, 'paintbackground': 1, 'bgcolor_override': '150 16 32 255',
                                         'mouseinputenabled': 0})
    kv.add_block(body, 'RK_FilterTitle', lbl('RK_FilterTitle', 6, 0, 120, head - 2, '//  CHAT FILTERS', 'RK_Mono',
                                             '236 232 232 255', z=2))
    return kv.dump(root) + '\n'


CHAT_ANIMS = '''
// casual / competitive matches move the chat to the stock spot on their own; keep it where the HUD puts it
event CompetitiveGame_LowerChatWindow
{
	Animate HudChat ypos %d Accel 0 0
}
event CompetitiveGame_RestoreChatWindow
{
	Animate HudChat ypos %d Accel 0 0
}
''' % (CHAT[1], CHAT[1])
