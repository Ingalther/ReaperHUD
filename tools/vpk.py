import fnmatch
import os
import re
import struct
import sys
import zlib


def _linux_steam_roots():
    home = os.path.expanduser('~')
    candidates = [
        os.path.join(home, '.local', 'share', 'Steam'),
        os.path.join(home, '.steam', 'debian-installation'),
        os.path.join(home, '.steam', 'steam'),
        os.path.join(home, '.steam', 'root'),
        os.path.join(home, '.var', 'app', 'com.valvesoftware.Steam', '.local', 'share', 'Steam'),
        os.path.join(home, 'snap', 'steam', 'common', '.local', 'share', 'Steam'),
    ]
    seen, out = set(), []
    for p in candidates:
        rp = os.path.realpath(p)
        if os.path.isdir(rp) and rp not in seen:
            seen.add(rp)
            out.append(rp)
    return out


def _library_paths(steam_root):
    libs = [steam_root]
    vdf = os.path.join(steam_root, 'steamapps', 'libraryfolders.vdf')
    if os.path.isfile(vdf):
        try:
            text = open(vdf, encoding='utf-8', errors='replace').read()
            for m in re.finditer(r'"path"\s*"([^"]+)"', text):
                p = m.group(1).replace('\\\\', os.sep)
                if os.path.isdir(p) and p not in libs:
                    libs.append(p)
        except OSError:
            pass
    return libs


def find_tf_dir():
    env_tf = os.environ.get('TF_DIR')
    if env_tf and os.path.isfile(os.path.join(env_tf, 'tf2_misc_dir.vpk')):
        return env_tf
    if os.name != 'nt':
        for root in _linux_steam_roots():
            for lib in _library_paths(root):
                cand = os.path.join(lib, 'steamapps', 'common', 'Team Fortress 2', 'tf')
                if os.path.isfile(os.path.join(cand, 'tf2_misc_dir.vpk')):
                    return cand
        return os.path.join(os.path.expanduser('~'), '.local', 'share', 'Steam',
                            'steamapps', 'common', 'Team Fortress 2', 'tf')
    # Windows: Steam's folder from the registry, then every Steam library it lists (TF2 is often on another drive)
    roots = []
    try:
        import winreg
        for hive, sub, name in ((winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam', 'SteamPath'),
                                (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\WOW6432Node\Valve\Steam', 'InstallPath'),
                                (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Valve\Steam', 'InstallPath')):
            try:
                with winreg.OpenKey(hive, sub) as key:
                    roots.append(os.path.normpath(winreg.QueryValueEx(key, name)[0]))
            except OSError:
                pass
    except ImportError:
        pass
    roots.append(r'C:\Program Files (x86)\Steam')
    for root in roots:
        for lib in _library_paths(root):
            cand = os.path.join(lib, 'steamapps', 'common', 'Team Fortress 2', 'tf')
            if os.path.isfile(os.path.join(cand, 'tf2_misc_dir.vpk')):
                return cand
    return r'C:\Program Files (x86)\Steam\steamapps\common\Team Fortress 2\tf'


TF = find_tf_dir()


class Damaged(Exception):
    """One of TF2's own files is not whole: Steam is at work on them, or a disk error."""


CHANGED = []       # files whose content is not what the VPK's directory says: patched by a mod, or an update halfway


def read_vpk(dirpath):
    try:
        return _directory(dirpath)
    except (OSError, ValueError, struct.error) as e:
        raise Damaged(f'{os.path.normpath(dirpath)}: {e}') from e


def _directory(dirpath):
    with open(dirpath, 'rb') as f:
        data = f.read()
    sig, ver, tree = struct.unpack_from('<III', data, 0)
    hdr = 12 if ver == 1 else 28
    p = hdr
    entries = {}

    def rs():
        nonlocal p
        e = data.index(b'\0', p)
        s = data[p:e].decode('latin1')
        p = e + 1
        return s

    while True:
        ext = rs()
        if not ext:
            break
        while True:
            path = rs()
            if not path:
                break
            while True:
                name = rs()
                if not name:
                    break
                crc, pre, arch, off, ln, term = struct.unpack_from('<IHHIIH', data, p)
                p += 18
                preload = data[p:p + pre]
                p += pre
                full = (path + '/' if path != ' ' else '') + name + '.' + ext
                entries[full.lower()] = (crc, preload, arch, off, ln)
    return entries, data, hdr + tree


def extract(vpkname, patterns, out):
    d = os.path.join(TF, vpkname + '_dir.vpk')
    entries, data, dataoff = read_vpk(d)
    n = 0
    for k, (crc, preload, arch, off, ln) in entries.items():
        if not any(fnmatch.fnmatch(k, pat) for pat in patterns):
            continue
        if arch == 0x7fff:
            body = data[dataoff + off: dataoff + off + ln]
        elif ln:
            try:
                with open(os.path.join(TF, '%s_%03d.vpk' % (vpkname, arch)), 'rb') as a:
                    a.seek(off)
                    body = a.read(ln)
            except OSError as e:
                raise Damaged(str(e)) from e
        else:
            body = b''
        if len(body) != ln:
            raise Damaged(f'{k} in {os.path.normpath(d)} is cut short')
        if zlib.crc32(preload + body) != crc:
            CHANGED.append(k)
        o = os.path.join(out, k)
        os.makedirs(os.path.dirname(o), exist_ok=True)
        with open(o, 'wb') as f:
            f.write(preload + body)
        n += 1
    return n


if __name__ == '__main__':
    print(extract('tf2_misc', ['resource/*.res', 'resource/ui/*.res', 'scripts/hudlayout.res',
                               'scripts/hudanimations*.txt', 'resource/ui/*/*.res',
                               'scripts/chapterbackgrounds.txt', 'resource/*.txt'], 'default'))
