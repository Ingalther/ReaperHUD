"""HUD Settings' SPEEDOMETER (OFF by default): how fast the player moves, in the game's units a second, as a small grey
see-through number under the crosshair.

The game gives a HUD no speed, but a material can ask for it: the PlayerSpeed proxy (proxyplayer.cpp) is the local
player's, falling included, and the math proxies (mathproxy.cpp) work out of it the digit of one place, which is the
frame the material shows of one texture (digits(): 0 to 9, a faint 0 for the places before the number, nothing), so
each place is a picture of its own in the health panel, about the screen's centre like the HUD's crosshair. The number
stays centred: three places up to 999, four from 1000 on, two rows of pictures of which one always shows nothing.
Standing still it is three faint zeros."""
import os

import numpy as np
from PIL import Image, ImageDraw

import kv
import picks

T = 'replay/thumbnails/rk/'
CELL = (6, 11)       # units: a digit's box
TOP = 12             # units under the screen's centre: clear of the crosshairs, and of the target ID from 27 on
# the boxes' places, counted in boxes from the screen's centre, each next one a whole box on ("s1"), so the digits
# stand evenly at every resolution (in units or in halves of a box the gaps came out a pixel apart)
ROWS = {3: ('cs-0.5-s1', 'cs-0.5', 'cs-0.5+s1'), 4: ('cs-1-s1', 'cs-1', 'cs0', 'cs0+s1')}
DIM, NONE = 10, 11   # the frames after the ten digits
SHADE = (72, 13)     # units: the shade behind a round's scores: its width, and how far from its middle it stays full
TEX = (32, 64)
FILL, FILL_A, DIM_A, EDGE_A = (206, 202, 206), 0.62, 0.2, 0.42
VIEW = (551, 276)    # the previews: this point of tools/style/game_src.jpg (units) is the screen's centre


def digit(ch, dim=False):
    """One digit in its box: grey, half see-through, a thin dark edge round it that keeps it readable over a wall as
    bright as itself."""
    from build_art import font
    s = 4 * TEX[1] / CELL[1]                                   # px per unit, 4 times the texture's
    w, h = round(CELL[0] * s), 4 * TEX[1]
    f = font('raj7', round(12.2 * s))
    fill, edge = Image.new('L', (w, h), 0), Image.new('L', (w, h), 0)
    at = (w / 2, h / 2 + 4.1 * s)                              # the digits stand on one line
    ImageDraw.Draw(fill).text(at, ch, font=f, fill=255, anchor='ms')
    ImageDraw.Draw(edge).text(at, ch, font=f, fill=255, anchor='ms', stroke_width=round(0.55 * s))
    m, e = (np.asarray(i.resize(TEX, Image.LANCZOS), np.float32) / 255 for i in (fill, edge))
    k = DIM_A / FILL_A if dim else 1
    a_fill, a_edge = m * FILL_A * k, (1 - m) * e * EDGE_A * k
    a = a_fill + a_edge
    rgb = np.array(FILL, np.float32) * (a_fill / np.maximum(a, 1e-4))[..., None]
    return Image.fromarray(np.dstack([rgb, a * 255]).round().clip(0, 255).astype(np.uint8), 'RGBA')


def digits():
    """The texture's frames."""
    return [digit(str(n)) for n in range(10)] + [digit('0', dim=True), Image.new('RGBA', TEX, (0, 0, 0, 0))]


def places():
    """(row, place, xpos) of every digit's box: 100, 10, 1 of the row of three, 1000 to 1 of the row of four."""
    return [(row, 10 ** (row - 1 - i), x) for row, xs in ROWS.items() for i, x in enumerate(xs)]


def material(row, place):
    """The material of one place. All its numbers are floats ("0.0": the proxies keep a variable's type, and whole
    ones would be divided as such)."""
    four = row == 4
    keys = [('$basetexture', 'vgui/' + T + 'speedo_digits'), ('$translucent', '1'), ('$vertexcolor', '1'),
            ('$vertexalpha', '1'), ('$no_fullbright', '1'), ('$ignorez', '1'),
            ('$speed', '0.0'), ('$half', '0.5'), ('$bit', '0.02'), ('$place', '%d.0' % place), ('$share', '0.0'),
            ('$digit', '0.0'), ('$dim', '%d.0' % DIM), ('$none', '%d.0' % NONE), ('$three', '999.5'),
            ('$shown', '0.0')]
    steps = [
        ('PlayerSpeed', dict(scale='1', resultVar='$speed')),
        # to the nearest whole number (299.9 is 300), and a bit over it, so that no rounding in the division below
        # takes a digit down
        ('Add', dict(srcVar1='$speed', srcVar2='$half', resultVar='$speed')),
        ('Int', dict(srcVar1='$speed', resultVar='$speed')),
        ('Add', dict(srcVar1='$speed', srcVar2='$bit', resultVar='$speed')),
        # this place's digit: the last one of speed / place
        ('Divide', dict(srcVar1='$speed', srcVar2='$place', resultVar='$share')),
        ('WrapMinMax', dict(srcVar1='$share', minVal='0', maxVal='10', resultVar='$digit')),
        ('Int', dict(srcVar1='$digit', resultVar='$digit'))]
    if not four:                                                 # before the number begins: a faint 0
        steps.append(('LessOrEqual', dict(srcVar1='$place', srcVar2='$speed', lessEqualVar='$digit',
                                          greaterVar='$dim', resultVar='$digit')))
    steps += [
        ('LessOrEqual', dict(srcVar1='$speed', srcVar2='$three', lessEqualVar='$none' if four else '$digit',
                             greaterVar='$digit' if four else '$none', resultVar='$shown')),
        ('Clamp', dict(srcVar1='$shown', min='0', max=str(NONE), resultVar='$frame'))]
    out = '"UnlitGeneric"\n{\n' + ''.join(f'\t"{k}"\t"{v}"\n' for k, v in keys) + '\t"Proxies"\n\t{\n'
    for name, kw in steps:
        out += f'\t\t"{name}"\n\t\t{{\n' + ''.join(f'\t\t\t"{k}"\t"{v}"\n' for k, v in kw.items()) + '\t\t}\n'
    return out + '\t}\n}\n'


def panels(root):
    """The digits' boxes in the health panel, which covers the screen and goes with the player's death: the same place
    in every layout."""
    if picks.get('speedo') != 'on':
        return
    body = kv.find(root, 'Resource/UI/HudPlayerHealth.res')
    for row, place, x in places():
        name = f'RK_Speed{row}_{place}'
        kv.add_block(body, name, {
            'ControlName': 'ImagePanel', 'fieldName': name, 'xpos': x, 'ypos': f'c{TOP}', 'zpos': 20,
            'wide': CELL[0], 'tall': CELL[1], 'visible': 1, 'enabled': 1, 'mouseinputenabled': 0, 'scaleImage': 1,
            'image': f'{T}speedo_{row}_{place}'})


def make_room(body, top):
    """The number over a target ID that starts at `top` (units) in MINMODE, where XL stands higher (cardsize.apply_tid).
    True if there is a number."""
    boxes = [blk for name, blk, _ in body if isinstance(blk, list) and name.startswith('RK_Speed')]
    for blk in boxes:
        kv.set(blk, 'ypos_minmode', 'c%d' % min(TOP, round(top) - 240 - CELL[1]))
    return bool(boxes)


def score_shade(scores, mid, y, tall):
    """The end of a round puts its two scores where the number stands, and a HUD is not told of it: a soft dark shade
    under the two heads, from one score to the other, so that no third number shows between them (screens.winpanel)."""
    if picks.get('speedo') == 'on':
        kv.add_block(scores, 'RK_SpeedShade', {
            'ControlName': 'ImagePanel', 'fieldName': 'RK_SpeedShade', 'xpos': mid - SHADE[0] // 2, 'ypos': y,
            'zpos': -1, 'wide': SHADE[0], 'tall': tall, 'visible': 1, 'enabled': 1, 'mouseinputenabled': 0,
            'scaleImage': 1, 'image': T + 'speedo_shade'})


def shade():
    """score_shade's picture: the plates' dark, full in the middle and gone at its two ends."""
    from build_art import PANEL
    half = SHADE[0] / 2
    x = np.abs((np.arange(256) + 0.5) / 256 * SHADE[0] - half)
    a = np.clip((half - x) / (half - SHADE[1]), 0, 1)
    a = a * a * (3 - 2 * a) * 250
    row = np.dstack([np.full(256, c, np.float32) for c in PANEL] + [a])
    return Image.fromarray(np.repeat(row, 8, 0).round().astype(np.uint8), 'RGBA')


def art(out):
    """The digits' texture and the seven materials that show a frame of it; the shade behind a round's scores."""
    if picks.get('speedo') != 'on':
        return
    from build_art import THUMB, linear_alpha
    from vtf import write_vtf
    d = os.path.join(out.root, THUMB)
    write_vtf(os.path.join(d, 'speedo_digits.vtf'), [linear_alpha(f) for f in digits()], alpha=True, mips=True)
    for row, place, _ in places():
        with open(os.path.join(d, f'speedo_{row}_{place}.vmt'), 'w', encoding='utf-8') as f:
            f.write(material(row, place))
    out.thumb('speedo_shade', shade(), mips=False)


def previews(out, w, h):
    """HUD Settings' SPEEDOMETER cards: the middle of the screen, a little enlarged, with and without the number."""
    import build_art as A
    import extras
    middle = 0.42                                               # the screen's centre, down the card
    shot = Image.open(os.path.join(A.HERE, 'style', 'game_src.jpg')).convert('RGBA')
    sk = shot.height / 480
    vw = 128                                                    # units: what the card shows of the screen
    vh = vw * h / w
    vx, vy = VIEW[0] - vw / 2, VIEW[1] - vh * middle
    k = w / vw
    view = shot.crop((round(vx * sk), round(vy * sk), round((vx + vw) * sk), round((vy + vh) * sk)))
    cross = extras.crosshair(dict((n, draw) for n, _, draw in extras.CROSSHAIRS)['cross'])
    size = extras.XH_SIZES['m']
    x0, y0 = w / 2, h * middle                                  # the screen's centre
    number = digits()
    for key in ('off', 'on'):
        for hover in (False, True):
            t = A.Tex(w, h, 1)
            t.paste(view, 0, 0, w, h)
            t.paste(cross, x0 - size / 2 * k, y0 - size / 2 * k, size * k, size * k)
            if key == 'on':
                for i, n in enumerate((2, 8, 0)):
                    t.paste(number[n], x0 + (i - 1.5) * CELL[0] * k, y0 + TOP * k, CELL[0] * k, CELL[1] * k)
            A._frame(t, w, h, hover)
            out.thumb(f'speedo_{key}' + ('_h' if hover else ''), t.result())
