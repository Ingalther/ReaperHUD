"""Screenshots for the store page, GitHub and #announcements, each with a caption strip under it in the HUD's look,
saying what it shows (nothing of the picture is covered).

    python tools/caption_shots.py <folder with the raw screenshots>

Writes docs/screens/<name>.jpg and discord/assets/screens/<name>.jpg (the names content.SHOTS looks for). The raw
file names it knows are in SHOTS below; any other picture in the folder is skipped.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONTS = os.path.join(HERE, 'fonts')
KANJI = ('/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf', 'C:/Windows/Fonts/YuGothB.ttc',
         'C:/Windows/Fonts/meiryob.ttc', os.path.join(FONTS, 'ReaperJPSubset-Bold.ttf'))
INK, RED, HOT, WHITE, GREY = (7, 7, 9), (224, 26, 46), (255, 52, 76), (240, 236, 236), (150, 144, 150)
CYAN = (0, 214, 255)

# raw file -> (output name, Japanese label, English label, title, line under it)
SHOTS = {
    'mainmenu': ('main-menu', 'メインメニュー', 'MAIN MENU', 'Main menu',
                 'Beyond the Blackwall: a looping video, your profile and rank, friends, quick buttons, HUD Settings'),
    'ingame': ('in-game', '戦闘', 'IN GAME', 'In game, RED Demoman',
               'Health and ammo as black glass cards with the Wall\'s code in them, item meters, kill feed'),
    'engineer': ('blu', '青', 'BLU', 'In game, BLU Engineer',
                 'The whole HUD turns blue on BLU: building status, metal, target ID, the cards'),
    'minmode': ('minmode', 'ミニモード', 'MINMODE', 'Minmode',
                'cl_hud_minmode 1: bare numbers either side of the crosshair, no cards'),
    'teamselection': ('team-select', 'チーム選択', 'TEAM SELECT', 'Team select',
                      'The screen split in two along a seam, BLU and RED, RANDOM in the middle'),
    'classselection': ('class-select', '兵科選択', 'CLASS SELECT', 'Class select',
                       'The classes as a code matrix, the class under the pointer in a biometric scan'),
    'hudsettings': ('hud-settings', 'HUD設定', 'HUD SETTINGS', 'HUD Settings',
                    'Layout, player model, quick fixes, crosshairs and kill sounds, in the main menu'),
}


# boxes (x0, y0, x1, y1 at 2560x1440) pixelated before the caption: the main menu's friends (avatars and names)
_FRIENDS = [(x, y, x + 300, y + 62) for x in (1862, 2174) for y in (862, 940, 1018)]
CENSOR = {'mainmenu': _FRIENDS}


def censor(im, boxes):
    k = im.width / 2560
    for b in boxes:
        x0, y0, x1, y1 = (int(v * k) for v in b)
        part = im.crop((x0, y0, x1, y1))
        small = part.resize((max(1, part.width // 14), max(1, part.height // 14)), Image.BILINEAR)
        im.paste(small.resize(part.size, Image.NEAREST), (x0, y0))
    return im


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def kanji(size):
    for f in KANJI:
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    raise SystemExit('No Japanese font found')


def caption(im, jp, en, title, line):
    w, h = im.size
    k = w / 2560
    band = int(150 * k)
    out = Image.new('RGB', (w, h + band), INK)
    out.paste(im, (0, 0))
    d = ImageDraw.Draw(out)
    y0 = h
    d.rectangle([0, y0, w, y0 + int(3 * k)], fill=RED)
    d.rectangle([0, y0, int(220 * k), y0 + int(7 * k)], fill=HOT)
    x = int(60 * k)
    cy = y0 + int(48 * k)
    d.rectangle([x, cy - int(9 * k), x + int(18 * k), cy + int(9 * k)], fill=RED)
    x += int(34 * k)
    fj, fm = kanji(int(30 * k)), font('ShareTechMono-Regular.ttf', int(30 * k))
    for t, f, col in ((jp, fj, RED), ('  //  ', fm, RED), (en, fm, WHITE)):
        d.text((x, cy), t, font=f, fill=col, anchor='lm')
        x += d.textlength(t, font=f)
    ft = font('Rajdhani-Bold.ttf', int(46 * k))
    fl = font('BarlowSemiCondensed-Medium.ttf', int(32 * k))
    ty = y0 + int(104 * k)
    d.text((int(60 * k), ty), title, font=ft, fill=WHITE, anchor='lm')
    tx = int(60 * k) + d.textlength(title, font=ft) + int(30 * k)
    d.text((tx, ty + int(2 * k)), line, font=fl, fill=GREY, anchor='lm')
    d.text((w - int(60 * k), cy), 'REAPER HUD', font=fm, fill=GREY, anchor='rm')
    d.rectangle([w - int(60 * k) - int(8 * k), cy + int(24 * k), w - int(60 * k), cy + int(28 * k)], fill=CYAN)
    return out


def main(src):
    outs = [os.path.join(ROOT, 'docs', 'screens'), os.path.join(ROOT, 'discord', 'assets', 'screens')]
    for o in outs:
        os.makedirs(o, exist_ok=True)
    done = 0
    for f in sorted(os.listdir(src)):
        stem = os.path.splitext(f)[0].lower()
        if stem not in SHOTS:
            continue
        name, jp, en, title, line = SHOTS[stem]
        im = censor(Image.open(os.path.join(src, f)).convert('RGB'), CENSOR.get(stem, ()))
        im = caption(im, jp, en, title, line)
        for o in outs:
            im.save(os.path.join(o, name + '.jpg'), quality=90, optimize=True)
        done += 1
        print(f'{f} -> {name}.jpg')
    print(done, 'screenshots captioned')


if __name__ == '__main__':
    main(sys.argv[1])
