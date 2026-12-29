"""Checks a Reaper HUD install for what makes it look wrong in game, fixes what it safely can, and writes
rk_report.txt next to update.bat (the file to send along when reporting a problem). update.bat runs it after the
build; it can also be run by hand:

    python tools/doctor.py

What it looks at:
  - TF2 running: the game reads the HUD's files at start, so an update shows only after a restart;
  - the HUD's own files: every material points at a texture that is there;
  - everything else in tf/custom (folders and .vpk files). TF2 reads those in alphabetical order and takes each file
    from the first one that has it, so another HUD mixes its panels in with this one's, and a mod sorting before
    this folder replaces whatever of the HUD's files it also has (e.g. the CTF flag compass). Those are moved,
    after asking, into tf/custom_disabled: nothing is deleted, moving them back undoes it;
  - loose HUD files straight in tf/resource/ui or tf/scripts (an old style of install): only reported.
"""
import datetime
import glob
import hashlib
import math
import os
import re
import struct
import subprocess
import sys

import kv
import owner
import vpk
import term

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
HUD_NAME = 'reaper-hud'  # build.py installs here when the project folder is not in tf/custom itself
IN_CUSTOM = os.path.basename(os.path.dirname(PROJECT)).lower() == 'custom'
TF = os.path.dirname(os.path.dirname(PROJECT)) if IN_CUSTOM else vpk.TF
HUD = owner.place_in_custom(PROJECT, TF) or os.path.join(TF, 'custom', HUD_NAME)
CUSTOM = os.path.join(TF, 'custom')
DISABLED = os.path.join(TF, 'custom_disabled')
REPORT = os.path.join(PROJECT, 'rk_report.txt')
PARTS = ('resource', 'scripts', 'materials')  # where a HUD's files live; other folders cannot clash with it
# files only a HUD ships: a folder or VPK that has one of these is a HUD (or a HUD mod) and mixes with this one
HUD_MARKERS = {'scripts/hudlayout.res', 'resource/clientscheme.res', 'resource/ui/mainmenuoverride.res',
               'resource/ui/hudplayerhealth.res', 'scripts/hudanimations_manifest.txt'}
TF2_EXES = ('tf_linux64', 'hl2_linux', 'tf_win64.exe', 'tf.exe', 'hl2.exe')

lines = []  # the report


def local(text):
    """The texts are written for Windows; on Linux the updater is update.sh, and folders are split by /."""
    if os.name == 'nt':
        return text
    for part in ('tf\\custom_disabled', 'tf\\custom', 'tf\\cfg', 'resource\\ui\\', 'scripts\\', 'media\\', 'tf\\'):
        text = text.replace(part, part.replace('\\', '/'))
    return text.replace('update.bat', './update.sh')


def say(text=''):
    print(local(text))
    lines.append(local(text))


def note(text):
    lines.append(local(text))


def rel_files(root):
    """The HUD-part files under a folder, as lower-case paths with forward slashes."""
    out = set()
    for part in PARTS:
        base = os.path.join(root, part)
        for dirpath, dirnames, filenames in os.walk(base):
            for fn in filenames:
                out.add(os.path.relpath(os.path.join(dirpath, fn), root).replace('\\', '/').lower())
    return out


def vpk_files(path):
    """The file names in a VPK. Only its directory tree is read: a mod's VPK can be hundreds of MB."""
    with open(path, 'rb') as f:
        head = f.read(28)
        if len(head) < 12:
            return set()
        sig, ver, tree = struct.unpack_from('<III', head, 0)
        if sig != 0x55AA1234:
            return set()
        f.seek(12 if ver == 1 else 28)
        data = f.read(tree)
    files, p = set(), 0

    def word():
        nonlocal p
        e = data.index(b'\0', p)
        s = data[p:e].decode('latin1')
        p = e + 1
        return s
    while True:
        ext = word()
        if not ext:
            break
        while True:
            folder = word()
            if not folder:
                break
            while True:
                name = word()
                if not name:
                    break
                preload = struct.unpack_from('<IHHIIH', data, p)[1]
                p += 18 + preload
                full = (folder + '/' if folder.strip() else '') + name + ('.' + ext if ext.strip() else '')
                files.add(full.lower())
    return files


def is_hud_folder(path, files):
    if files & HUD_MARKERS:
        return True
    _, block = kv.root(os.path.join(path, 'info.vdf'))
    return block is not None and kv.get(block, 'ui_version') is not None


def is_this_hud(path):
    """A folder of this HUD: its info.vdf's root key is the HUD's name (a word in another mod's comment is not)."""
    return kv.root(os.path.join(path, 'info.vdf'))[0] == HUD_NAME


def entries():
    """What TF2 loads from tf/custom: folders and .vpk files (a split VPK by its _dir file), in its order."""
    out = []
    for name in sorted(os.listdir(CUSTOM), key=str.lower):
        path = os.path.join(CUSTOM, name)
        if os.path.isdir(path):
            out.append((name, path, 'folder'))
        elif name.lower().endswith('.vpk') and not re.search(r'_\d{3}\.vpk$', name, re.I):
            out.append((name, path, 'vpk'))
    return out


def companions(path):
    """A folder's or VPK's other files: a VPK's numbered archives (when split), and the sound cache the game writes
    next to either (<name>.sound.cache). Nothing else that merely starts with the name: abc.othermod.vpk beside a
    folder abc is a mod of its own."""
    folder, name = os.path.split(path)
    is_vpk = name.lower().endswith('.vpk')
    stem = re.sub(r'(_dir)?\.vpk$', '', name, flags=re.I)
    out = []
    for other in os.listdir(folder):
        o = other.lower()
        if other == name:
            continue
        if (is_vpk and re.fullmatch(re.escape(stem.lower()) + r'_\d{3}\.vpk', o)) or o == name.lower() + '.sound.cache':
            out.append(os.path.join(folder, other))
    return out


def move_out(path):
    """Moves a folder or VPK (with its companions) into tf/custom_disabled, under a free name. Each by one rename on
    the same drive, so a folder moves whole or not at all (a copy and delete stopped by a file held open would leave
    it split between the two places); when one cannot be moved, those moved go back and OSError is raised: all as
    it was."""
    os.makedirs(DISABLED, exist_ok=True)
    moved = []
    try:
        for src in [path] + sorted(companions(path)):   # always in the same order
            name = os.path.basename(src)
            dst, n = os.path.join(DISABLED, name), 2
            while os.path.lexists(dst):
                stem, ext = os.path.splitext(name) if os.path.isfile(src) else (name, '')
                dst = os.path.join(DISABLED, f'{stem} ({n}){ext}')
                n += 1
            os.rename(src, dst)
            moved.append((src, dst))
    except OSError as e:
        left = []
        for src, dst in reversed(moved):
            try:
                os.rename(dst, src)
            except OSError:
                left.append((dst, src))
        if left:   # the caller says where each is and where it goes back to
            e.left_at = left
        raise
    return [dst for _, dst in moved]


def tf2_running():
    if os.name != 'nt':
        found = []
        if os.path.isdir('/proc'):
            for pid in os.listdir('/proc'):
                if not (pid.isascii() and pid.isdigit()):
                    continue
                try:   # its name, and the program it was started as (a game may rename itself)
                    names = {open(f'/proc/{pid}/comm', encoding='utf-8', errors='replace').read().strip(),
                             re.split(r'[/\\]', open(f'/proc/{pid}/cmdline', encoding='utf-8',
                                                     errors='replace').read().split('\0')[0])[-1]}
                except OSError:
                    continue
                # native (64 bit, the older 32 bit one) and the Windows game under Proton
                found += [n for n in ('tf_linux64', 'hl2_linux', 'tf_win64.exe', 'tf.exe') if n in names - set(found)]
        return found
    try:
        out = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace',
                             timeout=20).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return []
    return [exe for exe in TF2_EXES if f'"{exe}"' in out]


def steam_root():
    """Steam's own folder (where userdata is): from the registry on Windows, Linux Steam roots, else four levels up from tf."""
    if os.name == 'nt':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as key:
                path = winreg.QueryValueEx(key, 'SteamPath')[0]
            if os.path.isdir(os.path.join(path, 'userdata')):
                return path
        except OSError:
            pass
    else:
        for root in vpk._linux_steam_roots():
            if os.path.isdir(os.path.join(root, 'userdata')):
                return root
    guess = os.path.normpath(os.path.join(TF, '..', '..', '..', '..'))
    return guess if os.path.isdir(os.path.join(guess, 'userdata')) else None


def launch_options():
    """TF2's launch options in Steam, for each Steam account on this PC."""
    root = steam_root()
    out = []
    for cfg in glob.glob(os.path.join(root, 'userdata', '*', 'config', 'localconfig.vdf')) if root else []:
        try:
            text = open(cfg, encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        for m in re.finditer(r'"440"\s*\{', text):
            depth, i = 1, m.end()
            while depth and i < len(text):
                depth += {'{': 1, '}': -1}.get(text[i], 0)
                i += 1
            lo = re.search(r'"LaunchOptions"\s*"((?:[^"\\]|\\.)*)"', text[m.end():i])
            if lo:
                out.append(lo.group(1))
    return out


NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')


def commands(text):
    """The console commands in a config's text, in order, each as its words (a quoted word without its quotes): split
    at ';' and at the end of a line, '//' starting a comment, neither counting inside quotes; a quote not closed runs
    to the end of its line."""
    out = []
    for line in text.splitlines():
        words, word, quoted, i = [], None, False, 0
        while i < len(line):
            ch = line[i]
            if quoted:
                if ch == '"':
                    words.append(word)
                    word, quoted = None, False
                else:
                    word += ch
            elif ch == '"':
                if word is not None:
                    words.append(word)
                word, quoted = '', True
            elif line.startswith('//', i):
                break
            elif ch in ';' or ch.isspace():
                if word is not None:
                    words.append(word)
                    word = None
                if ch == ';' and words:
                    out.append(words)
                    words = []
            else:
                word = (word or '') + ch
            i += 1
        if word is not None:
            words.append(word)
        if words:
            out.append(words)
    return out


def music_volumes(skipped=None):
    """Every snd_musicvolume the game's configs set, in the order the game runs them: config.cfg first, then
    autoexec.cfg and configs in tf/custom, each command of a line (commands). Only a whole value that is a finite
    number counts ("0.65", "1e-3"); one that is not ("0garbage", "1.2.3", "0.5x", 5,000 digits, which float() makes
    inf) is left out, and named in `skipped` (a list) when one is given."""
    found = []
    files = [os.path.join(TF, 'cfg', 'config.cfg'), os.path.join(TF, 'cfg', 'autoexec.cfg')]
    files += sorted(glob.glob(os.path.join(CUSTOM, '*', 'cfg', '*.cfg')))
    for f in files:
        try:
            text = open(f, encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        for words in commands(text):
            if words[0].lower() != 'snd_musicvolume' or len(words) < 2:
                continue
            token = words[1].strip()
            value = float(token) if NUMBER.fullmatch(token) else None   # float() of such a token never raises
            if value is not None and math.isfinite(value):
                found.append((os.path.relpath(f, TF), value))
            elif skipped is not None:
                skipped.append((os.path.relpath(f, TF), token))
    return found


def digest(path):
    """A file's content, as a SHA-1 (None when it cannot be read)."""
    h = hashlib.sha1()
    try:
        with open(path, 'rb') as f:
            for block in iter(lambda: f.read(1 << 20), b''):
                h.update(block)
    except OSError:
        return None
    return h.hexdigest()


def check_music():
    """The menu music: the HUD's tracks in place, and what in the game's settings would keep it silent."""
    problems = 0
    source = os.path.join(PROJECT, 'music', 'menu.mp3')
    tracks = [t for t in glob.glob(os.path.join(HUD, 'sound', 'ui', '**', 'gamestartup*'), recursive=True)
              if t.lower().endswith(('.mp3', '.wav'))]
    if os.path.isfile(source):
        if tracks:
            # every track is a copy (or link) of music/menu.mp3, the holidays' of music/menu.wav: compared by content,
            # so a cut or damaged file of the right size does not pass
            sources = {ext: digest(os.path.join(PROJECT, 'music', 'menu' + ext)) for ext in ('.mp3', '.wav')
                       if os.path.isfile(os.path.join(PROJECT, 'music', 'menu' + ext))}
            # a file that cannot be read (held open by another program) cannot be checked: never counted as the
            # HUD's (two failed reads would look alike)
            unread = ['music/menu' + ext for ext, d in sources.items() if d is None]
            bad = []
            for t in tracks:
                d = digest(t)
                if d is None:
                    unread.append(os.path.relpath(t, HUD))
                elif d != sources.get(os.path.splitext(t)[1].lower()):
                    bad.append(t)
            holiday = sum(t.lower().endswith('.wav') for t in tracks)
            if unread:
                problems += 1
                say(f'  !! The menu music could not be checked: {len(unread)} file(s) could not be read (open in another')
                say('     program?), e.g. ' + unread[0] + '. Close it and run update.bat again.')
                for u in unread:
                    note('     unreadable: ' + u)
            elif not bad:
                say(f'  OK The menu music is in place: all {len(tracks)} game tracks replaced ({holiday} of them the'
                    ' holidays\').')
            else:   # files with the tracks' names that are not the HUD's music (cut, damaged, another mod's)
                problems += 1
                say(f'  !! {len(bad)} of the {len(tracks)} menu music files are not the HUD\'s music (damaged, or from')
                say('     elsewhere). Run update.bat again; if this stays, send rk_report.txt.')
            for t in sorted(tracks):
                note('     track: ' + os.path.relpath(t, HUD) + ('  <- not the HUD\'s music' if t in bad else ''))
        else:
            problems += 1
            say('  !! The menu music is not in place. Run update.bat again; if this stays, send rk_report.txt.')
    for opts in launch_options():
        note(f'     TF2 launch options: {opts}')
        if re.search(r'(^|\s)-nostartupsound\b', opts, re.I):
            problems += 1
            say('  !! TF2\'s launch options in Steam have -nostartupsound: the game plays no menu music at all.')
            say('     Remove it there (TF2 > Properties > General > Launch options) to hear it.')
            break
    skipped = []
    vols = music_volumes(skipped)
    for f, v in vols:
        note(f'     snd_musicvolume {v:g} in tf\\{f}')
    for f, token in skipped:
        note(f'     snd_musicvolume "{token[:40]}" in tf\\{f} is not a number, so it was left out')
    if vols and vols[-1][1] <= 0:
        problems += 1
        f = vols[-1][0]
        say(f'  !! The music volume is 0 (snd_musicvolume, last set in tf\\{f}): the menu music plays silently.')
        say('     The speaker chip on the main menu turns music on and off; TF2\'s Options > Audio > Music volume')
        say('     sets it too' + (', but this config sets it again at every start.' if not f.endswith('config.cfg')
                                   else '.'))
    elif vols:
        say(f'  OK The music volume is {vols[-1][1]:g}.')
    return problems


BUILD_WARNINGS = [0]   # how many check_build_warnings found (finish's summary)


def check_build_warnings():
    """What the build could not do (build.warn: a game update changed TF2's files, a size that could not be applied,
    another copy left alone), from rk_warnings.txt beside the HUD's project folder."""
    BUILD_WARNINGS[0] = 0
    path = os.path.join(PROJECT, 'rk_warnings.txt')
    if not os.path.isfile(path):
        return
    lines = [l.strip() for l in open(path, encoding='utf-8', errors='replace') if l.strip()]
    BUILD_WARNINGS[0] = len(lines)
    if lines:
        say(f'  ?? The build left {len(lines)} warning(s); most often TF2 changed its files and the HUD needs an')
        say('     update for it. Send rk_report.txt when you report it:')
        for l in lines:
            say('     - ' + l)


def check_intro():
    """The startup video: the HUD's media/valve.webm in place (when the project has one), and -novid, which skips it."""
    if not os.path.isfile(os.path.join(PROJECT, 'media', 'valve.webm')):
        return 0
    if not os.path.isfile(os.path.join(HUD, 'media', 'valve.webm')):
        say('  !! The startup video is not in place. Run update.bat again; if this stays, send rk_report.txt.')
        return 1
    for opts in launch_options():
        if re.search(r'(^|\s)-novid\b', opts, re.I):
            say('  !! TF2\'s launch options in Steam have -novid: the game skips the startup video, this HUD\'s too.')
            say('     Remove it there (TF2 > Properties > General > Launch options) to see it.')
            return 1
    say('  OK The startup video is in place (media\\valve.webm).')
    return 0


def check_own_files():
    """Every material of the HUD that points at one of its textures must find it; the key files must be there."""
    missing = [f for f in ('info.vdf', 'scripts/hudlayout.res', 'resource/clientscheme.res',
                           'resource/ui/mainmenuoverride.res') if not os.path.isfile(os.path.join(HUD, f))]
    for dirpath, _, filenames in os.walk(os.path.join(HUD, 'materials')):
        for fn in filenames:
            if not fn.lower().endswith('.vmt'):
                continue
            text = open(os.path.join(dirpath, fn), encoding='utf-8', errors='replace').read()
            m = re.search(r'"\$basetexture"\s+"(vgui/replay/thumbnails/rk/[^"]+)"', text, re.I)
            if m and not os.path.isfile(os.path.join(HUD, 'materials', m.group(1) + '.vtf')):
                missing.append('materials/' + m.group(1) + '.vtf')
    return missing


def main():
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    version = open(os.path.join(PROJECT, 'VERSION'), encoding='utf-8').read().strip() \
        if os.path.isfile(os.path.join(PROJECT, 'VERSION')) else '?'
    try:
        commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=PROJECT, capture_output=True,
                                text=True, timeout=20).stdout.strip() or '-'
    except (OSError, subprocess.SubprocessError):
        commit = '-'
    note(f'The Reaper HUD check, {now}')
    note(f'HUD version {version} (git {commit}), Python {sys.version.split()[0]}')
    note(f'HUD folder: {HUD}')
    note(f'TF2 folder: {TF}')
    note('')
    problems = 0

    running = tf2_running()
    if running:
        problems += 1
        say('  !! TF2 is running (' + ', '.join(running) + '). It reads the HUD when it starts: close it fully and')
        say('     start it again, or it keeps showing parts of the old version.')
    else:
        say('  OK TF2 is closed.')

    if not os.path.isdir(HUD):
        say(f'  !! The HUD is not in {HUD}. Run update.bat again; if this stays, send rk_report.txt.')
        return finish(problems + 1)
    missing = check_own_files()
    if missing:
        problems += 1
        say(f'  !! {len(missing)} of the HUD\'s files are missing, e.g. {missing[0]}.')
        say('     Run update.bat again; if this stays, send rk_report.txt.')
        for f in missing:
            note('     missing: ' + f)
    else:
        say('  OK The HUD\'s files are all there.')

    if os.name != 'nt' and re.search('[A-Z]', os.path.basename(HUD)):
        problems += 1
        say(f'  !! The HUD\'s folder is called {os.path.basename(HUD)}. TF2 on Linux can leave out a folder in tf/custom')
        if os.path.islink(HUD):
            say('     with capital letters in its name: rename that link in small letters, then restart TF2.')
        else:
            say(f'     with capital letters in its name: close TF2 and run ./update.sh again, it renames it to {HUD_NAME}.')

    problems += check_music()
    problems += check_intro()
    check_build_warnings()

    ours = rel_files(HUD)
    our_key = os.path.basename(HUD).lower()
    found = []  # (name, path, why)
    note('')
    note('tf\\custom, in the order TF2 reads it:')
    for name, path, kind in entries():
        if os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(HUD)):
            note(f'  {name}  <- this HUD')
            continue
        try:
            files = rel_files(path) if kind == 'folder' else vpk_files(path)
        except (OSError, ValueError, struct.error) as e:
            note(f'  {name}  ({kind}, could not be read: {e})')
            continue
        clash = sorted(files & ours)
        first = name.lower() < our_key
        if kind == 'folder' and is_this_hud(path):
            why = 'another copy of this HUD: the two copies mix their files'
        elif files and files <= ours and not first:
            # TF2 takes every one of its files from this HUD. Casual Preloader's stand-in menu for players without a HUD
            # is one (a folder zz_run_preloader_again_...): it was called another HUD, but nothing of it is used
            why = None
        elif (kind == 'folder' and is_hud_folder(path, files)) or files & HUD_MARKERS:
            why = 'another HUD: its panels mix with this one\'s'
        elif clash and first:
            why = f'replaces {len(clash)} of this HUD\'s files, e.g. {clash[0]}'
        else:
            why = None
        if why:
            found.append((name, path, why))
        note(f'  {name}  ({kind}, {len(files)} HUD-part files, {len(clash)} shared with this HUD'
             + (', read before it' if first else '') + (f') -> {why}' if why else ', fine)'))
    note('')

    if not found:
        say('  OK Nothing else in tf\\custom changes the HUD.')
    else:
        problems += 1
        say('  !! These in tf\\custom change how the HUD looks:')
        for name, _, why in found:
            say(f'       {name}: {why}')
        say('     They can be moved into tf\\custom_disabled now (nothing is deleted; moving one back turns it on')
        say('     again).')
        try:
            answer = input('     Move them? [Y/N] ').strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = ''
        note(f'     Move them? -> {answer or "(no answer)"}')
        if answer.startswith('y'):
            failed = 0
            for name, path, _ in found:
                try:
                    for dst in move_out(path):
                        say(f'     moved -> {dst}')
                except OSError as e:
                    failed += 1
                    say(f'     could not move {name}: {e}')
                    for where, back in getattr(e, 'left_at', []):   # moved, and could not be moved back
                        say(f'     {os.path.basename(back)} is in {where} now: move it back to {back} to use it')
                    say('     (a program has its files open, often TF2: close it and run update.bat again)')
            if not failed:
                problems -= 1
                say('  OK Fixed: they no longer load with the HUD.')
        else:
            say('     Left as they are.')

    loose = []
    ui = os.path.join(TF, 'resource', 'ui')
    if os.path.isdir(ui):
        loose += ['resource\\ui\\' + f for f in os.listdir(ui) if f.lower().endswith('.res')]
    for f in ('scripts\\hudlayout.res', 'scripts\\hudanimations_manifest.txt'):
        if os.path.isfile(os.path.join(TF, *f.split('\\'))):
            loose.append(f)
    if loose:
        say(f'  ?? {len(loose)} HUD files sit loose in the tf folder (an old way of installing a HUD), e.g.')
        say(f'     tf\\{loose[0]}. They fill in panels this HUD leaves as they are; if something looks off,')
        say('     move them out of the tf folder.')
        for f in loose:
            note('     loose: tf\\' + f)
    return finish(problems)


def finish(problems):
    say('')
    warned = BUILD_WARNINGS[0]
    if problems:
        say(f'  {problems} problem(s) left, see above.' + (f' The build also left {warned} warning(s).' if warned else ''))
    elif warned:   # installed and working, but parts of it are TF2's own look until the HUD is updated for them
        say(f'  Installed, with {warned} build warning(s): see above.')
    else:
        say('  All good.')
    try:
        with open(REPORT, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
        print(f'  The full report is in {REPORT}')
        print('  If the HUD still looks wrong in game, send that file along with a screenshot.')
    except OSError as e:
        print(f'  Could not write the report ({e}).')
    return 0


if __name__ == '__main__':
    if '--running' in sys.argv:   # update.bat and update.sh ask before they change anything: 3 while TF2 runs
        names = tf2_running()
        if names:
            print(f"  TF2 is still running ({', '.join(names)}). Close it, then run {owner.UPDATER} again. Nothing was changed.")
        sys.exit(3 if names else 0)
    term.colours()
    try:
        sys.exit(main())
    except Exception as e:  # the check must never stop an update that went through
        print(f'  The install check stopped early ({type(e).__name__}: {e}). The HUD itself is installed.')
        sys.exit(0)
