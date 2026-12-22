"""The HUD's fonts on Linux.

TF2 on Linux finds a font by the family name inside its file and by nothing else: "weight" and "italic" pick no file of
a family there (Valve's wiki, "Authoring and Using TrueType Fonts"; ValveSoftware/Source-1-Games #1883), and since the
game's update of February 2025 the names a scheme gives its files do not stand in for it. The regular, bold and italic
files of one family were one font to it, so bold and italic text came out in the wrong face. So there every face is a
file of its own with a family name of its own, and the schemes' fonts name it under [$LINUX]. The other systems' lines
stay as they are.

The names, and the files', are small letters and underscores only: a capital letter in a file's name is not found
there (Source-1-Games #7020), and a hyphen in a family name starts the size in the font names Linux uses.

    python tools/linux_fonts.py     makes the files again from the ones in tools/fonts (needs fonttools; the build
                                    does not, it only copies them)
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
LINUX, OTHERS = '[$LINUX]', '[!$LINUX]'

# A line's height above and below the baseline, in ems: Bahnschrift's, which Barlow stands in for, so a text is as large on
# Linux as on Windows and sits at the same height. Rajdhani, Tektur and Share Tech Mono are not here: one file each with a
# family name of its own and the same line on both, so every system loads the same files (build.SHIPPED_FONTS)
BAHNSCHRIFT = (0.966, 0.241)
FACES = {
    'rk_barlow_regular': ('BarlowSemiCondensed-Regular.ttf', BAHNSCHRIFT),
    'rk_barlow_italic': ('BarlowSemiCondensed-Italic.ttf', BAHNSCHRIFT),
    'rk_barlow_semibold': ('BarlowSemiCondensed-SemiBold.ttf', BAHNSCHRIFT),
    'rk_barlow_bold': ('BarlowSemiCondensed-Bold.ttf', BAHNSCHRIFT),
}


def face(name, weight, italic):
    """The Linux face that stands in for a Windows font the schemes ask for by name, weight and italic, or None."""
    low = name.lower()
    if low == 'bahnschrift semicondensed':
        if weight > 400:
            return 'rk_barlow_semibold'
        return 'rk_barlow_italic' if italic else 'rk_barlow_regular'
    if low == 'bahnschrift semibold condensed':
        return 'rk_barlow_bold'
    return None


def _holds(cond):
    """Whether a scheme's line with this condition counts on Linux, as the game's KeyValues tell it (there $WIN32 means
    a PC)."""
    if not cond:
        return True
    text = cond.strip('[]').upper()
    for word, on in (('$DECK', False), ('$X360', False), ('$WIN32', True), ('$WINDOWS', False), ('$OSX', False),
                     ('$LINUX', True), ('$POSIX', True)):
        if word in text:
            return on != text.startswith('!')
    return False


def _lines(entries):
    """One font's lines ([key, value, condition]) with the Linux face under [$LINUX] and what it replaces under
    [!$LINUX]; as they were when its font is none of the HUD's."""
    def read(key, default):
        return next((v for k, v, c in entries if k.lower() == key and not isinstance(v, list) and _holds(c)), default)
    try:
        weight = int(float(read('weight', '0')))
    except ValueError:
        weight = 0
    name = face(read('name', ''), weight, read('italic', '0') not in ('0', ''))
    if name is None:
        return entries
    if name not in FACES:
        raise KeyError(f'linux_fonts: no file for {name}')
    out, named = [], False
    for k, v, c in entries:
        low = k.lower()
        if low not in ('name', 'weight', 'italic') or isinstance(v, list):
            out.append([k, v, c])
        elif c == LINUX:   # from an earlier rule: replaced by this one
            continue
        elif c is None and (low, v) in (('weight', '400'), ('italic', '0')):   # the same everywhere
            out.append([k, v, c])
        else:
            out.append([k, v, OTHERS if c is None else c])
            if low == 'name' and not named:
                out.append([k, name, LINUX])
                named = True
            elif low == 'weight':   # the face is as heavy as it should be: no artificial bold on top
                out.append([k, '400', LINUX])
    return out


def apply(fonts):
    """A scheme's Fonts section: every font of the HUD's names its Linux face."""
    for _, blk, _ in fonts:
        for sub in blk if isinstance(blk, list) else ():
            if isinstance(sub[1], list):
                sub[1] = _lines(sub[1])


def files():
    """(file in tools/fonts and, by the same name, in resource/fonts; its family name), for the build."""
    return [(name + '.ttf', name) for name in FACES]


def make():
    """The Linux files from the originals: renamed (every name record a program looks a font up by), marked regular (a
    face of its own, not the bold of another), and all three sets of line metrics alike, so a line is as tall and the
    letters are as large whichever set the system reads."""
    from fontTools.ttLib import TTFont
    for name, (src, (asc, desc)) in FACES.items():
        f = TTFont(os.path.join(HERE, 'fonts', src))
        table = f['name']
        table.names = [n for n in table.names if n.nameID in (0, 5, 7, 8, 9, 11, 12, 13, 14)]
        for nid, text in ((1, name), (2, 'Regular'), (3, name), (4, name), (6, name),
                          (10, f'{src} renamed for TF2 on Linux, by the HUD it comes with (a Modified Version)')):
            table.setName(text, nid, 3, 1, 0x409)
            table.setName(text, nid, 1, 0, 0)
        em, os2, hhea = f['head'].unitsPerEm, f['OS/2'], f['hhea']
        a, d = round(asc * em), round(desc * em)
        hhea.ascent = os2.sTypoAscender = os2.usWinAscent = a
        hhea.descent = os2.sTypoDescender = -d
        os2.usWinDescent = d
        hhea.lineGap = os2.sTypoLineGap = 0
        os2.usWeightClass = 400
        os2.fsSelection = (os2.fsSelection & ~0x221) | 0x40
        f['head'].macStyle = 0
        if 'DSIG' in f:
            del f['DSIG']
        f.save(os.path.join(HERE, 'fonts', name + '.ttf'))
        print(f'{name}.ttf from {src}')


if __name__ == '__main__':
    make()
