"""Builds the Reaper HUD.

    python build.py                     -> rebuilds the HUD in the project folder itself
    python build.py --install           -> also installs it into tf/custom
    python build.py --stock DIR         -> takes the game's stock UI files from DIR (an extracted copy, such as the
                                           repository's "stock" branch) instead of TF2's VPKs

The project folder is the HUD: resource/, scripts/, materials/ and info.vdf sit at its root, so the folder (a
GitHub ZIP or a clone) works when dropped straight into tf/custom. tools/, docs/ and update.bat are ignored by the game.

The HUD is derived from the game's own current UI files (extracted from tf2_misc_dir.vpk at build time),
re-skinned through the scheme and patched where the layout changes. Only files that differ from stock are shipped.
"""
import colorsys
import contextlib
import errno
import json
import copy
import hashlib
import os
import re
import shutil
import stat
import sys
import tempfile
import time

import numpy as np
import PIL
from PIL import Image

import kv
import linux_fonts
import vpk
import term
import owner
import build_art
import blackwall
import cardsize
import extras
import ingame
import minmode
import loadout
import menu
import screens
import speedo

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)  # the project folder is the HUD
OUT = owner.place_in_custom(OUT, vpk.TF) or OUT   # kept elsewhere and linked into tf/custom: updated there, in place
HUD_NAME = 'reaper-hud'
HUD_PARTS = ('resource', 'scripts', 'materials', 'sound', 'media', 'cfg', 'info.vdf')  # what the build owns in the project folder
MUSIC = os.path.join(OUT, 'music', 'menu.mp3')  # the main menu's music (see menu_music)
VIDEO_JSON = os.path.join(OUT, 'video', 'menu_video.json')  # the main menu's animated background (tools/video.py)
STILL = os.path.join(OUT, 'video', 'menu_still.jpg')  # one frame of it, for the loading screens
RK_DIR = os.path.join(OUT, 'materials', 'vgui', 'replay', 'thumbnails', 'rk')
VIDEO_PARTS = ('mm_video', 'mm_video_b', 'mm_video_c')  # its textures, which tools/video.py writes into RK_DIR
INTRO = os.path.join(OUT, 'media', 'valve.webm')  # the game's startup video, which tools/intro.py writes there
IN_CUSTOM = os.path.basename(os.path.dirname(OUT)).lower() == 'custom'
if IN_CUSTOM:  # the game folder is known for sure: <tf>/custom/<this folder>
    vpk.TF = os.path.dirname(os.path.dirname(OUT))
T = 'replay/thumbnails/rk/'

# ------------------------------------------------------------------ palette
C = {
    'RK_Text': '236 232 232 255',
    'RK_TextDim': '236 232 232 150',
    'RK_TextMid': '200 196 198 255',
    'RK_Grey': '138 132 138 255',
    'RK_GreyDim': '138 132 138 120',
    'RK_GreyLow': '112 108 112 255',    # what the layouts call TanDark (grey_low)
    'RK_Ink': '7 7 9 255',
    'RK_InkSoft': '7 7 9 200',
    'RK_Shadow': '0 0 0 190',
    'RK_Red': '224 26 46 255',
    'RK_RedDim': '224 26 46 110',
    'RK_RedGhost': '224 26 46 170',
    'RK_RedDeep': '52 6 14 255',
    'RK_Hot': '255 52 76 255',
    'RK_Pink': '255 200 206 255',
    'RK_Amber': '255 196 48 255',
    # team colours stay apart from the HUD's own crimson: RED a warm coral, BLU a steel blue
    'RK_TeamRed': '255 120 104 255',
    'RK_TeamBlue': '112 164 232 255',
    # kill feed names: deep enough to read on your own (light) rows too
    'RK_FeedRed': '214 52 56 255',
    'RK_FeedBlue': '60 116 214 255',
}

SCHEME_COLORS = {
    'Orange': '224 26 46 255', 'OrangeDim': '224 26 46 120', 'LightOrange': '255 90 104 128',
    'GoalOrange': '255 80 96 255', 'TFOrange': '60 8 16 255', 'Purple': '110 104 110 255',
    'White': '236 232 232 255', 'Yellow': '236 232 232 255', 'TransparentYellow': '236 232 232 140',
    'BrightYellow': '236 232 232 255', 'GreenSolid': '224 26 46 255',
    'Black': '9 9 11 255', 'TransparentBlack': '5 5 7 215', 'TransparentLightBlack': '0 0 0 110',
    'FooterBGBlack': '8 8 10 255',
    'HUDBlueTeam': '88 122 172 127', 'HUDRedTeam': '176 60 62 127', 'HUDSpectator': '110 108 112 127',
    'HUDBlueTeamSolid': '88 122 172 255', 'HUDRedTeamSolid': '176 60 62 255',
    'HUDDeathWarning': '255 52 76 255', 'HudOffWhite': '214 210 212 255', 'HudBlack': '14 14 16 255',
    'HudPanelForeground': '10 10 12 200', 'HudPanelBackground': '10 10 12 200', 'HudPanelBorder': '255 255 255 40',
    'HudProgressBarActive': '236 232 232 255', 'HudProgressBarInActive': '58 56 60 255',
    'HudProgressBarActiveLow': '255 52 76 255', 'HudProgressBarInActiveLow': '255 52 76 99',
    'HudTimerProgressActive': '236 232 232 255', 'HudTimerProgressInActive': '28 28 30 255',
    'HudTimerProgressWarning': '255 52 76 255', 'HudTrainingHint': '224 26 46 255',
    'TanDark': '160 155 160 255',   # the game's code writes Advanced Options in it; the layouts' own is grey_low's
    'TanLight': '236 232 232 255', 'TanDarker': '14 14 16 255',
    'StoreDarkTan': '58 56 60 255', 'StoreGreen': '120 16 30 255', 'SaleGreen': '120 16 30 255',
    'LowHealthRed': '255 52 76 255', 'ProgressOffWhite': '236 232 232 255', 'ProgressBackground': '255 255 255 36',
    'HealthBgGrey': '36 34 38 255', 'ProgressOffWhiteTransparent': '236 232 232 128',
    'LabelDark': '12 12 14 255', 'LabelTransparent': '18 18 20 200', 'BuildMenuActive': '236 232 232 255',
    'MatchmakingDialogTitleColor': '236 232 232 255', 'MatchmakingMenuItemBackground': '12 12 14 255',
    'MatchmakingMenuItemBackgroundActive': '60 8 16 255', 'MatchmakingMenuItemTitleColor': '236 232 232 255',
    'MatchmakingMenuItemDescriptionColor': '160 156 160 255', 'HTMLBackground': '14 14 16 255',
    'ItemAttribLevel': '112 108 112 255', 'ItemAttribNeutral': '236 232 232 255', 'ItemFlags': '112 108 112 255',
    'LightRed': '180 50 60 255', 'LighterRed': '210 70 80 255', 'LighterDarkBrown': '22 22 24 255',
    'DarkBrown': '12 12 14 255',
    'UpgradeDefaultFg': '58 56 60 255', 'UpgradeDefaultBg': '80 78 82 255',
    'UpgradeArmedFg': '90 10 22 255', 'UpgradeArmedBg': '224 26 46 255',
    'UpgradeDepressedFg': '110 12 26 255', 'UpgradeDepressedBg': '255 52 76 255',
    'UpgradeSelectedFg': '110 12 26 255', 'UpgradeSelectedBg': '255 52 76 255',
    'UpgradeDisabledFg': '40 40 42 255', 'UpgradeDisabledBg': '52 52 54 255',
}
KEEP_COLOR = re.compile(r'Quality|Rarity|PartyMember|Halloween|Quest|ItemSet|ItemIsotope|ItemBundle|ItemLimited|'
                        r'Attrib(Positive|Negative)|Disguise|Team(Red|Blue|Spec)|Credits|ForTesting', re.I)


def retint(val):
    """Tan / brown / orange family -> neutral grey or crimson. Everything else untouched."""
    m = re.fullmatch(r'\s*(\d{1,3})\s+(\d{1,3})\s+(\d{1,3})(?:\s+(\d{1,3}))?\s*', val)
    if not m:
        return val
    r, g, b = (int(m.group(i)) for i in (1, 2, 3))
    if max(r, g, b) > 255:
        return val
    a = m.group(4)
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    hue = h * 360
    if not (10 <= hue <= 52 and s >= 0.07):
        return val
    if s > 0.55 and v > 0.5:
        k = min(1.0, v / 0.84)
        nr, ng, nb = (round(c * k) for c in (224, 26, 46))
    else:
        l = round(0.299 * r + 0.587 * g + 0.114 * b)
        l = round(l * 0.92)  # a touch darker, a hint of red in the grey
        nr, ng, nb = l, max(0, l - 3), l
    return f'{nr} {ng} {nb}' + (f' {a}' if a is not None else '')


# ------------------------------------------------------------------ fonts
# shipped with the HUD (resource/fonts, SIL OFL): loaded through CustomFontFiles using the block form
# {"font" "..." "name" "..."} with lowercase paths so both Windows GDI and Linux Fontconfig/FreeType resolve them.
# Bahnschrift comes with Windows; Linux has files of the HUD's own for it, under [$LINUX] (linux_fonts.py).
SHIPPED_FONTS = (
    ('Rajdhani-Bold.ttf', 'Rajdhani'),
    ('Rajdhani-SemiBold.ttf', 'Rajdhani SemiBold'),
    ('ShareTechMono-Regular.ttf', 'Share Tech Mono'),
    ('Tektur-SemiBold.ttf', 'Tektur SemiBold'),
)
# the in-game text face: chat, kill feed, the scoreboard, voice menu, target ID. Tektur (shipped, SIL OFL; a static
# 600 weight cut of the variable font, family "Tektur SemiBold"): cut corners, more cyberpunk than Bahnschrift,
# and it has Cyrillic, so Russian names do not come out as boxes
GAME_FACE = 'Tektur SemiBold'
FONT_REMAP = {
    'tf2 build': 'Rajdhani',
    'tf2 secondary': 'Bahnschrift SemiCondensed',
    'tf2': 'Bahnschrift SemiCondensed',
    'tf2 professor': 'Bahnschrift SemiCondensed',
}
# FONT_REMAP leaves Verdana alone, and these stock fonts are Verdana on every screen of 600+ lines: the chat kept
# the stock look at 900p / 1080p
CHAT_FONTS = ('ChatFont', 'ChatMiniFont')
# the rest of the in-game text the game draws in Verdana / Arial / Tahoma: players said the scoreboard kept the classic
# lettering. "Default" is the scoreboard's player names (the game picks it in code), the others its stat lines, the
# timer's sub line, target ID, hints, the spectator bar and the trackers. Only the face changes, each size stays, but for
# the tables the game's code writes (SCORE_FONT, ROW_FONT)
STOCK_FACES = ('verdana', 'arial', 'tahoma')
# the scoreboard's own stock fonts (TF2 Secondary, so Bahnschrift through FONT_REMAP): headers, team counts, names
SCOREBOARD_FONTS = ('ScoreboardMedium', 'ScoreboardMediumSmall', 'ScoreboardSmall', 'ScoreboardTeamCountNew',
                    'ScoreboardTeamName')
STOCK_FACE_FONTS = ('Default', 'DefaultSmall', 'DefaultVerySmall', 'ScoreboardVerySmall', 'ScoreboardSmallest',
                    'ClockSubText', 'ClockSubTextSuddenDeath', 'ClockSubTextTiny', 'TargetID', 'HudHintText',
                    'SpectatorKeyHints', 'SpectatorVerySmall', 'PlayerPanelPlayerName', 'TFFontSmall',
                    'TFFontMedium', 'GoalText', 'ItemTrackerScore_InGame', 'AchievementTracker_Desc',
                    'QuestObjectiveTracker_Desc', 'QuestObjectiveTracker_DescBlur', 'QuestObjectiveTracker_DescGlow',
                    'HudNumbers', 'InstructionalText')
# The end-of-match table's rows are written in ScoreboardVerySmall: the game's code picks it, and the stock's 8 units were
# hard to read there. It is larger in the HUD (extras.ms_font); every .res line in it stays in the stock's size, which it is
# laid out for, as SCORE_LINE (score_lines): the scoreboard's numbers, the win panels, the stats page
SCORE_FONT, SCORE_LINE = 'ScoreboardVerySmall', 'RK_ScoreLine'
# The same with the scoreboard's rows and the match-start lists: the code writes them in "Default", larger here
# (row_font). Every line of the layouts in it stays as it was, as ROW_LINE: the ones that say so, and the ones that name no
# font and get it for that (NO_FONT: the texts among them; the others have one from the code, or are no texts)
ROW_FONT, ROW_LINE = 'Default', 'RK_RowLine'
NO_FONT = {f'resource/ui/{n}.res': re.compile(names) for n, names in {
    'winpanel': r'(KillStreak)?Player\d(Name|Class|Score)$',
    'hudarenawinpanel': r'Player\d(Name|Class|Damage|Healing|Lifetime|Kills)$',
    'statsummary': r'(NextTip|ResetStats|Close)Button$', 'statsummary_embedded': r'(NextTip|ResetStats|Close)Button$',
    'hudupgradepanel': r'NextTipButton$', 'hudtournamentsetup': r'TournamentNameEdit$',
    'hudpasstimeballstatus': r'ProgressBallCarrierName$', 'econ/inspectionpanel': r'(NewSeedButton|SeedTextEntry)$',
}.items()}


def font_block(name, tall, weight=400, italic=0, outline=0, dropshadow=0, antialias=1):
    return [['1', [['name', name, None], ['tall', str(tall), None], ['weight', str(weight), None],
                   ['additive', '0', None], ['antialias', str(antialias), None], ['italic', str(italic), None],
                   ['outline', str(outline), None], ['dropshadow', str(dropshadow), None]], None]]


RES_BANDS = (1, 600, 720, 768, 800, 864, 900, 960, 1024, 1050, 1080, 1200, 1440, 1600, 2160)  # screen heights


def banded_font(low, high, split=1080, **flags):
    """A font that changes with the screen height: low below `split` lines, high from there up, each a
    (name, tall, weight, outline) with tall in 480-line units. Entries with a "yres" range take their size in pixels
    (the game scales only range-less fonts), so each band gets the proportional size of its lowest height."""
    entries = []
    for i, lo in enumerate(RES_BANDS):
        hi = RES_BANDS[i + 1] - 1 if i + 1 < len(RES_BANDS) else 10000
        name, tall, weight, outline = low if lo < split else high
        blk = font_block(name, round(tall * max(lo, 480) / 480), weight, outline=outline, **flags)[0][1]
        entries.append([str(i + 1), blk + [['yres', f'{lo} {hi}', None]], None])
    return entries


# Rajdhani (shipped) draws digits and fixed English words: its Bold is the family "Rajdhani", its SemiBold the family
# "Rajdhani SemiBold". Anything the game writes in the player's language or a player's name goes in Bahnschrift
# (Windows), which covers far more scripts. Share Tech Mono (shipped) draws the terminal lines.
RK_FONTS = {
    'RK_Health': font_block('Rajdhani', 38, 700),
    'RK_Ammo': font_block('Rajdhani', 38, 700),
    'RK_AmmoSmall': font_block('Rajdhani SemiBold', 15, 600),
    'RK_Damage': font_block('Rajdhani', 22, 700, outline=1),      # 0.9 (preview 05): the damage number larger
    'RK_DamageBig': font_block('Rajdhani', 30, 700, outline=1),
    'RK_Killfeed': banded_font(('Tektur SemiBold', 12, 600, 0), ('Tektur SemiBold', 11, 600, 0), split=1440),
    'RK_Small': font_block('Bahnschrift SemiCondensed', 8, 400),
    # the Engineer's building panels: their lines in the in-game face at a fixed size (the stock fonts there are
    # pixel sizes, 14 px at 1080p and 9 px above 1199 px high)
    'RK_BldText': font_block('Tektur SemiBold', 10, 600, dropshadow=1),
    'RK_BldSmall': font_block('Tektur SemiBold', 9, 600, dropshadow=1),
    'RK_Menu': font_block('Bahnschrift SemiCondensed', 12, 500),
    'RK_Title': font_block('Bahnschrift SemiBold Condensed', 20, 600),
    'RK_ScoreBig': font_block('Rajdhani', 40, 700),
    'RK_WinBig': font_block('Rajdhani', 26, 700),          # 0.9: the win panel's RED WINS
    'RK_Streak': font_block('Bahnschrift SemiBold Condensed', 24, 600),
    'RK_HealthBig': font_block('Rajdhani', 38, 700),
    'RK_Reserve': font_block('Rajdhani SemiBold', 21, 600),
    'RK_HealthHuge': font_block('Rajdhani', 42, 700),
    'RK_Sticky': font_block('Rajdhani', 20, 700),
    'RK_NoticeTitle': font_block('Bahnschrift SemiBold Condensed', 17, 600),
    # the notices' one line (patch_notification): the game makes the card as wide as the text
    'RK_NoticeLine': font_block('Bahnschrift SemiBold Condensed', 16, 600),
    'RK_NoticeLineMM': font_block('Bahnschrift SemiBold Condensed', 13, 600),
    'RK_NoticeLong': font_block('Bahnschrift SemiBold Condensed', 10, 600),
    'RK_NoticeLineL': font_block('Bahnschrift SemiBold Condensed', 12, 600),      # CARD SIZE: L (cardsize.apply), 4:3
    'RK_NoticeLongL': font_block('Bahnschrift SemiBold Condensed', 9, 600),
    'RK_RespawnS': font_block('Bahnschrift SemiBold Condensed', 14, 600),   # HUD Settings' RESPAWN TIMER S and L
    'RK_RespawnL': font_block('Bahnschrift SemiBold Condensed', 22, 600),   # (M: RK_NoticeTitle), RESPAWN_SIZES
    'RK_NoticeBody': font_block('Bahnschrift SemiCondensed', 11, 400),
    # spectator key hints / tip / map name: outlined, they float over the map now that the black bars are gone
    'RK_SpecHint': font_block('Bahnschrift SemiCondensed', 10, 500, outline=1),
    'RK_SpecMap': font_block('Bahnschrift SemiBold Condensed', 14, 600, outline=1),
    'RK_Button': font_block('Rajdhani', 10, 700),
    'RK_PanelTitle': font_block('Rajdhani', 11, 700),
    'RK_Mono': font_block('Share Tech Mono', 7, 400),
    'RK_CpCount': font_block('Rajdhani', 13, 700, outline=1),    # how many are taking a point, on its icon
}

def scalable_border(image, corner=8, draw=2, color=None, draw_h=None):
    b = [['bordertype', 'scalable_image', None], ['backgroundtype', '2', None], ['image', 'replay/thumbnails/rk/' + image, None],
         ['src_corner_height', str(corner), None], ['src_corner_width', str(corner), None],
         ['draw_corner_width', str(draw), None], ['draw_corner_height', str(draw if draw_h is None else draw_h), None]]
    if color:
        b.append(['color', color, None])
    return b


RK_BORDERS = {
    'RK_Nav': scalable_border('nav', 4, 2),
    'RK_NavArmed': scalable_border('nav_hover', 4, 2),
    'RK_Frame': scalable_border('panel_thin'),
    'RK_ScoreBG': scalable_border('panel'),
    'RK_ScoreMain': scalable_border('score_main', 0, 0),  # whole-image borders: the art stretched over the panel
    'RK_ScorePage': scalable_border('score_page', 0, 0),
    'RK_ScoreTime': scalable_border('score_time', 0, 0),
    'RK_TornTag': scalable_border('ig_strip', 0, 0),
    'RK_TopBand': scalable_border('top_band', 0, 0),
    'RK_StreakCard': scalable_border('streak_card', 40, 4, draw_h=3),  # only as tall as its text; text starts 5 in
    'RK_ItemGlass': scalable_border('panel_glass'),   # PANELS: GLASS, the in-game item cards (glass_itempanel)
    'RK_RespawnCard': scalable_border('respawn_card', 0, 0),  # the respawn label's own border (patch_spectator)
    'RK_SpecTop': scalable_border('spec_bar_top', 0, 0),  # 0.9: the spectator bars (patch_spectator)
    'RK_SpecBot': scalable_border('spec_bar_bot', 0, 0),
    'RK_CpCount': scalable_border('cp_count', 0, 0),  # under how many are taking a point (patch_cp_icon)
    'RK_KeyChip': scalable_border('menu_key', 0, 0),  # build / disguise menu number labels (patch_menu)
    'RK_IntelCard': scalable_border('intel_card', 0, 0),  # the intel you carry (patch_flagpanel)
    'RK_CpNote': scalable_border('cp_note', 0, 0),  # why a point cannot be taken (patch_cp_progress)
    'RK_CartNote': scalable_border('cart_note', 0, 0),  # and why the cart does not move (escort_teardrop)
}
RK_BORDERS['RK_Card_none'] = scalable_border('blank', 0, 0)
for _c in screens.CARD_BORDERS + extras.XH_CARDS + blackwall.KS_CARDS:  # whole-image borders: zero corners stretch the art over the button
    RK_BORDERS[f'RK_Card_{_c}'] = scalable_border(_c, 0, 0)
    RK_BORDERS[f'RK_Card_{_c}_h'] = scalable_border(_c + '_h', 0, 0)


# ------------------------------------------------------------------ borders
def border_image(name, has_color):
    import picks
    n = name.lower()
    if n == 'queststatusborder' and picks.get('panels') == 'glass':   # the contract tracker, in a game only
        return 'panel_glass'
    rules = [
        (('mainmenubuttondepressedarmed', 'mainmenubuttonarmed', 'mainmenuminibuttonarmed'), 'btn_hover'),
        (('mainmenubuttondepressed',), 'btn_down'),
        (('mainmenubuttondisabled',), 'btn_off'),
        (('mainmenubuttondefault', 'mainmenuminibuttondefault'), 'btn'),
        (('notificationhighpriority', 'replayhighlightborder'), 'panel_accent'),
        (('mainmenubgborder', 'mainmenuhighlightborder', 'traininresultsbg', 'trainingresultsbg', 'notificationdefault', 'loadoutitempopupborder',
          'graydialogborder', 'replaygraydialogborder', 'replaydefaultborder', 'queststatusborder', 'replayballoonborder'), 'panel'),
        (('redbgopaque', 'redbgmoreopaque', 'replayfatlineborderredbgopaque'), 'panel_red_opaque'),
        (('redbg', 'redwiththinborder'), 'panel_red'),
        (('bluebgopaque', 'bluebgmoreopaque'), 'panel_blue_opaque'),
        (('bluebg', 'bluewiththinborder'), 'panel_blue'),
        (('clearbg',), 'panel_clear'),
        (('tffatlineborderopaque', 'replayfatlineborderopaque'), 'panel_opaque'),
        (('tffatlineborder',), 'panel'),
        (('thinlineborder',), 'panel_thin'),
        (('loadoutitemmouseoverborder',), 'item_hover'),
        (('outlinedgreybox',), 'item_sel'),
        (('outlineddullgreybox', 'econitemborder'), 'item_plain'),
    ]
    for keys, img in rules:
        if any(n.startswith(k) or n == k or k in n for k in keys):
            return img
    if n.startswith('backpackitem'):
        if 'selected' in n:
            return 'item_sel'
        if 'mouseover' in n:
            return 'item_hover'
        if has_color:
            return 'item'
        return 'item_plain'
    return None


def retint_scheme(src_text):
    """SourceScheme: only its colours move from tan to grey / crimson."""
    root = kv.parse(src_text)
    scheme = kv.find(root, 'Scheme')
    for section in ('Colors', 'BaseSettings'):
        for ent in kv.walk(kv.find(scheme, section) or []):
            if not isinstance(ent[1], list):
                ent[1] = retint(ent[1])
    # hover text (the store's class filters, the main menu's server icons) is drawn with this scheme: ink and white like
    # the HUD's own, not the base file's colours
    base = kv.find(scheme, 'BaseSettings')
    if base is not None:
        kv.setmany(base, **{'Tooltip.TextColor': '236 232 232 255', 'Tooltip.BgColor': '12 12 14 240'})
    normalize_base(root)
    return kv.dump(root) + '\n'


# The chat (its history, typing line, scroll bar, filters) reads resource/chatscheme.res, not clientscheme.res: what
# the chat needs from the HUD's scheme is copied over (its fonts, the history well's frame) and its colours set here
CHAT_SCHEME_COLORS = {
    'Chat.TypingText': '236 232 232 255',
    'TextEntry.TextColor': '236 232 232 255', 'TextEntry.BgColor': '4 4 6 200', 'TextEntry.CursorColor': '224 26 46 255',
    'TextEntry.SelectedBgColor': '52 6 14 255', 'TextEntry.SelectedTextColor': '236 232 232 255',
    'TextEntry.FocusEdgeColor': '0 0 0 0',
    'ScrollBarButton.FgColor': '224 26 46 255', 'ScrollBarButton.BgColor': '20 20 24 200',
    'ScrollBarButton.ArmedFgColor': '255 52 76 255', 'ScrollBarButton.ArmedBgColor': '52 6 14 220',
    'ScrollBarButton.DepressedFgColor': '255 255 255 255', 'ScrollBarButton.DepressedBgColor': '160 18 34 255',
    'ScrollBarSlider.FgColor': '224 26 46 255', 'ScrollBarSlider.BgColor': '20 20 24 200',
    'CheckButton.TextColor': '236 232 232 255', 'CheckButton.SelectedTextColor': '255 255 255 255',
    'CheckButton.BgColor': '0 0 0 120', 'CheckButton.Border1': '138 132 138 255', 'CheckButton.Border2': '138 132 138 255',
    'CheckButton.Check': '224 26 46 255', 'CheckButton.HighlightFgColor': '255 52 76 255',
    'Label.TextColor': '236 232 232 255',
}
CHAT_SCHEME_FONTS = ('ChatFont', 'RK_Chat', 'RK_Mono', 'Default')


def build_chatscheme(src_text, client_text):
    root = kv.parse(src_text)
    scheme = kv.find(root, 'Scheme')
    base = kv.find(scheme, 'BaseSettings')
    # the chat's own lines (server messages, chat text) are TanLight: missing from the stock chatscheme, so the
    # game's cream stood in; the HUD's bone white as in clientscheme
    kv.set(kv.find(scheme, 'Colors'), 'TanLight', '236 232 232 255')
    for k, v in CHAT_SCHEME_COLORS.items():
        kv.set(base, k, v)
    client_fonts = kv.path(kv.parse(client_text), 'Scheme', 'Fonts')
    fonts = kv.find(scheme, 'Fonts')
    for name in CHAT_SCHEME_FONTS:
        blk = kv.find(client_fonts, ROW_LINE if name == ROW_FONT else name)
        if blk is not None:
            kv.remove(fonts, name)
            fonts.append([name, copy.deepcopy(blk), None])
    borders = kv.find(scheme, 'Borders')
    kv.remove(borders, 'RK_ChatWell')
    borders.append(['RK_ChatWell', scalable_border('chat_well', 0, 0), None])
    files = kv.find(scheme, 'CustomFontFiles')
    if files is None:
        files = []
        scheme.append(['CustomFontFiles', files, None])
    append_custom_fonts(files)
    return kv.dump(root) + '\n'


def digits(s):
    """True for a string of at most 9 ASCII digits, the only ones int() is given here ('²' is a digit to str.isdigit,
    not to int(); a value of thousands of digits is past int()'s limit, and no size or position in a layout)."""
    return isinstance(s, str) and s.isascii() and s.isdigit() and len(s) <= 9


def whole(value, default):
    """A layout's whole number (a size), or default when it holds none int() reads ('p0.05', thousands of digits)."""
    try:
        return int(value or default)
    except (TypeError, ValueError):
        return default


def append_custom_fonts(files):
    """The shipped fonts in a scheme's CustomFontFiles, in the form with a name ({"font" "..." "name" "..."}) TF2 needs
    on Linux; Windows leaves the Linux ones out."""
    nums = [int(e[0]) for e in files if digits(e[0])]
    next_id = max(nums + [0]) + 1
    shipped = [(fn.lower(), family, None) for fn, family in SHIPPED_FONTS]
    shipped += [(fn, family, linux_fonts.LINUX) for fn, family in linux_fonts.files()]
    for i, (fn, family, cond) in enumerate(shipped):
        files.append([str(next_id + i), [['font', 'resource/fonts/' + fn, None], ['name', family, None]], cond])


def build_scheme(src_text):
    root = kv.parse(src_text)
    scheme = kv.find(root, 'Scheme')
    colors = kv.find(scheme, 'Colors')
    for ent in colors:
        k = ent[0]
        if isinstance(ent[1], list):
            continue
        if k in SCHEME_COLORS:
            ent[1] = SCHEME_COLORS[k]
        elif not KEEP_COLOR.search(k):
            ent[1] = retint(ent[1])
    for k, v in C.items():
        kv.set(colors, k, v)

    base = kv.find(scheme, 'BaseSettings')
    for ent in kv.walk(base):
        if not isinstance(ent[1], list):
            ent[1] = retint(ent[1])
    kv.setmany(base, **{
        'Button.ArmedBgColor': 'RK_RedDeep', 'Button.SelectedBgColor': 'RK_RedDeep',
        'Button.DepressedBgColor': 'RK_Red', 'Button.DepressedTextColor': 'RK_Ink',
        'Econ.Button.ArmedBgColor': 'RK_RedDeep', 'Econ.Button.DepressedBgColor': 'RK_Red',
        'Econ.Button.DepressedFgColor': 'RK_Ink', 'Econ.Button.BgColor': '22 20 24 255',
        'Button.BgColor': '22 20 24 255', 'Button.TextColor': 'RK_Text', 'Button.ArmedTextColor': 'RK_Text',
        'CheckButton.TextColor': 'RK_Text', 'CheckButton.SelectedTextColor': 'RK_Text',
        'CheckButton.Border1': 'RK_Grey', 'CheckButton.Border2': 'RK_Grey', 'CheckButton.Check': 'RK_Red',
        'CheckButton.HighlightFgColor': 'RK_Red',
        'ListPanel.SelectedBgColor': 'RK_RedDeep', 'ListPanel.SelectedOutOfFocusBgColor': 'RK_RedDeep',
        'ListPanel.SelectedTextColor': 'RK_Text', 'SectionedListPanel.SelectedBgColor': 'RK_RedDeep',
        'SectionedListPanel.SelectedTextColor': 'RK_Text', 'SectionedListPanel.OutOfFocusSelectedTextColor': 'RK_Text',
        # your own row on the scoreboard: the stock's 32 is a middle grey over black, red names were lost on it
        'SectionedListPanel.OutOfFocusSelectedBgColor': '255 255 255 16',
        'RichText.SelectedBgColor': 'RK_RedDeep', 'Tooltip.TextColor': 'RK_Text', 'Tooltip.BgColor': 'RK_Ink',
        'Menu.ArmedTextColor': 'RK_Ink', 'Menu.ArmedBgColor': 'RK_Red', 'Menu.BgColor': '7 7 9 240',
        'Frame.BgColor': '7 7 9 235', 'Frame.OutOfFocusBgColor': '7 7 9 235',
        'TextEntry.SelectedBgColor': 'RK_RedDeep', 'TextEntry.CursorColor': 'RK_Red',
        # the chat's typing line: the game keeps its own panel see-through, so its dark field is the text entry's
        # (every other text entry of the HUD brings its own colour), the typed text bone white instead of orange
        'TextEntry.BgColor': '4 4 6 240', 'Chat.TypingText': 'RK_Text',
        # a slider's line: the stock's is a groove in its brown window, next to nothing on our black ones
        'Slider.NobColor': 'RK_Red', 'Slider.TrackColor': '110 105 110 255',
        'ScrollBarSlider.FgColor': 'RK_Grey', 'ScrollBarButton.FgColor': 'RK_Grey',
        'ItemColor': '224 26 46 200', 'MenuColor': 'RK_Text', 'VguiScreenCursor': 'RK_Red',
        # what the game switches off (a trade not ready yet, the last page's arrow, Craft with nothing in it): the stock
        # writes it black, lost on our dark buttons. The light and the green ones keep that (buttons_rest_colour)
        'Label.DisabledFgColor2': 'RK_GreyLow',
        'SelectionNumberFg': 'RK_Text', 'SelectionTextFg': 'RK_Text',
    })
    import picks
    if picks.get('panels') == 'glass':      # the scoreboard's column names, crimson on SOLID: lighter over the scene
        kv.setmany(base, **{'SectionedListPanel.HeaderTextColor': '196 191 196 255'})
    kv.setmany(base, **loadout.SCHEME_BASE)

    fonts = kv.find(scheme, 'Fonts')
    for fnt in fonts:
        if not isinstance(fnt[1], list):
            continue
        for sub in fnt[1]:
            if isinstance(sub[1], list):
                for e in sub[1]:
                    if e[0].lower() == 'name' and e[1].lower() in FONT_REMAP:
                        e[1] = FONT_REMAP[e[1].lower()]
    for name in CHAT_FONTS + SCOREBOARD_FONTS:
        for sub in kv.find(fonts, name) or []:
            if isinstance(sub[1], list):
                kv.set(sub[1], 'name', GAME_FACE)
    for name in STOCK_FACE_FONTS:
        for sub in kv.find(fonts, name) or []:
            if isinstance(sub[1], list) and (kv.get(sub[1], 'name') or '').lower() in STOCK_FACES:
                kv.set(sub[1], 'name', GAME_FACE)
    line = kv.find(fonts, SCORE_FONT) or font_block(GAME_FACE, 8)
    row = kv.find(fonts, ROW_FONT) or font_block(GAME_FACE, 9, weight=900)
    rows = {SCORE_LINE: line, SCORE_FONT: font_block(GAME_FACE, extras.ms_font()), ROW_LINE: row, ROW_FONT: row_font(row),
            # a player who is still connecting, or lost the connection: in the stock 6 units, hardly to be read
            'ScoreboardSmallest': font_block(GAME_FACE, 9)}
    for name, blk in {**RK_FONTS, **ingame.FONTS, **menu.FONTS, **loadout.FONTS, **extras.FONTS, **rows}.items():
        kv.remove(fonts, name)
        fonts.append([name, blk, None])
    linux_fonts.apply(fonts)
    files = kv.find(scheme, 'CustomFontFiles')
    append_custom_fonts(files)

    borders = kv.find(scheme, 'Borders')
    changed = 0
    for b in borders:
        if not isinstance(b[1], list):
            continue
        body = b[1]
        if (kv.get(body, 'bordertype') or '').lower() != 'scalable_image':
            continue
        img = border_image(b[0], kv.get(body, 'color') is not None)
        if not img:
            continue
        kv.set(body, 'image', T + img)
        item = img.startswith('item')
        kv.set(body, 'src_corner_height', '8')
        kv.set(body, 'src_corner_width', '8')
        kv.set(body, 'draw_corner_width', '3' if item else '2')
        kv.set(body, 'draw_corner_height', '3' if item else '2')
        if img == 'item_sel':
            kv.remove(body, 'color')
        changed += 1
    changed += loadout.tile_borders(borders)  # the backpack tiles, in the loadout's look
    for name in ('MainMenuButtonGlow', 'MainMenuButtonGlow2'):  # orange glow behind highlighted menu buttons
        blk = kv.find(borders, name)
        if blk is not None:
            kv.set(blk, 'color', '224 26 46 255')
    ours = {**RK_BORDERS, **ingame.BORDERS, **menu.BORDERS, **loadout.BORDERS, **extras.BORDERS}
    if picks.get('panels') == 'glass':
        ours['RK_SlotGlass'] = scalable_border('slot_glass')      # the taunt menu's slots (patch_menu)
    for name, blk in ours.items():
        kv.remove(borders, name)
        borders.append([name, blk, None])
    grey_low(root)
    print(f'  scheme: {changed} borders re-skinned')
    return '\n'.join([kv.dump(root), ''])


# ------------------------------------------------------------------ generic res re-skin
IMAGE_MAP = {
    '../hud/color_panel_brown': T + 'panel', '../hud/color_panel_brown_opaque': T + 'panel_opaque',
    '../hud/tournament_panel_brown': T + 'panel_thin',
    '../hud/color_panel_red': T + 'panel_red', '../hud/color_panel_red_opaque': T + 'panel_red_opaque',
    '../hud/color_panel_red_more_opaque': T + 'panel_red_opaque',
    '../hud/color_panel_blu': T + 'panel_blue', '../hud/color_panel_blu_opaque': T + 'panel_blue_opaque',
    '../hud/color_panel_blu_more_opaque': T + 'panel_blue_opaque',
    '../hud/color_panel_browner': T + 'panel',      # the stopwatch's goal at a round's start
    '../hud/color_panel_clear': T + 'panel_clear', '../hud/notification_black': T + 'panel_clear',
    '../hud/notification_purple': T + 'panel_clear',   # the truce's (Halloween bosses)
    '../hud/death_panel_red_bg': T + 'panel_red', '../hud/death_panel_blue_bg': T + 'panel_blue',
    '../hud/death_panel_black_bg': T + 'panel',       # sudden death's card
    '../hud/score_panel_red_bg': T + 'panel_red', '../hud/score_panel_blue_bg': T + 'panel_blue',
    '../hud/score_panel_red_bg_solid': T + 'panel_red_opaque', '../hud/score_panel_blue_bg_solid': T + 'panel_blue_opaque',
    '../hud/character_red_bg': T + 'blank', '../hud/character_blue_bg': T + 'blank',
    '../hud/character_red_bg_lodef': T + 'blank', '../hud/character_blue_bg_lodef': T + 'blank',
    '../hud/character_red_bg_clipped': T + 'blank', '../hud/character_blue_bg_clipped': T + 'blank',
    '../hud/character_red_bg_lodef_clipped': T + 'blank', '../hud/character_blue_bg_lodef_clipped': T + 'blank',
    '../hud/ammo_red_bg': T + 'blank', '../hud/ammo_blue_bg': T + 'blank',
    '../hud/ammo_red_bg_lodef': T + 'blank', '../hud/ammo_blue_bg_lodef': T + 'blank',
    'item_carousel_bg': T + 'inspect_bg',  # the tan backdrop of the backpack's item inspection
}
for _t in ('red', 'blue'):
    for _v in ('', '_lodef', '_horiz1', '_horiz2', '_horiz1_lodef', '_horiz2_lodef', '_vert', '_vert_lodef'):
        IMAGE_MAP[f'../hud/misc_ammo_area_{_t}{_v}'] = T + 'ig_strip'
        IMAGE_MAP[f'../hud/misc_ammo_area{_v}_{_t}'] = T + 'ig_strip'
IMAGE_KEYS = re.compile(r'^(image|teambg_\d(_lodef)?|image_name|bgimage|image_default|image_armed|image_selected)$', re.I)
COLOR_KEY = re.compile(r'colou?r|_override$', re.I)


def reskin_res(node):
    changed = False
    for ent in kv.walk(node):
        if isinstance(ent[1], list):
            continue
        key, val = ent[0], ent[1]
        if IMAGE_KEYS.match(key) and val.lower() in IMAGE_MAP:
            ent[1] = IMAGE_MAP[val.lower()]
            changed = True
        elif COLOR_KEY.search(key):
            nv = retint(val)
            m = BUTTON_FG.match(key)
            if m and (luma(nv) < 90 or nv.startswith('200 80 60')):
                # stock buttons draw dark text on tan plates; ours are ink, so the text has to go light
                nv = {'default': '210 206 208 255', 'armed': '255 255 255 255'}.get(m.group(1).lower(), '236 232 232 255')
            if nv != val:
                ent[1] = nv
                changed = True
    return changed


BUTTON_FG = re.compile(r'^(default|armed|depressed|selected)FgColor_override$', re.I)


def luma(val):
    m = re.fullmatch(r'\s*(\d+)\s+(\d+)\s+(\d+).*', val)
    if not m:
        return 255
    r, g, b = (int(x) for x in m.groups())
    return 0.299 * r + 0.587 * g + 0.114 * b


# ------------------------------------------------------------------ custom panels
def img_panel(name, x, y, w, h, image, z=1, drawcolor=None, visible=1):
    e = {'ControlName': 'ImagePanel', 'fieldName': name, 'xpos': x, 'ypos': y, 'zpos': z, 'wide': w, 'tall': h,
         'visible': visible, 'enabled': 1, 'scaleImage': 1, 'image': T + image, 'mouseinputenabled': 0}
    if drawcolor:
        e['drawcolor'] = drawcolor
    return e


def label(name, x, y, w, h, text, font, fg, align='west', z=5):
    return {'ControlName': 'CExLabel', 'fieldName': name, 'xpos': x, 'ypos': y, 'zpos': z, 'wide': w, 'tall': h,
            'visible': 1, 'enabled': 1, 'labelText': text, 'textAlignment': align, 'font': font, 'fgcolor': fg}


STATUS_ICONS = ('PlayerStatusBleedImage', 'PlayerStatusHookBleedImage', 'PlayerStatusMilkImage', 'PlayerStatusGasImage',
                'PlayerStatusMarkedForDeathImage', 'PlayerStatusMarkedForDeathSilentImage', 'PlayerStatusSlowed')


def team_img(name, x, y, w, h, image, z=1):
    """Image that swaps to the local player's team art (red = teambg_2, blue = teambg_3)."""
    e = img_panel(name, x, y, w, h, image + '_red', z=z)
    e.update(ControlName='CTFImagePanel', teambg_2=T + image + '_red', teambg_3=T + image + '_blue')
    return e


# ------------------------------------------------------------------ in-game
# The in-game HUD (health card, ammo card, meter strips, target ID, kill feed, timer, chat) is laid out from the style
# preview in ingame.py. cl_hud_minmode switches it to the raised layout (HUD Settings): the stock *_minmode keys are
# stripped (strip_minmode) so the cvar moves nothing but the cards.
def box(x, y, w, h):
    return dict(xpos=x, ypos=y, wide=w, tall=h)


def strip_minmode(node):
    """Drop every stock *_minmode key: cl_hud_minmode is this HUD's layout switch, not the stock minimal HUD."""
    changed = False
    for ent in list(kv.walk(node)):
        if isinstance(ent[1], list):
            before = len(ent[1])
            ent[1][:] = [e for e in ent[1] if not e[0].lower().endswith('_minmode')]
            changed |= len(ent[1]) != before
    before = len(node)
    node[:] = [e for e in node if not e[0].lower().endswith('_minmode')]
    return changed or len(node) != before


GLASS_PANELS = {T + n: T + n + '_glass' for n in ('panel', 'panel_red', 'panel_blue')}
GLASS_FILES = tuple('resource/ui/%s.res' % n for n in (   # shown in a game, over the world: no page or dialog under them
    'hudplayerclass', 'freezepanel_basic', 'freezepanelcallout', 'waitingforplayerspanel', 'coachedbypanel',
    'hudarenaclasslayout', 'hudarenanotification', 'hudarenaplayercount', 'hudarenavspanel', 'hudmannvsmachinestatus',
    'hudstalemate', 'hudtraining', 'hudtrainingmsg', 'annotationspanelcallout', 'layeredmappanel', 'hudtournament',
    'hudteamgoaltournament'))


def glass_panels(root, rel):
    """PANELS: GLASS: the framed panels the generic re-skin gives the in-game cards that have no art of their own (the
    carried weapon, NEMESIS and the callouts on the death screen, arena, training, waiting for players). The same
    panels in the menus' dialogs stay solid."""
    import picks
    if rel not in GLASS_FILES or picks.get('panels') != 'glass':
        return
    for ent in kv.walk(root):
        if not isinstance(ent[1], list) and IMAGE_KEYS.match(ent[0]) and ent[1] in GLASS_PANELS:
            ent[1] = GLASS_PANELS[ent[1]]


def patch_revive(root):
    """MvM's "a Medic is bringing you back" prompt: the health tag level with the button beside it, at every TARGET ID
    SIZE, in a box of its own size (in the stock's 48 x 48 the game's health cross stuck out at its right). Its
    low-health warning goes in silence_other_health_warnings."""
    import picks
    dialog = next(e[1] for e in root if isinstance(e[1], list))
    dialog = kv.find(dialog, 'ConfirmDialog') or dialog
    button, tag = kv.find(dialog, 'ConfirmButton'), kv.find(dialog, 'SpectatorGUIHealth')
    if button is None or tag is None:
        return
    s = cardsize.TID_SIZES.get(picks.get('tidsize'), 1.0)
    middle = float(kv.get(button, 'ypos', 45)) + float(kv.get(button, 'tall', 20)) / 2
    wide, tall = (round(v * s) for v in ingame.TAG)
    kv.setmany(tag, ypos=round(middle - tall / 2), wide=wide, tall=tall)


def patch_tracker(root):
    """Contract tracker ("Contract Inactive / Press [ F2 ] to view") at the top right, below the kill feed.
    The game sizes its box from the header's width plus stats_buffer_width: our header font is condensed and the
    "Press [ F2 ]" line kept its wide stock font, so that line ran under the folder icon: more buffer."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    kv.set(kv.find(body, 'ItemAttributeTracker'), 'stats_buffer_width', 50)
    kv.set(kv.find(body, 'QuestsStatusContainer'), 'ypos', 146)


def glass_itempanel(root):
    """PANELS: GLASS: the in-game item card (an F tap's inspect card, the spectator's "carries" card, the killer's
    weapon on the death screen). The game turns its background off and gives it the border TFFatLineBorder, near opaque
    here and shared with the menus' item tooltips; then these files' own settings are applied over it, so on GLASS they
    name a border of the glass alpha. SOLID builds keep the stock settings."""
    import picks
    if picks.get('panels') != 'glass':
        return
    body = next(e[1] for e in root if isinstance(e[1], list))
    item = kv.find(body, 'itempanel')
    if item is None:
        return
    kv.set(item, 'border', 'RK_ItemGlass')


CODE_FRAMED = re.compile(r'modelpanel\d+|playerpanels_kv|TextBox')


def glass_code_frames(root):
    """PANELS: GLASS: the panels whose frame the game's code picks, again and again and whatever their file names: the
    weapon selection's boxes, the players' boxes of a tournament and of MvM, PASS Time's box ("Pass incoming!"). It
    takes TFFatLineBorder and its team colours, near opaque here and shared with the menus' item tooltips. So these
    panels are glass by an alpha of their own, which the code leaves alone. The game multiplies it into all they draw:
    what stands in them gets as much more, so only the frame thins out (a health tag's pictures cover each other, and
    what they hide showed through). A weapon's picture and name stay a little lighter than full: they come from the
    item panels' own file, which the game loads again when it likes."""
    alpha = ingame.glass_key(255)
    if alpha == 255:
        return
    for ent in kv.walk(root):
        if not isinstance(ent[1], list) or not CODE_FRAMED.fullmatch(ent[0]):
            continue
        kv.set(ent[1], 'alpha', alpha)
        if not ent[0].startswith('modelpanel'):
            for sub in ent[1]:
                if isinstance(sub[1], list) and not sub[0].lower().startswith('if_'):
                    kv.set(sub[1], 'alpha', round(255 * 255 / alpha))


def patch_coach(root):
    """A coach's view: the student's health is the target ID's tag (SpectatorGUIHealth.res), made in code and named in
    no file, so it had the game's default warning under 49 %: this HUD's low-health sound, and PILLAR's overheal white
    in its gauge. The block gives it the other tags' settings; its place stays HealthPositioning's."""
    glass_itempanel(root)
    body = next(e[1] for e in root if isinstance(e[1], list))
    w, h = ingame.TAG
    kv.add_block(body, 'StudentGUIHealth', {
        'ControlName': 'EditablePanel', 'fieldName': 'StudentGUIHealth', 'xpos': 23, 'ypos': 23, 'wide': w, 'tall': h,
        'visible': 0, 'enabled': 1, 'HealthBonusPosAdj': ingame.tag_overheal_adj(), 'HealthDeathWarning': '0.0'})


def patch_inspect(root):
    """An F tap on a teammate opens the inspect card (their item), and the game hides the ammo, sticky, uber and item
    meter counters while it is open: it locks their render group when the card shows and unlocks it when the card
    hides. A HUD reload with the card open hid the card without the unlock, so the counters stayed gone until the map
    changed. Loading the card as visible keeps that bookkeeping right."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    kv.set(kv.find(body, 'itempanel'), 'visible', 1)
    glass_itempanel(root)


def patch_rocketpack(root):
    """Thermal Thruster: the CHARGES strip in its row (ingame.METER_ROW). Its file #bases the generic meter but sets
    each of its panels itself, at the stock box's places: the label and both bars lay below a strip's foot, where the
    strip cut them off. The name goes where every strip has it, the two charges side by side in the bar's place. The
    game paints them white while a launch is ready and red while it is not, so they stay plain bars on the Cow Mangler's
    dark track (ingame.NO_SHEET): under RED's sheet both states would look the same."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    top = kv.find(body, 'HudItemEffectMeter')
    row = ingame.METER_ROW['hudrocketpack.res']
    x, y, w, h = ingame.strip_box(row)
    ingame.put(top, x, y, w, h, alt=False)   # strip_box gives the layout's own box (see ingame.patch_meter)
    kv.set(top, 'xpos_minmode', ingame.strip_box(row, True)[0])
    kv.set(top, 'ypos_minmode', ingame.strip_box(row, True)[1])
    bg = ingame.find(body, 'ItemEffectMeterBG')
    kv.setmany(bg, xpos=0, ypos=0, zpos=0, wide=w, tall=h, scaleImage=1, visible=1, **ingame.team_keys('ig_strip'))
    for key in ('teambg_2_lodef', 'teambg_3_lodef'):
        kv.remove(bg, key)
    kv.setmany(ingame.find(body, 'ItemEffectIcon'), xpos=0, ypos=0, wide=0, tall=0)
    lx, ly, lw, lh = ingame.STRIP_LABEL
    # the game colours the name itself (white, grey while disabled); the stock dark red is only its first frame
    kv.setmany(ingame.find(body, 'ItemEffectMeterLabel'), xpos=lx, ypos=ly, zpos=2, wide=lw, tall=lh,
               font='RK_StripLabel', textAlignment='west', textinsetx=0, autoResize=0, visible=1,
               fgcolor='236 232 232 255')
    # the #base brings in the generic strip's own panels too: its segment sheet would lie over the two bars (the
    # Hueco Mundo HUD had a stray strip over the Thruster's text that way)
    kv.add_block(body, 'RK_BarMul', {'ControlName': 'ImagePanel', 'fieldName': 'RK_BarMul', 'xpos': 0, 'ypos': 0,
                                     'wide': 0, 'tall': 0, 'visible': 0, 'enabled': 0, 'image': T + 'blank'})
    bx, by, bw, bh = ingame.STRIP_BAR
    gap = 2
    half = (bw - gap) // 2
    for i, n in enumerate(('ItemEffectMeter', 'ItemEffectMeter2')):
        kv.setmany(ingame.find(body, n), ControlName='ContinuousProgressBar', fieldName=n,
                   xpos=bx + i * (half + gap), ypos=by, zpos=2, wide=half if i == 0 else bw - half - gap, tall=bh,
                   visible=1, enabled=1, fgcolor_override='255 255 255 255', bgcolor_override=ingame.BARE_TRACK)


# stock meter files (shield / bow / uber charge, Dead Ringer, stickies, item meters) lose the stock boxes before the
# strip patches lay them out
METER_FILE = re.compile(r'resource/ui/hud\w*(charge|meter|pipes)\w*\.res$')


# the game paints item meter bars with these; it reads them as raw r g b a, so scheme colour names don't work
METER_COLORS = dict(MeterFG='255 255 255 255', MeterBG=ingame.SHEET_TRACK)


def recolor_meters(root):
    for ent in kv.walk(root):
        if not isinstance(ent[1], list) and ent[0] in METER_COLORS:
            ent[1] = METER_COLORS[ent[0]]


def patch_meter_style(root):
    recolor_meters(root)
    for ent in kv.walk(root):
        blk = ent[1]
        if not isinstance(blk, list):
            continue
        ctl = (kv.get(blk, 'ControlName') or '').lower()
        if ctl in ('continuousprogressbar', 'progressbar'):
            kv.setmany(blk, fgcolor_override='224 26 46 255', bgcolor_override='236 232 232 45')
        elif ctl in ('imagepanel', 'ctfimagepanel'):
            img = (kv.get(blk, 'image') or '').lower()
            if img.startswith('../hud/') and ('_bg' in img or 'misc_ammo' in img):
                kv.set(blk, 'image', T + 'ig_strip')
                for key in ('teambg_1', 'teambg_2', 'teambg_3'):
                    if kv.get(blk, key) is not None:
                        kv.set(blk, key, T + 'ig_strip')


CTF_STRIP = 48  # CTF's flag strip (patch_flagpanel) starts this far above the screen's bottom

# ÜberCharge: tf2_misc does not always carry hudmediccharge.res, so the stock layout is kept here as a fallback.
STOCK_MEDIC = '''"Resource/UI/HudMedicCharge.res"
{
	"Background"	{ "ControlName" "CTFImagePanel" "fieldName" "Background" "xpos" "0" "ypos" "0" "zpos" "0" "wide" "130" "tall" "65"
		"visible" "1" "enabled" "1" "image" "../hud/medic_charge_blue_bg" "scaleImage" "1" "teambg_2" "../hud/medic_charge_red_bg"
		"teambg_3" "../hud/medic_charge_blue_bg" }
	"ChargeLabel"	{ "ControlName" "CExLabel" "fieldName" "ChargeLabel" "xpos" "30" "ypos" "24" "zpos" "1" "wide" "90" "tall" "15"
		"visible" "1" "enabled" "1" "labelText" "#TF_Ubercharge" "textAlignment" "center" "dulltext" "0" "brighttext" "0"
		"font" "HudFontSmallest" }
	"IndividualChargesLabel"	{ "ControlName" "CExLabel" "fieldName" "IndividualChargesLabel" "xpos" "30" "ypos" "24"
		"zpos" "1" "wide" "90" "tall" "15" "visible" "0" "enabled" "1" "labelText" "#TF_IndividualUbercharges"
		"textAlignment" "center" "dulltext" "0" "brighttext" "0" "font" "HudFontSmallest" }
	"ChargeMeter"	{ "ControlName" "ContinuousProgressBar" "fieldName" "ChargeMeter" "xpos" "30" "ypos" "38" "zpos" "2"
		"wide" "86" "tall" "8" "visible" "1" "enabled" "1" }
	"ChargeMeter1"	{ "ControlName" "ContinuousProgressBar" "fieldName" "ChargeMeter1" "xpos" "30" "ypos" "38" "zpos" "2"
		"wide" "19" "tall" "8" "visible" "0" "enabled" "1" }
	"ChargeMeter2"	{ "ControlName" "ContinuousProgressBar" "fieldName" "ChargeMeter2" "xpos" "52" "ypos" "38" "zpos" "2"
		"wide" "19" "tall" "8" "visible" "0" "enabled" "1" }
	"ChargeMeter3"	{ "ControlName" "ContinuousProgressBar" "fieldName" "ChargeMeter3" "xpos" "74" "ypos" "38" "zpos" "2"
		"wide" "19" "tall" "8" "visible" "0" "enabled" "1" }
	"ChargeMeter4"	{ "ControlName" "ContinuousProgressBar" "fieldName" "ChargeMeter4" "xpos" "96" "ypos" "38" "zpos" "2"
		"wide" "19" "tall" "8" "visible" "0" "enabled" "1" }
	"HealthClusterIcon"	{ "ControlName" "ImagePanel" "fieldName" "HealthClusterIcon" "xpos" "2" "ypos" "17" "zpos" "1"
		"wide" "36" "tall" "36" "visible" "1" "enabled" "1" "image" "../hud/ico_health_cluster" "scaleImage" "1" }
	"ResistIcon"	{ "ControlName" "ImagePanel" "fieldName" "ResistIcon" "xpos" "0" "ypos" "-25" "zpos" "1" "wide" "36"
		"tall" "36" "visible" "0" "enabled" "1" "image" "../HUD/defense_buff_bullet_blue" "scaleImage" "1" }
}
'''


def patch_streak_notice(root):
    """Killstreak splash ("... is GODLIKE!"): the game sizes and places the background around the text every frame,
    so the card is a nine-slice border on it instead of the stock flat box."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    bg = kv.find(body, 'Background')
    kv.remove(bg, 'bgcolor_override')
    kv.setmany(bg, PaintBackgroundType=0, paintbackground=0, paintborder=1, border='RK_StreakCard')


NOTIF_IMAGES = {T + 'panel_red': T + 'notif_red', T + 'panel_blue': T + 'notif_blue', T + 'panel_clear': T + 'notif_ink'}


# the notices whose line is half as long again as the flag's: at its size their card lay over the item meters
NOTIF_LONG = tuple(f'notify_{n}.res' for n in (
    'no_tele_with_flag_red', 'no_tele_with_flag_blue', 'no_invuln_with_flag_red', 'no_invuln_with_flag_blue',
    'passtime_no_holster', 'passtime_no_carry', 'passtime_no_oob', 'passtime_no_invuln', 'competitive_gc_down'))


def patch_notification(root, rel):
    """HUD notifications (resource/ui/notifications/*): the game stretches the background to the text, so the card
    art is a flat notice card; the base file sets the lettering."""
    for ent in kv.walk(root):
        if not isinstance(ent[1], list) and ent[0].lower() == 'image' and ent[1] in NOTIF_IMAGES:
            ent[1] = NOTIF_IMAGES[ent[1]]
    body = next(e[1] for e in root if isinstance(e[1], list))
    bg, lab = kv.find(body, 'Notification_Background'), kv.find(body, 'Notification_Label')
    if bg is not None and lab is not None and kv.get(bg, 'tall') == '44' and kv.get(lab, 'tall') == '20':
        # the stock card has its shadow at the foot (44 tall, the line at 9 to 29); ours ends as far under the line
        # as it starts over it
        kv.set(bg, 'tall', 2 * whole(kv.get(lab, 'ypos'), 9) + 20)
    small = 'L' if ingame.SCREEN_W and ingame.SCREEN_W < 700 else ''     # 4:3: the two cards are closer, as with LARGE cards
    if rel.endswith(NOTIF_LONG):
        kv.setmany(kv.find(body, 'Notification_Label'), font='RK_NoticeLong' + small, font_minmode='RK_NoticeLong')
    if rel.endswith('base_notification.res'):
        kv.setmany(kv.find(body, 'Notification_Label'), font='RK_NoticeLine' + small, font_minmode='RK_NoticeLineMM', fgcolor='RK_Text')
        # the stock icons (the intel returned / taken / dropped...) are dark, made for the stock light cards, and
        # vanished on ours: the icon panel paints a light chip behind its icon (it moves the panel with the text, and
        # the chip goes with it)
        kv.setmany(kv.find(body, 'Notification_Icon'), paintbackground=1, PaintBackgroundType=0,
                   bgcolor_override='236 232 232 235')


def patch_freezepanel(root):
    """Death screen "You were killed by ...". The game paints its background flat in the killer's team colour from code
    (hud/color_panel_*), so that panel shrinks to nothing and a card takes its place. The card follows the
    local player's team inverted (your killer is nearly always on the other team): local RED -> BLU card."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    bases = [e[1] for e in body if e[0] == 'FreezePanelBase' and isinstance(e[1], list)]
    for base in bases:
        bg = kv.find(base, 'FreezePanelBG')
        if bg is not None:
            kv.setmany(bg, wide=0, tall=0)
    if not bases:        # gone from TF2's file: the stock death screen stays
        kv.missing('FreezePanelBase')
        return
    base = bases[-1]  # the file defines the panel twice; the last block is the one the game lays out
    # 265 wide: it ends at the base's own edge (267), which clips what lies past it (the card's edge did, by 3)
    card = img_panel('RK_FreezeCard', 2, 154, 265, 44, 'freeze_blue', z=0)
    card.update(ControlName='CTFImagePanel', teambg_2=T + 'freeze_blue', teambg_3=T + 'freeze_red')
    kv.add_block(base, 'RK_FreezeCard', card)
    # NEMESIS (its box is 4 to 34 in its panel) ends at the card's top edge: it lay over FLATLINED BY
    kv.set(kv.find(base, 'NemesisSubPanel'), 'ypos', 154 - 34)
    # plain vgui Labels: fgcolor_override (fgcolor is CExLabel only)
    # the game's line ("You were killed by", set from code) is kept but drawn clear; FLATLINED BY in its place
    kv.setmany(kv.find(base, 'FreezeLabel'), xpos=44, ypos=160, font='RK_NoticeBody', fgcolor_override='0 0 0 0')
    kv.remove(base, 'RK_FlatlineLabel')
    # in the killer's team colour, as the card: inverted from the local player's team (local RED -> BLU killer)
    line = img_panel('RK_Flatline', 44, 158, 200, 12, 'flatline_blue', z=3)
    line.update(ControlName='CTFImagePanel', teambg_2=T + 'flatline_blue', teambg_3=T + 'flatline_red')
    kv.add_block(base, 'RK_Flatline', line)
    # 0.9: the killer's name large. The game puts it right of the avatar (49 + 14 and a gap of 2 or 3): as wide as the
    # card has room there, so a longer name ends in dots
    kv.setmany(kv.find(base, 'FreezeLabelKiller'), ypos=170, tall=24, wide=267 - 66 - 6, font='RK_Title')
    kv.set(kv.find(base, 'AvatarImage'), 'zpos', 2)
    # the killer's health tag (patch_killer_health), centred on the card's toned end (x 4 to 41 past its stripe)
    tw, th = ingame.TAG
    kv.setmany(kv.find(base, 'FreezePanelHealth'), xpos=7, ypos=154 + (44 - th) // 2, wide=tw, tall=th)
    if ingame.HPBAR == 'pillar':   # the tag's overheal (ingame.patch_spec_health)
        kv.set(kv.find(base, 'FreezePanelHealth'), 'HealthBonusPosAdj', ingame.tag_overheal_adj())


def patch_invite(root):
    """Party invite ("... has invited you to their party", Accept / Decline). The game slides it in at the top left,
    where the matchmaking bar (zpos 10001) sits over it: the stock bar is a see-through gradient, ours an ink band that
    hid it. It draws above the bar now (its position is the game's, set by an animation)."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    kv.set(kv.find(body, 'InviteNotification'), 'zpos', 10010)


def patch_statpanel(root):
    """Death screen record card ("On the bright side... You came close to your record for ..."): the stock framed box
    becomes a card in your own team's tone, the class portrait on its toned end, the text in the notice
    fonts over an crimson rule. It starts below the spectator target ID, whose bottom the stock box covered."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    kv.setmany(kv.find(body, 'StatPanelBG'), xpos=0, ypos=20, wide=266, tall=92, image=T + 'stat_blue',
               teambg_2=T + 'stat_red', teambg_3=T + 'stat_blue')
    kv.setmany(kv.find(body, 'StatPanelClassImage'), xpos=6, ypos=28, wide=70, tall=70)
    import picks
    title = '255 120 104 255' if picks.get('panels') == 'glass' else 'RK_Red'   # crimson is too dark over a scene
    # plain vgui Labels: fgcolor_override (fgcolor is CExLabel only)
    for n, extra in (('titleLable', dict(ypos=26, tall=12, font='RK_NoticeBody', fgcolor_override=title)),
                     ('summaryLabel', dict(ypos=38, tall=40, font='RK_NoticeBody', fgcolor_override='RK_Text')),
                     ('StatLabelLarge', dict(ypos=80, tall=22, font='RK_NoticeTitle', fgcolor_override='RK_Text')),
                     ('StatLabelSmall', dict(ypos=83, tall=16, font='RK_NoticeBody', fgcolor_override='RK_TextMid'))):
        kv.setmany(kv.find(body, n), xpos=82, wide=176, **extra)
    kv.setmany(kv.find(body, 'StatBox'), wide=0, tall=0)  # the game paints it translucent black from code


TOURNAMENT_Y = 30       # the box before a tournament match: under the top bar (ANIMS_MENU: the F4 box under it)


def patch_tournament(root):
    """Match start countdown (casual / competitive): the digits on a square card, in the health font. The box before a
    match on a tournament server: the teams' rows in our team panels, the help line's box under it, not half over it (the
    two see-through boxes made a darker band where they met); all of it under the top bar, whose slots and CTF scores
    hid its first line."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    kv.set(kv.find(body, 'HudTournament'), 'ypos', TOURNAMENT_Y)
    for t, image in (('BLUE', 'panel_blue'), ('RED', 'panel_red')):
        kv.setmany(kv.find(body, f'HudTournament{t}BG'), image=T + image, src_corner_width=23, src_corner_height=23)
    kv.setmany(kv.find(body, 'HudTournamentBGHelp'), ypos=55, tall=15, draw_corner_width=4, draw_corner_height=4)
    for n, y in (('TournamentInstructionsLabel', 57), ('TournamentInstructionsLabelShadow', 58)):
        kv.setmany(kv.find(body, n), ypos=y)
    bg = kv.find(body, 'CountdownBG')
    if bg is not None:
        kv.setmany(bg, image=T + 'countdown_card', src_corner_width=60, src_corner_height=60, draw_corner_width=9,
                   draw_corner_height=9, wide=50, tall=50)
        comp = kv.find(bg, 'if_competitive')
        if comp is not None:
            kv.setmany(comp, xpos='cs-0.5', ypos=145)
    # the digits centred on the card (Rajdhani stands upright: the Hueco Mundo HUD's 4-unit lean correction for its
    # slanted face put them left of the middle here); the shadow keeps its 0.8 unit offset
    for n, color, x in (('CountdownLabel', 'RK_Text', 'cs-0.5'), ('CountdownLabelShadow', 'RK_Shadow', 'cs-0.48')):
        blk = kv.find(body, n)
        if blk is None:
            continue
        kv.set(blk, 'font', 'RK_HealthHuge')
        comp = kv.find(blk, 'if_competitive')
        if comp is not None:
            kv.setmany(comp, font='RK_HealthHuge', fgcolor=color, xpos=x)
        else:
            kv.set(blk, 'fgcolor', color)


# ------------------------------------------------------------------ center-screen notices
# Team goal ("You are now Attacking!"), team switch (autobalanced) and alert (autobalance warning) share one card:
# team-toned panel, a crimson seal with the notice's kanji where the stock icon was, text beside it split by an
# crimson rule. Labels keep the stock order; any label that can carry a sentence wraps.
NOTICE_W, NOTICE_H = 320, 82
NOTICES = {  # file: background, stock icon, seal, [(label, box, font, colour, wrap)], rule box
    'resource/ui/hudteamgoal.res': (
        'HudTeamGoalBG', 'GoalImage', 'seal_goal',
        [('SwitchLabel', (76, 10, 234, 22), 'RK_NoticeTitle', 'RK_Text', 0),
         ('GoalLabel', (76, 38, 234, 38), 'RK_NoticeBody', 'RK_TextMid', 1)], (76, 31, 220, 6)),
    'resource/ui/hudteamswitch.res': (
        'HudTeamSwitchBG', 'SwitchImage', 'seal_switch',
        [('BalanceLabel', (76, 8, 234, 26), 'RK_NoticeBody', 'RK_TextMid', 1),
         ('SwitchLabel', (76, 42, 234, 36), 'RK_NoticeTitle', 'RK_Text', 1)], (76, 35, 220, 6)),
    'resource/ui/hudalert.res': (
        'HudAlertBG', 'AlertImage', 'seal_alert',
        [('AlertLabel', (76, 10, 234, 56), 'RK_NoticeTitle', 'RK_Text', 1)], (76, 70, 220, 6)),
}


def patch_notice(root, rel):
    bg, icon, seal, labels, rule = NOTICES[rel]
    body = next(e[1] for e in root if isinstance(e[1], list))
    blk = kv.find(body, bg)
    kv.setmany(blk, xpos=0, ypos=0, zpos=-1, wide=NOTICE_W, tall=NOTICE_H, image=T + 'notice_blue',
               teambg_2=T + 'notice_red', teambg_3=T + 'notice_blue')
    for key in ('teambg_2_lodef', 'teambg_3_lodef'):
        kv.remove(blk, key)
    kv.setmany(kv.find(body, icon), xpos=0, ypos=0, wide=0, tall=0, visible=0)
    # the seal and the rule in the local player's team colour (the card is already toned by the team)
    kv.add_block(body, 'RK_NoticeSeal', ingame.timg('RK_NoticeSeal', 12, 12, 52, 58, seal, z=1))
    kv.add_block(body, 'RK_NoticeRule', ingame.timg('RK_NoticeRule', *rule, 'notice_rule', z=1))
    for name, bx, font, color, wrap in labels:
        # stock labels are plain vgui Labels, which take fgcolor_override (fgcolor is CExLabel only)
        kv.setmany(kv.find(body, name), zpos=2, font=font, fgcolor_override=color, textAlignment='north-west',
                   wrap=wrap, **box(*bx))


def patch_building(root, rel):
    """Engineer / spy building status items (resource/ui/hud_obj_*.res): stock background hidden, a
    card sized to the item underneath the stock icons and bars, the building's kanji as a faint watermark.
    Written against whatever the game ships, so it only reads the item size and hides background icons."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    top = next((e[1] for e in body if isinstance(e[1], list)), None)
    if top is None:
        return
    w, h = kv.get(top, 'wide'), kv.get(top, 'tall')
    if not (digits(w) and digits(h)):
        return
    w, h = int(w), int(h)
    for ent in kv.walk(body):
        if not isinstance(ent[1], list):
            continue
        fname = (kv.get(ent[1], 'fieldName') or ent[0]).lower()
        icon = (kv.get(ent[1], 'icon') or '').lower()
        if fname == 'background' or icon.startswith('obj_status_background'):
            kv.setmany(ent[1], visible=0, wide=0, tall=0)
    kind = next((k for k in build_art.BUILDING_KANJI if k in rel), None)
    kv.add_block(body, 'RK_BldCard', team_img('RK_BldCard', 0, 0, w, h, 'bld', z=-2))
    s = min(h - 6, w - BLD_BARS - 6)   # right of the bars: the sentry's, as tall as its card, ran under their ends
    if kind:
        kv.add_block(body, 'RK_BldKanji', img_panel('RK_BldKanji', w - s - 4, (h - s) // 2, s, s, 'bld_k_' + kind,
                                                    z=-1, drawcolor='236 232 232 34'))
    # alerts (low ammo / health, sapper): the stock tray slid a bright white tab over the card's kanji end. It stays
    # hidden (the game still runs its slide, which is what shows the icons), and the icons sit on the kanji instead:
    # the wrench in white, the sapper in crimson
    for ent in kv.walk(body):
        if not isinstance(ent[1], list):
            continue
        if (kv.get(ent[1], 'ControlName') or '').lower() == 'cbuildingstatusalerttray':
            kv.set(ent[1], 'visible', 0)
        elif ent[0] in ('WrenchIcon', 'SapperIcon'):
            iw, ih = whole(kv.get(ent[1], 'wide'), 27), whole(kv.get(ent[1], 'tall'), 27)   # each on its own
            kv.setmany(ent[1], xpos=w - s // 2 - 4 - iw // 2, ypos=h // 2 - ih // 2,
                       iconColor='236 232 232 255' if ent[0] == 'WrenchIcon' else '255 52 76 255')
    # its lines (Building..., not built, kills, teleports, charging, upgrade) larger, in the in-game face
    for ent in kv.walk(body):
        if isinstance(ent[1], list) and ent[0] in BLD_TEXT:
            kv.set(ent[1], 'font', BLD_TEXT[ent[0]])
    if rel.endswith('_disp.res'):
        # MvM's disposable sentry: the stock file keeps the tall card's places in this low one, so "Building..." and its
        # bar lay under its foot, and the two lines of "Not Built" touched its top
        places = {'Icon_Sentry_1': dict(ypos=(h - 15) // 2), 'NotBuiltPanel': dict(tall=h), 'NotBuiltLabel': dict(tall=h),
                  'BuiltPanel': dict(tall=h), 'BuildingLabel': dict(ypos=1, tall=11),
                  'BuildingProgress': dict(ypos=13, tall=6)}
        for ent in kv.walk(body):
            if isinstance(ent[1], list) and ent[0] in places:
                kv.setmany(ent[1], **places[ent[0]])


BLD_BARS = 110   # where the building cards' bars end
BLD_TEXT = {'NotBuiltLabel': 'RK_BldText', 'BuildingLabel': 'RK_BldText', 'KillsLabel': 'RK_BldText',
            'TimesUsedLabel': 'RK_BldSmall', 'RechargeLabel': 'RK_BldSmall', 'UpgradeLabel': 'RK_BldSmall'}


def patch_killer_health(root):
    """Killcam: the killer's health (FreezePanelKillerHealth.res) on the target ID's health tag
    (ingame.patch_spec_health), laid out from scratch: whatever the stock file holds doesn't matter. Its gauge and
    edge take the killer's team colour as the death card does, the local player's inverted (your killer is nearly
    always on the other team). Up to 0.6.0 it was a square tile filled by the plain material hud/health_color, which
    Valve's servers keep stock: there it showed the stock cross."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    del body[:]
    for name in ('PlayerStatusHealthBonusImage', 'PlayerStatusHealthImageBG', 'PlayerStatusHealthImage'):
        kv.add_block(body, name, {'ControlName': 'ImagePanel', 'fieldName': name, 'xpos': 0, 'ypos': 0, 'zpos': 0,
                                  'wide': 0, 'tall': 0, 'visible': 1, 'enabled': 1, 'scaleImage': 1})
    kv.add_block(body, 'PlayerStatusHealthValue', label('PlayerStatusHealthValue', 0, 0, 0, 0, '%Health%',
                                                        'RK_TidHealth', 'RK_Text', align='center'))
    ingame.patch_spec_health(root)
    for n in ('RK_HealthMul', 'RK_TagPlate'):
        blk = kv.find(body, n)
        red, blu = kv.get(blk, 'teambg_2'), kv.get(blk, 'teambg_3')
        kv.setmany(blk, image=blu, teambg_1=blu, teambg_2=blu, teambg_3=red)
    # a dead killer (the game sends health 0, blanks the number and hides PlayerStatusHealthImageBG): LOST over the
    # number's place. The game shows that panel again for any health above 0, so it is the cover over the mark here
    # (ingame.tex_tag_cover, the plate's own glass) and the gauge's track moves to a panel of its own; the gauge
    # itself turns the dead material's grey (hud/health_dead -> hp_dead)
    w, h = ingame.TAG
    kv.add_block(body, 'RK_TagTrack', img_panel('RK_TagTrack', *ingame.track_box(ingame.TAG_GAUGE).values(), 'ig_tag_track', z=1))
    z = ingame.tag_plate_z()   # over the tag's plate, in order
    kv.add_block(body, 'RK_TagDead', img_panel('RK_TagDead', 0, 0, w, h, 'ig_tag_dead', z=z + 1))
    kv.setmany(kv.find(body, 'PlayerStatusHealthImageBG'), xpos=0, ypos=0, wide=w, tall=h, zpos=z + 2,
               image=T + 'ig_tag_cover')
    kv.set(kv.find(body, 'RK_HealthValue'), 'zpos', z + 3)


def recolor_logos(node):
    """TF2's spinning logo (CTFLogoPanel: the queue box, a searching party slot, an invite, the in-game queue status)
    is drawn by the game in the panel's foreground colour: the HUD's crimson instead of the stock orange. Logos in
    other colours mean something (the paint kit dialog's green, red and tan) and keep them."""
    changed = False
    for ent in node:
        if isinstance(ent[1], list):
            if ((kv.get(ent[1], 'ControlName') or '').lower() == 'ctflogopanel'
                    and (kv.get(ent[1], 'fgcolor_override') or 'TFOrange').lower() in ('tforange', 'orange')):
                kv.set(ent[1], 'fgcolor_override', '224 26 46 255')
                changed = True
            changed |= recolor_logos(ent[1])
    return changed


def patch_flagpanel(root):
    """CTF: the captures and the capture limit go to the top (ingame.patch_flag_scores), the two flags stay in rings at
    the bottom centre."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    for n in ('LeftSideBG', 'RightSideBG', 'OutlineBG'):
        kv.setmany(kv.find(body, n), wide=0, tall=0, visible=0)
    ingame.patch_flag_scores(body)
    # the rings (64 units, centred in their 160-wide panels) well apart, the compass card (c-20 to c20) in the
    # middle between them: centres at c-80 and c80, level with the card's
    kv.setmany(kv.find(body, 'BlueFlag'), xpos='c-160', ypos='r62')
    kv.setmany(kv.find(body, 'RedFlag'), xpos='c0', ypos='r62')
    # carrying the intel: the compass to your capture zone sits between the rings, with the intel card inside. The
    # game sets the carried picture itself, from hud/objectives_flagpanel_carried_*, and Valve's servers keep that
    # material stock (sv_pure): so the picture is drawn see-through and the card is the panel's border, from the
    # replay/thumbnails path every server allows; the game still shows and hides the panel
    capture = kv.find(body, 'CaptureFlag')
    kv.setmany(capture, xpos='c-20', ypos='r%d' % (CTF_STRIP + 1), wide=40, tall=40)
    for n in ('CarriedImage', 'SpecCarriedImage'):
        kv.setmany(kv.find(body, n), xpos='c-12', ypos='r%d' % (CTF_STRIP - 7), wide=24, tall=24,
                   drawcolor='0 0 0 0', border='RK_IntelCard', paintborder=1)
    for blk in (capture, kv.find(body, 'CarriedImage')):
        for cond in ('if_hybrid', 'if_specialdelivery'):
            kv.remove(blk, cond)
    # Mannpower: the seconds until the intel marks its carrier, then the mark, over the compass (stock's spots lay on it)
    kv.setmany(kv.find(body, 'PoisonIcon'), ypos='r%d' % (CTF_STRIP + 25), wide=22)
    kv.setmany(kv.find(body, 'PoisonTimeLabel'), ypos='r%d' % (CTF_STRIP + 21), tall=18, font='RK_Timer', fgcolor='RK_Text')
    # the pickup flash (FlagOutline) animates this one at the old spot: nothing left to draw
    kv.setmany(kv.find(body, 'OutlineImage'), wide=0, tall=0, visible=0, image=T + 'blank')


def patch_flagstatus(root):
    """Each flag's ring a size up, so its state reads at a glance: the briefcase and its state glyph centred in it.
    The ring, briefcase and glyphs are our pictures through the redirected stock materials (objective_icons)."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    kv.setmany(kv.find(body, 'Arrow'), xpos=48, ypos=0, wide=64, tall=64)
    brief = kv.find(body, 'Briefcase')
    kv.setmany(brief, xpos=63, ypos=15, wide=34, tall=34)
    for e in brief or []:
        if isinstance(e[1], list):
            kv.setmany(e[1], xpos=61, ypos=13, wide=38, tall=38)
    kv.setmany(kv.find(body, 'StatusIcon'), xpos=66, ypos=18, wide=28, tall=28)


def patch_hudlayout(root):
    body = kv.find(root, 'Resource/HudLayout.res')
    ingame.patch_hudlayout(body)
    extras.patch_hudlayout(body)  # the damage indicator's sizes
    for n in ('HudItemEffectMeter', 'HudDemomanCharge', 'HudBowCharge', 'HudFlameRocketCharge'):
        blk = kv.find(body, n)
        if blk is not None:
            recolor_meters(blk)
    for n, y in (('HudTeamGoal', 65), ('HudTeamSwitch', 75), ('HudAlert', 130)):
        kv.setmany(kv.find(body, n), xpos='c-%d' % (NOTICE_W // 2), ypos=y, wide=NOTICE_W, tall=NOTICE_H + 8)
    # hitmarker: flashed by the DamagedPlayer animation (ANIMS_HITMARKER), its glow in the team's colour
    hm = kv.add_block(body, 'RK_Hitmarker', ingame.timg('RK_Hitmarker', 'c-12', 'c-12', 24, 24, 'hitmarker', z=10))
    hm.append(['alpha', '0', None])


HUD_VMT = ('"UnlitGeneric"\n{\n\t"$baseTexture"\t"vgui/replay/thumbnails/rk/%s"\n\t"$translucent"\t"1"\n'
           '\t"$vertexcolor"\t"1"\n\t"$vertexalpha"\t"1"\n\t"$no_fullbright"\t"1"\n\t"$ignorez"\t"1"\n}\n')


def redirect_objective_materials():
    """Point the stock control-point / flag materials at our thumbnails (same trick as other HUDs).
    Note: sv_pure servers may keep the stock look for these, everything else is unaffected."""
    src = os.path.join(OUT, 'materials', 'vgui', 'replay', 'thumbnails', 'rk', 'obj')
    for f in sorted(os.listdir(src)):
        if not f.endswith('.vtf'):
            continue
        name = f[:-4]
        folder = 'hud' if name.startswith(('objectives_', 'cart_')) else os.path.join('sprites', 'obj_icons')
        write(os.path.join(OUT, 'materials', folder, name + '.vmt'), HUD_VMT % ('obj/' + name))
    # the health gauge fill is drawn by the game from hud/health_color (bottom-up): plain white, which the gauge's
    # Modulate sheet turns into crimson segments (sv_pure servers keep the stock fill; the sheet handles that too)
    write(os.path.join(OUT, 'materials', 'hud', 'health_color.vmt'), HUD_VMT % 'ig_white')
    # ...and a dead player's tile (the killcam when the killer died too) is ours instead of the stock grey cross
    write(os.path.join(OUT, 'materials', 'hud', 'health_dead.vmt'), HUD_VMT % 'hp_dead')
    # server-sent HUD notifications set these backgrounds in code (not from a .res): our notification cards
    for stock, ours in (('score_panel_red_bg', 'notif_red'), ('score_panel_blue_bg', 'notif_blue'),
                        ('notification_black', 'notif_ink')):
        write(os.path.join(OUT, 'materials', 'hud', stock + '.vmt'), HUD_VMT % ours)


def prune_textures(protect=None, refs_from=()):
    """Drop the textures nothing refers to (art the layouts no longer use): every .res, the scheme, the scripts and
    the material overrides are searched for rk/ paths, and the materials of those for the textures they draw on
    besides their own (the menu video's second part is its material's detail texture); refs_from: more files to
    search (the player's own in the HUD in place, which may draw on its textures). Only the HUD's own files go:
    protect, the player's files there (paths in OUT), each of a texture's two files on its own; None works them out
    (owned_files). A build makes its parts in a stage of their own (outputs_in), so main passes none."""
    if protect is None:
        protect = owned_files(OUT, BUILT, parts=HUD_PARTS)[1]
    protect = {_key(r) for r in protect}
    rk = os.path.join(OUT, 'materials', 'vgui', 'replay', 'thumbnails', 'rk')
    refs = set()
    pat = re.compile(r'replay/thumbnails/rk/([\w/]+)', re.I)
    # the HUD's parts only (the lists beside them, rk_built.txt, rk_report.txt..., name textures without using them),
    # every folder of them read (a folder that cannot be read stops it: a texture it uses would go)
    files = list(refs_from)
    for top in [os.path.join(OUT, e) for e in HUD_PARTS if os.path.isdir(os.path.join(OUT, e))]:   # (info.vdf: a file)
        for dirpath, _, names in os.walk(top, onerror=_raise):
            rel = os.path.relpath(dirpath, OUT).replace('\\', '/')
            if not rel.startswith('materials/vgui/replay/thumbnails/rk'):
                files += [os.path.join(dirpath, fn) for fn in names if fn.endswith(('.res', '.txt', '.vmt'))]
    for path in files:
        refs.update(m.lower() for m in pat.findall(open(path, encoding='utf-8', errors='replace').read()))
    for name in list(refs):
        vmt = os.path.join(rk, name + '.vmt')
        if os.path.isfile(vmt):
            refs.update(m.lower() for m in pat.findall(open(vmt, encoding='utf-8', errors='replace').read()))
    dropped = 0
    for dirpath, _, names in (os.walk(rk, onerror=_raise) if os.path.isdir(rk) else ()):
        for fn in names:
            if not fn.endswith('.vtf'):
                continue
            name = os.path.relpath(os.path.join(dirpath, fn[:-4]), rk).replace('\\', '/').lower()
            if name not in refs:
                gone = False
                for ext in ('.vtf', '.vmt'):
                    p = os.path.join(dirpath, fn[:-4] + ext)
                    if os.path.exists(p) and _key(os.path.relpath(p, OUT)) not in protect:
                        os.remove(p)
                        gone = True
                dropped += gone
    print(f'  unused textures dropped: {dropped}')


CREDIT = '// The Reaper HUD - made by Ingalther. Licence: CC BY-NC-SA 4.0 (credit required, no selling).\n'


def video_info():
    """tools/video.py's account of the menu video (video/menu_video.json) with its texture files, or None when
    there is none: the loop in one texture (mm_video.vtf) or split over two or three (mm_video, _b, _c), where the
    game reads them (RK_DIR), which the build leaves in place (kept_files)."""
    if not os.path.isfile(VIDEO_JSON):
        return None
    info = json.load(open(VIDEO_JSON, encoding='utf-8'))
    files = [os.path.join(RK_DIR, name + '.vtf') for name in VIDEO_PARTS[:info.get('parts', 1)]]
    if not all(os.path.isfile(f) for f in files):
        return None
    info['files'] = files
    return info


def kept_paths(video):
    """The files the build leaves as they are in the folders it otherwise makes afresh: the menu video's textures and
    the startup video. tools/video.py and tools/intro.py write them where the game reads them, so the HUD holds each
    once (tens of megabytes; they used to be copies of files in video/). Each new build takes them over (new_stage)."""
    files = list(video['files']) if video else []
    if os.path.isfile(INTRO):
        files.append(INTRO)
    return [os.path.abspath(f) for f in files]


def kept_files(video):
    """kept_paths, as compared."""
    return {_abs_key(f) for f in kept_paths(video)}


HOLD = 'rk_hold'   # in the project folder: the player's files from the HUD's parts while they are swapped (hold_theirs),
                   # each time in a folder of its own: build_1, build_2... in the order they are made (_next_hold)


def _hold_number(name):
    """n for a hold named build_<n> (_next_hold: ASCII digits, no leading zero), None for any other name."""
    rest = name[len('build_'):] if name.startswith('build_') else ''
    return int(rest) if rest.isascii() and rest.isdigit() and rest[0] != '0' and len(rest) <= 9 else None


def _next_hold(top):
    """The path for a new hold in top (HOLD): build_ and one past the highest number there, never one in use, so
    the holds are put back in the order they were made (_holds)."""
    names = os.listdir(top) if os.path.isdir(top) else []
    n = max((_hold_number(x) or 0 for x in names), default=0) + 1
    while os.path.lexists(os.path.join(top, f'build_{n}')):
        n += 1
    return os.path.join(top, f'build_{n}')


def _holds(top):
    """The holds in top (HOLD), oldest first: any an older updater left (other build_* names, in order with their
    numbers read as numbers), then build_1, build_2... by number."""
    names = [n for n in (os.listdir(top) if os.path.isdir(top) else [])
             if n.startswith('build_') and os.path.isdir(os.path.join(top, n))]
    natural = lambda n: [int(t) if t.isdigit() else t for t in re.split(r'([0-9]+)', n)]
    return (sorted((n for n in names if _hold_number(n) is None), key=natural)
            + sorted((n for n in names if _hold_number(n) is not None), key=_hold_number))


def _held_elsewhere(base):
    """The places (paths in the HUD's folders, as compared) of what waits in the holds other than base: older ones,
    not settled yet (restore_held: a newer version of one of them waits for it)."""
    top, out = os.path.join(OUT, HOLD), set()
    for run in _holds(top):
        h = os.path.join(top, run)
        if base and _abs_key(h) == _abs_key(base):
            continue
        try:
            out |= {_key(r.rstrip('/')) for r in files_in(h) + empty_folders(h)}
        except OSError:
            pass
    return out


def _abs_key(path):
    return os.path.normcase(os.path.abspath(path))


def put_back_held():
    """Files of the player's that a build stopped halfway (the window closed, a power cut) left in HOLD go back first,
    as restore_held puts them back: the oldest hold first (_holds), and what one of them cannot settle waits for it in
    the newer ones, so a newer version of a file never takes a lower .rk_yours number than an older one."""
    top = os.path.join(OUT, HOLD)
    back, clashes, wait = [], [], set()
    for run in _holds(top):
        b, c = restore_held((os.path.join(top, run), None), wait)
        back, clashes = back + b, clashes + c
    if back or clashes:
        print(f'  put back {len(back) + len(clashes)} file(s) of yours an earlier build had held aside')
    if clashes:
        warn(f'{len(clashes)} file(s) or folder(s) of yours an earlier build had held aside were where the HUD has a '
             'file or folder now; they are kept beside it: ' + ', '.join(clashes[:5]) + (' ...' if len(clashes) > 5
                                                                                       else ''))


def hold_theirs(keep):
    """Before the HUD's parts in the project folder are swapped for a new build's (replace_parts): the player's own
    files in them (owned_files with the BUILT list: every file the last build did not make, at any depth, under any
    name, and every link, moved as itself), and the folders in them with nothing in them (path and '/'), are moved into
    a folder of this build's own in HOLD, so the parts hold only the HUD's files when they move; restore_held puts them
    back. The videos in `keep`
    stay where they are. All or nothing: when one cannot be moved (a program holds it open), those moved go back and
    OSError is raised; so is one when the list or a folder cannot be read. Returns ((that folder, the paths held),
    the HUD's files)."""
    put_back_held()
    hud, theirs = owned_files(OUT, BUILT, parts=HUD_PARTS)
    theirs = [rel for rel in theirs if _abs_key(os.path.join(OUT, *rel.split('/'))) not in keep]
    theirs += [d + '/' for d in empty_folders(OUT, HUD_PARTS)]   # a folder with nothing in it goes along too
    if not theirs:
        return (None, []), hud
    top = os.path.join(OUT, HOLD)
    os.makedirs(top, exist_ok=True)
    base = _next_hold(top)   # its own: a file another build could not put back stays apart
    os.mkdir(base)
    held = []
    try:
        for rel in theirs:
            to = os.path.join(base, *rel.rstrip('/').split('/'))
            os.makedirs(os.path.dirname(to), exist_ok=True)
            os.rename(os.path.join(OUT, *rel.rstrip('/').split('/')), to)
            held.append(rel)
    except OSError:
        restore_held((base, held))
        raise
    return (base, held), hud


_HELD_LEFT = {}   # what restore_held could not put back in this update: where it waits in HOLD (as compared) -> what
                  # to say. Said once, after the last try (say_held): put_back_held tries twice in an update (at the
                  # start, and again before the player's files are held aside), and a later try that puts it back takes
                  # it off; the next update tries again and says it again while it is still held


def restore_held(held, wait=None):
    """The player's files held aside (hold_theirs) back where they were, and their folders with nothing in them (path
    and '/'). One whose place the HUD has a file of its own in now is kept beside it as <name>.rk_yours
    (owner.backup_name: one past the highest number there), as an install keeps one; so is a folder of the player's
    on the way to one, where the HUD has a file (or a link) now: whole, in one rename (one new name for all that is in
    it, never two); nothing is ever put into a link. held: (the folder in HOLD they are in, those paths; None: all that
    is in it, left by a build that was stopped). First all whose place is free, then the others, so a name given out
    sees every number there. One that cannot be moved back, or given its name (a folder that cannot be listed), stays
    safe in HOLD for the next build, with all in it, and is reported once, after the update's last try (_HELD_LEFT,
    say_held). wait: places (paths in the HUD's folders, as compared) an older hold could not settle; one of this hold
    that would be kept beside one of them under a new name waits in HOLD for it (an older version first, so the newest
    has the highest number); what this hold cannot settle is added to it. Returns (those put back, those kept under a
    new name)."""
    base, held = held
    wait = set() if wait is None else wait
    older = set(wait)   # (what this hold leaves is for the newer ones)
    if base is None:
        return [], []
    if held is None:
        held = files_in(base) + [d + '/' for d in empty_folders(base)] if os.path.isdir(base) else []
    back, clashes, later = [], [], []

    def path(root, rel):
        return os.path.join(root, *rel.rstrip('/').split('/'))

    def in_way(p):   # a file of the HUD's where a folder of the player's was, or a link: never written into
        return os.path.lexists(p) and (_link_or_unknown(p) or not os.path.isdir(p))

    def blocked(rel):   # a folder on its way is in the way now
        parts = rel.rstrip('/').split('/')
        return any(in_way(path(OUT, '/'.join(parts[:i]))) for i in range(1, len(parts)))

    stay = set()   # what could not be put back: kept in HOLD as it is, empty folders too (not taken for leftovers)

    def kept(src, text):   # stays in HOLD; said as the update ends, once however many times it was tried
        k = os.path.normcase(os.path.normpath(src))
        stay.add(k)
        _HELD_LEFT[k] = text

    def moved(src):   # out of HOLD: what an earlier try in this update could not put back of it is not said
        k = os.path.normcase(os.path.normpath(src))
        for left in [n for n in _HELD_LEFT if n == k or n.startswith(k + os.sep)]:
            del _HELD_LEFT[left]

    def unsettled(place):   # this place stays for a newer hold to wait for
        wait.add(_key(place.rstrip('/')))

    def waits(place):   # an older hold has not settled this place, or one in it or on its way
        k = _key(place.rstrip('/'))
        return any(k == w or k.startswith(w + '/') or w.startswith(k + '/') for w in older)

    def wait_for_older(src, place):
        unsettled(place)
        kept(src, f'{place} of yours waits in {src}: an older one held aside for that place is put back first (the '
                  'newest keeps the highest number), and the next update puts it back')

    for rel in held:   # first all whose place is free (a .rk_yours of an earlier clash goes back as it was)
        src, dst = path(base, rel), path(OUT, rel)
        if not os.path.lexists(src):
            continue
        if rel.endswith('/') and not blocked(rel) and os.path.isdir(dst) and not _link_or_unknown(dst):
            back.append(rel)   # that folder is there already (and not by way of a link)
            moved(src)
            continue
        if os.path.lexists(dst) or blocked(rel):
            later.append(rel)
            continue
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.rename(src, dst)
            back.append(rel)
            moved(src)
        except OSError as e:
            unsettled(rel)
            kept(src, f'a file of yours could not be put back to {rel} ({e}); it is safe in {src}, and the next '
                      'update puts it back')
    done = set()   # folders of the player's on the way to others, moved (or kept in HOLD) whole: as compared
    for rel in later:
        parts = rel.rstrip('/').split('/')
        way = next((i for i in range(1, len(parts)) if in_way(path(OUT, '/'.join(parts[:i])))), None)
        if way is not None:   # a folder on its way that a file of the HUD's takes now: that folder is kept beside the
            # file, whole, in one rename (all that is in it under one name, or none of it: a file in it held open, or a
            # name that cannot be given, keeps all of it in HOLD for the next update, never split over two names)
            folder = '/'.join(parts[:way])
            if _key(folder) in done:
                continue
            done.add(_key(folder))
            src = path(base, folder)
            if waits(folder):
                wait_for_older(src, folder)
                continue
            try:
                to = owner.backup_name(path(OUT, folder) + '.rk_yours')
                os.rename(src, to)
                clashes.append(os.path.relpath(to, OUT).replace(os.sep, '/') + '/')
                moved(src)
            except OSError as e:
                unsettled(folder)
                kept(src, f'a folder of yours could not be put back to {folder} ({e}); it is safe in {src}, and the '
                          'next update puts it back')
            continue
        src, dst = path(base, rel), path(OUT, rel)
        if waits(rel):
            wait_for_older(src, rel)
            continue
        try:   # its own place is taken: beside it, one past the highest number there (owner.backup_name; a folder
            # that cannot be listed gives no name, and it stays held)
            to = owner.backup_name(dst + '.rk_yours')
            os.rename(src, to)
            clashes.append(os.path.relpath(to, OUT).replace(os.sep, '/') + ('/' if rel.endswith('/') else ''))
            moved(src)
        except OSError as e:
            unsettled(rel)
            kept(src, f'a file of yours could not be put back to {rel} ({e}); it is safe in {src}, and the next '
                      'update puts it back')
    for folder in _folders_in(base) + [os.path.join(OUT, HOLD)]:   # the folders left empty, HOLD with them
        f = os.path.normcase(os.path.normpath(folder))
        if any(f == k or f.startswith(k + os.sep) for k in stay):   # but not what is kept in HOLD, nor what is in it
            continue
        try:
            os.rmdir(folder)
        except OSError:
            pass
    return back, clashes


# A build makes the HUD's parts afresh in STAGE (outputs_in), and only a whole, checked build replaces the parts in
# place (replace_parts): a file held open, a full disk or a game update the build does not know yet leave the HUD in
# place as it was, never half deleted.
STAGE = 'rk_build_new'        # in the project folder: the new build's parts until they are swapped in
SWAP_OLD = 'rk_build_old'     # the parts in place before, while they are swapped (swap_parts)
SWAP_DONE = 'rk_build_done'   # the same once all are swapped: the old parts, to be deleted
NEEDED = ('info.vdf', 'scripts/hudlayout.res', 'resource/clientscheme.res', 'resource/ui/mainmenuoverride.res')


def _rename(src, dst, tries=6):
    """os.rename, tried again for a moment when a program holds a file open for a short while (an antivirus scanning
    a file just written)."""
    for n in range(tries):
        try:
            return os.rename(src, dst)
        except PermissionError:
            if n == tries - 1:
                raise
            time.sleep(0.25 * (n + 1))


THEIRS = 'rk_theirs'   # in SWAP_OLD: what of the player's recover_parts takes out of the new parts, kept with the swap
                       # it belongs to until all the old parts are back (a try that stops carries on with it next time)
EARLIER = 'rk_theirs_earlier'   # in SWAP_OLD too: what an earlier try held, when a later one finds a path of it again


def _theirs_in(root, entry, made, hud):
    """What of the player's is in a new part that recover_parts takes out (root/entry), as paths relative to root with
    '/', a folder's ending in '/'. A file is the HUD's when the new build's list names it (made, as compared); a
    folder is the HUD's when the list names a file in it, at any depth (hud: those folders, as compared), and is
    looked into. Any other folder is the player's with all that is in it, empty or not (also at a path the list names
    as a file, and a part's own folder: a list of files makes no folder the HUD's), and is one entry, to be moved in
    one rename: never split. A link (is_link: a symbolic link, a junction) is one entry, never looked into or
    followed: what it points to is somewhere else. OSError when a folder cannot be read."""
    full = os.path.join(root, entry)
    if is_link(full):
        return [entry]
    if not os.path.isdir(full):   # a part that is one file (info.vdf)
        return [] if _key(entry) in made else [entry]
    if _key(entry) not in hud:   # no file of the new build's in it: the player's, whole
        return [entry + '/']
    out = []

    def look(rel):
        with os.scandir(os.path.join(root, *rel.split('/'))) as it:
            found = sorted(it, key=lambda e: e.name)
        for e in found:
            r = rel + '/' + e.name
            if is_link(e.path):
                out.append(r)
            elif e.is_dir(follow_symlinks=False):
                if _key(r) in hud:
                    look(r)
                else:
                    out.append(r + '/')
            elif _key(r) not in made:
                out.append(r)
    look(entry)
    return out


def _free_in(hold, rel):
    """rel's place in hold is free: nothing there, and every folder on the way a folder (not a file, not a link) or
    not there yet."""
    parts = rel.rstrip('/').split('/')
    way = [hold] + [os.path.join(hold, *parts[:i]) for i in range(1, len(parts))]
    return not os.path.lexists(os.path.join(hold, *parts)) and not any(
        os.path.lexists(p) and (_link_or_unknown(p) or not os.path.isdir(p)) for p in way)


def _hold_one(src, hold, rel):
    """src into hold at rel (the folders on the way made as needed), in one rename. False when its place there is
    taken (_free_in): nothing is moved then. When the rename fails (OSError), the folders it made on the way go again,
    so none of them is left to be taken for an empty folder of the player's."""
    if not _free_in(hold, rel):
        return False
    parts = rel.rstrip('/').split('/')
    way = [hold] + [os.path.join(hold, *parts[:i]) for i in range(1, len(parts))]
    new = [p for p in way if not os.path.lexists(p)]
    try:
        for p in new:
            os.mkdir(p)
        os.rename(src, os.path.join(hold, *parts))
    except OSError:
        for p in reversed(new):
            try:
                os.rmdir(p)
            except OSError:
                pass
        raise
    return True


def _prune_way(hold, hud):
    """The folders in hold that were made only on the way to what is in it (the HUD's folders: hud, as compared) and
    have nothing in them: a try that stopped between making one and the rename left it. Taken away, hold too when
    nothing is left in it; never a folder of the player's (none of them is one of the HUD's), never a link."""
    for d in _folders_in(hold):
        rel = os.path.relpath(d, hold).replace(os.sep, '/')
        if rel != '.' and _key(rel) not in hud:
            continue
        try:
            os.rmdir(d)   # only when empty
        except OSError:
            pass


def _theirs_held(old):
    """The folders in SWAP_OLD that hold what of the player's recover_parts took out: the earlier ones (EARLIER,
    EARLIER2...), oldest first, then THEIRS."""
    base = os.path.join(old, EARLIER)
    earlier = []
    for n in os.listdir(old) if os.path.isdir(old) else []:
        number = owner.backup_number(base, os.path.join(old, n))
        if number is not None:
            earlier.append((number, os.path.join(old, n)))
    return [p for _, p in sorted(earlier)] + [p for p in [os.path.join(old, THEIRS)] if os.path.lexists(p)]


def recover_parts():
    """Puts right what a build stopped halfway (the window closed, a power cut) left of the HUD's parts, before anything
    else: a new build not swapped in yet (STAGE) is deleted; parts swapped in part of the way (SWAP_OLD) go back to the
    old ones (what of the player's is in a new part goes into HOLD for put_back_held first: _theirs_in);
    parts swapped in whole (SWAP_DONE) stay, their list (BUILT, kept in STAGE until then) goes in place, and the old
    ones are deleted. Raises OSError when a part cannot be moved back (all stays as it is, for the next try)."""
    stage, old, done = (os.path.join(OUT, n) for n in (STAGE, SWAP_OLD, SWAP_DONE))
    if os.path.isdir(done):
        if os.path.isfile(os.path.join(stage, BUILT)):
            os.replace(os.path.join(stage, BUILT), os.path.join(OUT, BUILT))
        owner.delete_tree(done)
        print('  finished an earlier update that stopped once the new HUD was in place')
    elif os.path.isdir(old):
        # the new build's own files (its list, kept in STAGE): anything else in a new part (a file of the player's an
        # older updater put back there, or one put there since, a folder of theirs whole, a link) is held first and
        # goes back into the old part. It waits in SWAP_OLD/THEIRS, with this swap: a try that stops (a file held
        # open) carries on with the same folder next time, so a folder of the player's is never split over two holds,
        # and only once all the old parts are back does it go to HOLD, in one rename
        made = _listed(os.path.join(stage, BUILT), whole=True) or set()
        hud = {'/'.join(m.split('/')[:i]) for m in made for i in range(1, m.count('/') + 1)}
        theirs, top = os.path.join(old, THEIRS), os.path.join(OUT, HOLD)
        todo = {entry: _theirs_in(OUT, entry, made, hud) for entry in HUD_PARTS
                if os.path.lexists(os.path.join(old, entry)) and os.path.lexists(os.path.join(OUT, entry))}
        if any(not _free_in(theirs, rel) for rels in todo.values() for rel in rels):
            # a path an earlier try held is in a new part again (put there since): what that try held stays together
            # as it is (EARLIER), and all this one holds goes together into a THEIRS of its own; neither is moved over
            # the other, nor split between the two
            _rename(theirs, free_name(os.path.join(old, EARLIER)))
        for entry in HUD_PARTS:
            aside, cur = os.path.join(old, entry), os.path.join(OUT, entry)
            if not os.path.lexists(aside):
                continue
            if os.path.lexists(cur):   # the new part, swapped in already: out of the way, with the rest of the stage
                for rel in todo.get(entry, []):
                    src = os.path.join(OUT, *rel.rstrip('/').split('/'))
                    if not _hold_one(src, theirs, rel):   # (put there since this try began: the next one sees it)
                        raise OSError(f'{src} could not be held aside: its place in {theirs} was taken')
                if os.path.lexists(cur):
                    os.makedirs(stage, exist_ok=True)
                    _rename(cur, free_name(os.path.join(stage, entry)))
            _rename(aside, cur)
        for held in _theirs_held(old):   # all the old parts back: the player's go to HOLD, the earliest first, each
            _prune_way(held, hud)        # in one rename, for put_back_held (numbered in that order: _next_hold)
            if os.path.lexists(held):
                os.makedirs(top, exist_ok=True)
                _rename(held, _next_hold(top))
        os.rmdir(old)
        print('  put back the HUD an earlier update had left halfway')
    if os.path.lexists(stage):
        owner.delete_tree(stage)
    for left in (stage, done):
        if os.path.lexists(left):
            warn(f'{left} could not be deleted in full (a program has a file in it open); it holds only the HUD\'s '
                 'own files, and the next update deletes it')


def new_stage(keep):
    """STAGE, empty, for the new build's parts (outputs_in), with the files the build keeps (kept_paths) in it as they
    are: hard links (the same file, no copy), copies where a link cannot be made."""
    stage = os.path.join(OUT, STAGE)
    if os.path.lexists(stage):
        owner.delete_tree(stage, must=True)
    os.makedirs(stage)
    try:
        for path in keep:
            to = os.path.join(stage, os.path.relpath(path, OUT))
            os.makedirs(os.path.dirname(to), exist_ok=True)
            try:
                os.link(path, to)
            except OSError:
                shutil.copy2(path, to)
    except OSError:
        owner.delete_tree(stage)
        raise
    return stage


@contextlib.contextmanager
def outputs_in(stage):
    """Everything the build writes goes into stage while this lasts: OUT and the paths made from it (RK_DIR, INTRO)
    name the stage's; the sources (the music, the video's account, tools/) stay the project folder's."""
    global OUT, RK_DIR, INTRO
    saved = OUT, RK_DIR, INTRO
    OUT = stage
    RK_DIR = os.path.join(stage, 'materials', 'vgui', 'replay', 'thumbnails', 'rk')
    INTRO = os.path.join(stage, 'media', 'valve.webm')
    try:
        yield
    finally:
        OUT, RK_DIR, INTRO = saved


def check_stage(stage):
    """The new build is whole enough to be the HUD: the files the game cannot do without are there (RuntimeError
    names those that are not)."""
    missing = [rel for rel in NEEDED if not os.path.isfile(os.path.join(stage, *rel.split('/')))]
    if missing:
        raise RuntimeError(f'the new build has no {", ".join(missing)}')


def swap_parts(stage):
    """The new parts (STAGE) in place of the old ones, part by part: each old part renamed into SWAP_OLD, the new one
    renamed in. A folder moves whole or not at all (Windows refuses to rename one while a program holds a file in it
    open), and when one cannot be moved, the parts moved so far go back: the HUD in place is the old one, whole.
    OSError then, with left_at ([(where a part is, where it belongs)]) when one could not be put back. Returns what
    it moved, for undo_swap."""
    os.makedirs(os.path.join(OUT, SWAP_OLD))
    done = []
    try:
        for entry in HUD_PARTS:
            cur, new = os.path.join(OUT, entry), os.path.join(stage, entry)
            had = os.path.lexists(cur)
            if had:
                _rename(cur, os.path.join(OUT, SWAP_OLD, entry))
            done.append([entry, had, False])
            if os.path.lexists(new):
                _rename(new, cur)
                done[-1][2] = True
    except OSError as e:
        left = undo_swap(stage, done)
        if left:
            e.left_at = left
        raise
    return done


def undo_swap(stage, done):
    """The parts swap_parts moved, back: the new ones into STAGE, the old ones in place. Returns those that could not be
    put back, [(where it is, where it belongs)] (recover_parts puts them back next time)."""
    old = os.path.join(OUT, SWAP_OLD)
    left = []
    for entry, had, placed in reversed(done):
        cur = os.path.join(OUT, entry)
        try:
            if placed:
                _rename(cur, os.path.join(stage, entry))
            if had:
                _rename(os.path.join(old, entry), cur)
        except OSError:
            if had and os.path.lexists(os.path.join(old, entry)):
                left.append((os.path.join(old, entry), cur))
    try:
        os.rmdir(old)
    except OSError:
        pass
    return left


def replace_parts(stage, keep):
    """The new build (STAGE) in place of the HUD's parts in the project folder, the player's files carried over. Its list
    of the HUD's files is written beside it first (it replaces BUILT only once the new parts are in place), the
    player's files are held aside (hold_theirs), the parts swapped (swap_parts); once all are in place, SWAP_OLD is
    renamed SWAP_DONE (from there on an update stopped halfway is finished by recover_parts, not undone), the list goes
    in place, the player's files come back (restore_held) and the old parts are deleted. Raises OSError when the HUD in
    place could not be replaced: it is the old one then, whole, with the player's files (left_at: parts that could not
    be put back). Returns (the player's files put back, those kept as .rk_yours)."""
    import picks
    picks.write_store(os.path.join(stage, BUILT), '\n'.join(sorted(part_files(stage, HUD_PARTS))) + '\n')
    held, _ = hold_theirs(keep)
    try:
        done = swap_parts(stage)
        try:   # the point from which the new HUD stays
            _rename(os.path.join(OUT, SWAP_OLD), os.path.join(OUT, SWAP_DONE))
        except OSError as e:
            left = undo_swap(stage, done)
            if left:
                e.left_at = left
            raise
    except OSError as e:
        if getattr(e, 'left_at', None):   # not all of the old HUD is back: the player's files wait in HOLD (out of
            e.held_at = held               # the new parts, which recover_parts takes out) for put_back_held
        else:
            restore_held(held)   # into the old parts, in place again
        raise
    listed = True
    try:
        os.replace(os.path.join(stage, BUILT), os.path.join(OUT, BUILT))
    except OSError as e:   # SWAP_DONE stays: the next update's recover_parts puts the list in place
        listed = False
        warn(f'{os.path.join(OUT, BUILT)} could not be updated ({e}); the next update puts the new one in place')
    back, clashes = restore_held(held, _held_elsewhere(held[0]))   # (the newest: it waits for older ones, if any)
    if listed:
        for left in (os.path.join(OUT, SWAP_DONE), stage):
            owner.delete_tree(left)
            if os.path.lexists(left):
                warn(f'{left} could not be deleted in full (a program has a file in it open); it holds only the '
                     'HUD\'s own files, and the next update deletes it')
    return back, clashes


def video_vmt(base, fps, frames=None, parts=1, detail=None, first=None):
    """The menu video's material. A loop in one texture: base played by the AnimatedTexture proxy. A loop split over
    `parts` textures of `frames` frames each: the material works out where in the loop the game's clock is (its
    frame L, from CurrentTime) and from that one number both the frame each texture shows and which part is on
    screen. So the switch from one part to the next falls exactly on the frame where the part ends: with the
    AnimatedTexture proxy running the frames and a separate clock test running the switch, the two disagreed when
    the clock landed within a rounding error of a switch, and a frame from 3.7 s away flashed up.
    detail: the second part, as the detail texture (detail blend mode 3: shows the base at blend factor 0, the
    detail at 1), shown from frame `frames` on. first: this material shows only from loop frame `first` on ($alpha:
    the third part, over the other two)."""
    t = 'vgui/replay/thumbnails/rk/'
    keys = [('$basetexture', t + base)]
    if detail:
        keys += [('$detail', t + detail), ('$detailscale', '1'), ('$detailblendmode', '3'),
                 ('$detailblendfactor', '0')]
    if first:
        keys += [('$translucent', '1'), ('$alpha', '0')]
    keys += [('$vertexcolor', '1'), ('$vertexalpha', '1'), ('$no_fullbright', '1'), ('$ignorez', '1')]
    split = parts > 1
    if split:
        # float vars ("0.0", so the math proxies keep them as floats); "1" and "0" stay ints, as LessOrEqual copies
        # whichever it picks into the switch
        keys += [('$t', '0.0'), ('$fps', '%.6f' % fps), ('$tf', '0.0'), ('$l', '0.0'), ('$one', '1'), ('$zero', '0')]
        if detail:
            keys += [('$b0', '%d.0' % frames), ('$lb', '0.0')]
        if first:
            keys += [('$c0', '%d.0' % first), ('$lc', '0.0')]
    out = '"UnlitGeneric"\n{\n' + ''.join(f'\t"{k}"\t"{v}"\n' for k, v in keys) + '\t"Proxies"\n\t{\n'

    def proxy(name, **kw):
        return f'\t\t"{name}"\n\t\t{{\n' + ''.join(f'\t\t\t"{k}"\t"{v}"\n' for k, v in kw.items()) + '\t\t}\n'
    if not split:
        out += proxy('AnimatedTexture', animatedtexturevar='$basetexture', animatedtextureframenumvar='$frame',
                     animatedtextureframerate='%g' % fps)
        return out + '\t}\n}\n'
    last = str(frames - 1)
    # L: the clock in frames, wrapped to the loop's length (an exact number of frames)
    out += proxy('CurrentTime', resultVar='$t')
    out += proxy('Multiply', srcVar1='$t', srcVar2='$fps', resultVar='$tf')
    out += proxy('WrapMinMax', srcVar1='$tf', minVal='0', maxVal=str(frames * parts), resultVar='$l')
    if first:  # the third part: frame L - first, shown once L reaches first
        out += proxy('Subtract', srcVar1='$l', srcVar2='$c0', resultVar='$lc')
        out += proxy('Clamp', srcVar1='$lc', min='0', max=last, resultVar='$frame')
        out += proxy('LessOrEqual', srcVar1='$c0', srcVar2='$l', lessEqualVar='$one', greaterVar='$zero',
                     resultVar='$alpha')
        return out + '\t}\n}\n'
    # the first part: frame L; the second: frame L - frames, faded in once L reaches frames (from then on the first
    # rests on its last frame, under the second; from the third part's start the second does, under the third)
    out += proxy('Clamp', srcVar1='$l', min='0', max=last, resultVar='$frame')
    if detail:
        out += proxy('Subtract', srcVar1='$l', srcVar2='$b0', resultVar='$lb')
        out += proxy('Clamp', srcVar1='$lb', min='0', max=last, resultVar='$detailframe')
        out += proxy('LessOrEqual', srcVar1='$b0', srcVar2='$l', lessEqualVar='$one', greaterVar='$zero',
                     resultVar='$detailblendfactor')
    return out + '\t}\n}\n'


GAME_MENU_ENTRY = '''
\t// The Reaper HUD: the main menu video's third part (resource/ui/mainmenuoverride.res, RK_MenuVideo). It is no
\t// button: listed here only at the menu, the game hides it in a game, as it hides the Background, so the ESC menu
\t// over a match shows the match
\t"RK_MenuVideo"
\t{
\t\t"label"\t\t\t""
\t\t"command"\t\t"engine echo"
\t\t"OnlyAtMenu"\t"1"
\t}
'''


def game_menu(work):
    """resource/gamemenu.res: the game's own (its main menu entries) with RK_MenuVideo added, a panel of ours that
    the main menu then shows only at the menu (CHudMainMenuOverride: an entry with OnlyAtMenu is hidden in a game
    or a replay). Only with a video in three parts, whose third part that panel plays (menu.mainmenu)."""
    src = os.path.join(work, 'resource', 'gamemenu.res')
    if menu.VIDEO_PARTS != 3 or not os.path.isfile(src):
        return
    text = open(src, encoding='utf-8', errors='replace').read().rstrip()
    assert text.endswith('}'), 'resource/gamemenu.res: no closing brace'
    write(os.path.join(OUT, 'resource', 'gamemenu.res'), text[:-1].rstrip() + '\n' + GAME_MENU_ENTRY + '}\n')


def menu_video():
    """Puts the menu video (made by tools/video.py) in place as the materials behind the main menu, played on a
    loop at the frame rate tools/video.py wrote next to it. One texture: mm_video, played by the AnimatedTexture
    proxy. Split over two or three: mm_video plays the first and the second (its detail texture, mm_video_b); with
    three, mm_video_c is the third, shown over them (on a panel of ours that the game hides in a game,
    menu.mainmenu and game_menu); video_vmt has how. The textures are already in place (tools/video.py writes them
    there and the build keeps them, kept_files): this writes their materials."""
    info = video_info()
    if info is None:
        return
    parts, fps, frames = info['parts'], info['fps'], info['frames']
    write(os.path.join(RK_DIR, 'mm_video.vmt'), video_vmt('mm_video', fps, frames, parts,
                                                          detail='mm_video_b' if parts > 1 else None))
    if parts == 3:
        write(os.path.join(RK_DIR, 'mm_video_c.vmt'), video_vmt('mm_video_c', fps, frames, parts, first=2 * frames))
    print(f"  menu video: {parts} x {frames} frames at {fps:g} fps ({frames * parts / fps:g} s) behind the main menu")
    loading_still()


def intro_video():
    """The game's startup video: media/valve.webm (tools/intro.py writes it there and the build keeps it,
    kept_files), which the game plays instead of its own (tf/media/startupvids.txt names media/valve.bik, and the
    64-bit game plays the WebM beside it, hl2/media/valve.webm; a tf/custom folder's comes first)."""
    if not os.path.isfile(INTRO):
        return
    # the list naming it outright, so the game finds ours whether it looks up the WebM by the .bik's name or beside
    # the .bik it found. A plain list of files: no credit line, which the game would take for a file
    with open(os.path.join(OUT, 'media', 'startupvids.txt'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('media/valve.webm\n')
    print(f'  startup video: media/valve.webm ({os.path.getsize(INTRO) / 2 ** 20:.1f} MB)')


def loading_still():
    """The loading screens (the game starting, a map loading) cannot move: they show the console background the
    chapterbackgrounds file names, here a frame of the menu video under the menu's own shade, so loading and menu
    look alike."""
    if not os.path.isfile(STILL):
        return
    img = np.asarray(Image.open(STILL).convert('RGB').resize((2048, 1024), Image.LANCZOS), np.float32)
    alpha = np.interp(np.linspace(0, 1, img.shape[1]), [0, 0.32, 0.6, 1], [0.62, 0.52, 0.25, 0.10])[None, :, None]
    img = img * (1 - alpha) + np.array(build_art.INK, np.float32) * alpha
    wide = Image.fromarray(np.clip(np.rint(img), 0, 255).astype(np.uint8), 'RGB')
    out = build_art.Out(OUT)
    out.console('background_reaper_video_widescreen', wide)
    out.console('background_reaper_video', build_art.for_43(wide))


def game_tracks():
    """The game's menu music: every sound/ui/.../gamestartup*.mp3 or .wav in its sound VPKs and loose sound folders.
    The holidays have their own, as wav (gamestartup_halloween...), and the game plays those while one is on."""
    pat = re.compile(r'sound/ui/(?:[^/]+/)*gamestartup[^/]*\.(?:mp3|wav)')
    names = set()
    for pak in ('tf2_sound_misc', '../hl2/hl2_sound_misc'):
        path = os.path.join(vpk.TF, pak + '_dir.vpk')
        if os.path.isfile(path):
            names |= {k for k in vpk.read_vpk(path)[0] if pat.fullmatch(k)}
    for base in (vpk.TF, os.path.join(vpk.TF, '..', 'hl2')):
        top = os.path.join(base, 'sound', 'ui')
        for dirpath, _, files in os.walk(top):
            for f in files:
                rel = 'sound/ui/' + os.path.relpath(os.path.join(dirpath, f), top).replace('\\', '/').lower()
                if pat.fullmatch(rel):
                    names.add(rel)
    return names


def menu_music():
    """TF2 plays one of sound/ui/gamestartup*.mp3 at random when the main menu first loads, or a holiday's own wav
    while a holiday is on. With music/menu.mp3 (and music/menu.wav, the same music as ADPCM for the wav ones) in the
    project, every one of the game's tracks is replaced by it, so the HUD's music is the one that plays. Each is a
    hard link to the one file (a copy where links are not possible). Needs the game's files (an update.bat build);
    not in git (.gitignore), since the game's list of tracks can change with an update."""
    if not os.path.isfile(MUSIC):
        return
    if not os.path.isfile(os.path.join(vpk.TF, 'tf2_misc_dir.vpk')):
        print("  menu music: no game files here, so it is left out")
        return
    names = game_tracks()
    if not any(n.endswith('.mp3') for n in names):  # not where they used to be: cover the usual names
        names |= {f'sound/ui/gamestartup{i}.mp3' for i in range(1, 41)}
        print("  menu music: the game's own tracks were not found; using the usual names")
    wav = MUSIC[:-4] + '.wav'
    done = {'mp3': 0, 'wav': 0}
    for name in sorted(names):
        ext = name.rsplit('.', 1)[1]
        src = MUSIC if ext == 'mp3' else wav
        if not os.path.isfile(src):
            continue
        dst = os.path.join(OUT, *name.split('/'))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy(src, dst)
        done[ext] += 1
    holiday = sorted(n.rsplit('/', 1)[1] for n in names if n.endswith('.wav'))
    print(f"  menu music: in place of the game's {done['mp3']} tracks and {done['wav']} holiday tracks"
          + (f" ({', '.join(holiday)})" if holiday else ''))


WARNINGS = []                       # this build's warnings (warn), kept in WARNINGS_FILE for tools/doctor.py's report
WARNINGS_FILE = 'rk_warnings.txt'


def warn(text):
    print('  WARNING: ' + text)
    WARNINGS.append(text)


def say_held():
    """What of the player's restore_held could not put back in this update (_HELD_LEFT), said once each, after the
    last try (main, once the parts are swapped; keep_warnings, when the update ends before): only what is still in
    HOLD, and a folder for all that is in it."""
    left = [k for k in _HELD_LEFT if os.path.lexists(k)]
    for k in left:
        if not any(k.startswith(o + os.sep) for o in left):
            warn(_HELD_LEFT[k])
    _HELD_LEFT.clear()


def keep_warnings():
    """The build's warnings beside the HUD for the install check (rk_report.txt), or none left from an older build.
    What of the player's is still held aside and not said yet (say_held) is said first: an update that ends here."""
    import picks
    say_held()
    path = os.path.join(OUT, WARNINGS_FILE)
    try:   # never in the way of the message it follows (an update that stops says why on its own)
        if WARNINGS:
            picks.write_store(path, '\n'.join(WARNINGS) + '\n')
        elif os.path.isfile(path):
            os.remove(path)
    except OSError as e:
        print(f'  (the warnings could not be kept in {path}: {e})')


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if path.endswith(('.res', '.txt')) and not text.startswith('//'):
        text = CREDIT + text
    with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(text)


ANIMS = r'''// The Reaper HUD - health / ammo feedback (loaded before hudanimations_tf.txt, so these win)

// overheal: the card's glow in the team's colour (RK_HealthFlash, a team picture) breathes; the digits stay white.
// HEALTH BAR: PILLAR: its level in the column shows with the line on it, and the column's frame breathes too
event HudHealthBonusPulse
{
	Animate PlayerStatusHealthBonusImage	Alpha	"255"	Linear 0.0 0.0
	Animate RK_OverLight	Alpha	"255"	Linear 0.0 0.0
	Animate RK_OverLine	Alpha	"255"	Linear 0.0 0.0
	Animate RK_OverFrame	Alpha	"255"	Linear 0.0 0.35
	Animate RK_OverFrame	Alpha	"130"	Linear 0.35 0.45
	Animate PlayerStatusHealthValue		FgColor	"RK_Text"	Linear 0.0 0.0
	Animate RK_HealthFlash	Alpha	"150"	Linear 0.0 0.35
	Animate RK_HealthFlash	Alpha	"30"	Linear 0.35 0.45
	RunEvent HudHealthBonusPulseLoop	0.8
}
event HudHealthBonusPulseLoop
{
	RunEvent HudHealthBonusPulse 0.0
}
event HudHealthBonusPulseStop
{
	StopEvent HudHealthBonusPulse 0.0
	StopEvent HudHealthBonusPulseLoop 0.0
	Animate PlayerStatusHealthBonusImage	Alpha	"0"	Linear 0.0 0.0
	Animate RK_OverLight	Alpha	"0"	Linear 0.0 0.0
	Animate RK_OverLine	Alpha	"0"	Linear 0.0 0.0
	Animate RK_OverFrame	Alpha	"0"	Linear 0.0 0.0
	Animate PlayerStatusHealthValue		FgColor	"RK_Text"	Linear 0.0 0.0
	Animate RK_HealthFlash	Alpha	"0"	Linear 0.0 0.0
}

// low ammo: the digits flash amber, the card's hairline burns and LOW flickers over its label in the team's colour
// (RK_AmmoFlash)
event HudLowAmmoPulse
{
	Animate AmmoInClip		FgColor	"RK_Amber"	Linear 0.0 0.0
	Animate AmmoNoClip		FgColor	"RK_Amber"	Linear 0.0 0.0
	Animate RK_AmmoFlash	Alpha	"230"	Flicker 0.6 0.0 0.12
	Animate RK_AmmoFlash	Alpha	"40"	Linear 0.15 0.2
	Animate AmmoInClip		FgColor	"RK_Text"	Linear 0.2 0.15
	Animate AmmoNoClip		FgColor	"RK_Text"	Linear 0.2 0.15
	RunEvent HudLowAmmoPulseLoop	0.45
}
event HudLowAmmoPulseLoop
{
	RunEvent HudLowAmmoPulse 0.0
}
event HudLowAmmoPulseStop
{
	StopEvent HudLowAmmoPulse 0.0
	StopEvent HudLowAmmoPulseLoop 0.0
	Animate AmmoInClip		FgColor	"RK_Text"	Linear 0.0 0.0
	Animate AmmoNoClip		FgColor	"RK_Text"	Linear 0.0 0.0
	Animate RK_AmmoFlash	Alpha	"0"	Linear 0.0 0.0
}

// KOTH in a match: both times stand in one box in their teams' colours (ingame.patch_koth_timers). The stock events
// turned both to one tan, so neither said whose it was: the running time is bright, the other dim
event ActiveTimerHighlight
{
	Animate TimePanelValue	Alpha	"120"	Linear 0.0 0.1
	Animate TimePanelValue	Alpha	"255"	Linear 0.1 0.1
	Animate TimePanelValue	Alpha	"120"	Linear 0.3 0.1
	Animate TimePanelValue	Alpha	"255"	Linear 0.5 0.1
	Animate TimePanelValue	Alpha	"120"	Linear 0.7 0.1
	Animate TimePanelValue	Alpha	"255"	Linear 0.9 0.2
}
event ActiveTimerDim
{
	Animate TimePanelValue	Alpha	"@DIM"	Linear 0.0 0.4
}

// the plate under the timer box: stock's dark red is too dim on it
event OvertimeLabelPulseRed
{
	Animate	OvertimeLabel 	FgColor		"RK_Text"	Linear 0.0 0.3
	Animate	OvertimeLabel 	FgColor		"255 52 76 255"	Linear 0.3 0.3
	RunEvent OvertimeLabelPulseRed 0.6
}
event SuddenDeathLabelPulseRed
{
	Animate	SuddenDeathLabel 	FgColor		"RK_Text"	Linear 0.0 0.3
	Animate	SuddenDeathLabel 	FgColor		"255 52 76 255"	Linear 0.3 0.3
	RunEvent SuddenDeathLabelPulseRed 0.6
}

// the top strip's slots (ingame.patch_matchstatus): the stock events slid the dead panel and the respawn seconds
// 19-21 units down, past the bottom of our 20-unit slot; here they stay on it, the cross fading in
event TeamStatus_PlayerDead
{
	SetVisible DeathPanel  0 0
	SetVisible SkullPanel  1 0
	SetVisible respawntime  1 0
	Animate SkullPanel ypos 0 Linear 0 0
	Animate respawntime ypos 1 Linear 0 0
	Animate SkullPanel Alpha 0 Linear 0 0
	Animate SkullPanel Alpha 255 Flicker 0.7 0 0.35
}
event TeamStatus_PlayerAlive
{
	SetVisible DeathPanel  0 0
	SetVisible SkullPanel  0 0
	SetVisible respawntime 0 0
	Animate SkullPanel ypos 0 Linear 0 0
	Animate respawntime ypos 1 Linear 0 0
}

'''


ANIMS_HITMARKER = r'''
// hitmarker (your damage on an enemy). Restarted through its own event: re-running DamagedPlayer on
// every hit would stack its animations (the well-known hitmarker lag)
event DamagedPlayer
{
	StopEvent RK_HitmarkerFlash 0.0
	RunEvent RK_HitmarkerFlash 0.0
}
event RK_HitmarkerFlash
{
	Animate RK_Hitmarker	Alpha	"255"	Linear 0.0 0.0
	Animate RK_Hitmarker	Alpha	"0"		Linear 0.08 0.22
}
'''

ANIMS_MENU = r'''
// voice / build menus (HudMenu): slide in from the left on open, slide back out and fade on close.
// Sits higher than stock so its bottom (0. Exit) ends above the top of the chat box, even with a full chat
event MenuOpen
{
	StopEvent MenuClose 0.0
	Animate HudMenu ypos			"-107"		Linear 0.0 0.0
	Animate HudMenu xpos			"-40"		Linear 0.0 0.0
	Animate HudMenu xpos			"0"			Deaccel 0.0 0.18
	Animate HudMenu Alpha			"255"		Linear 0.0 0.12
	Animate HudMenu SelectionAlpha	"255"		Linear 0.0 0.12
	Animate HudMenu FgColor			"FgColor"	Linear 0.0 0.12
	Animate HudMenu MenuColor		"MenuColor"	Linear 0.0 0.12
	Animate HudMenu ItemColor		"ItemColor"	Linear 0.0 0.12
	Animate HudMenu TextScan		"1"			Linear 0.0 0.12
	Animate HudMenu Blur			"1"			Linear 0.0 0.01
}
event MenuClose
{
	Animate HudMenu xpos			"-40"		Accel 0.0 0.16
	Animate HudMenu Alpha			"0"			Linear 0.0 0.16
	Animate HudMenu SelectionAlpha	"0"			Linear 0.0 0.16
	Animate HudMenu FgColor			"0 0 0 0"	Linear 0.0 0.16
	Animate HudMenu MenuColor		"0 0 0 0"	Linear 0.0 0.16
	Animate HudMenu ItemColor		"0 0 0 0"	Linear 0.0 0.16
}

// the F4 box before a tournament match: under the "waiting for teams" box, which starts lower here (TOURNAMENT_Y)
event HudTournamentSetupPanelOpen
{
	Animate HudTournamentSetup	Position	"c-90 -70"	Linear 0.0 0.001
	Animate HudTournamentSetup	Position	"c-90 104"	Spline 0.001 0.2
}
event HudTournamentSetupPanelClose
{
	Animate HudTournamentSetup	Position	"c-90 104"	Linear 0.0 0.001
	Animate HudTournamentSetup	Position	"c-90 -70"	Spline 0.001 0.2
}

// the tutorial's box, with each new text: down to its place under the timer. At the screen's foot, where the stock has
// it, the health and ammo cards lay on its ends
event TrainingHudBounce
{
	Animate ObjectiveStatusTraining	Position	"c-150 -8"	Linear 0.0 0.0
	Animate ObjectiveStatusTraining	Position	"c-150 42"	Bounce 0.0 2.0
}

// the game's own, with the layouts' grey for the game's (grey_low): the store's cart button as something goes in, and
// the name of a casual mode the pointer has left
event AddToCartBlink
{
	Animate CartButton	BgColor	"RK_GreyLow"	Linear 0.0 0.01
	Animate CartButton	BgColor	"255 150 0 255"	Linear 0.1 0.01
	Animate CartButton	BgColor	"RK_GreyLow"	Linear 0.2 0.01
	Animate CartButton	BgColor	"255 150 0 255"	Linear 0.3 0.01
	Animate CartButton	BgColor	"RK_GreyLow"	Linear 0.4 0.01
	Animate CartButton	BgColor	"255 150 0 255"	Linear 0.5 0.01
	Animate CartButton	BgColor	"RK_GreyLow"	Linear 0.6 0.01
	Animate CartButton	BgColor	"255 150 0 255"	Linear 0.7 0.01
	Animate CartButton	BgColor	"RK_GreyLow"	Linear 0.8 0.01
	Animate CartButton	BgColor	"255 150 0 255"	Linear 0.9 0.01
	Animate CartButton	BgColor	"RK_GreyLow"	Linear 1.0 0.01
}
event CasualCategory_NotSelected
{
	Animate Shade	BgColor	"0 0 0 200"	Deaccel 0 0.2
	Animate Title	FgColor	"RK_GreyLow"	Deaccel 0 0.2
}
'''

# ------------------------------------------------------------------ respawn card, menus, objectives
# HUD Settings' RESPAWN TIMER size: the "Respawn in" card's width, height and font (the card's art keeps its shape)
RESPAWN_SIZES = {'s': (256, 23, 'RK_RespawnS'), 'm': (320, 29, 'RK_NoticeTitle'), 'l': (416, 38, 'RK_RespawnL')}
SPEC_HINTS = ('ClassOrTeamLabel', 'SwitchCamModeKeyLabel', 'SwitchCamModeLabel', 'CycleTargetFwdKeyLabel',
              'CycleTargetFwdLabel', 'CycleTargetRevKeyLabel', 'CycleTargetRevLabel', 'TipLabel')
SPEC_KEYS = re.compile(r'SwitchCamMode|CycleTarget|ClassOrTeam', re.I)  # key hint labels (+ controller icons)


TIP_H = 80                  # a dead player's tip, bottom left: seven lines


def patch_spectator(root):
    """Spectator / death screen (spectator.res, spectatortournament.res).
    - The black letterbox bars are gone. The game shows them again in code on every scheme load and only sizes them
      from the file (the top bar keeps its tall, the bottom one runs from its ypos to the screen bottom), so they
      are shrunk to nothing instead of hidden.
    - The key hints, map name and tip that sat on the bars get outlined lettering so they read over the map.
    - "Respawn in X seconds" sits on a card that is the label's own border: the game hides the label
      whenever there is no respawn timer (spectator team, freezecam), and the card goes with it."""
    import picks
    body = next(e[1] for e in root if isinstance(e[1], list))
    for name, vals in (('topbar', dict(tall=0, visible=0)),
                       ('BottomBar', dict(ypos=9999, wide=0, tall=0, visible=0)),
                       ('bottombarblank', dict(ypos='r0', tall=0, visible=0))):
        blk = kv.find(body, name)
        if blk is not None:
            kv.setmany(blk, **vals)
    for name in SPEC_HINTS:
        blk = kv.find(body, name)
        if blk is not None:
            kv.set(blk, 'font', 'RK_SpecHint')
    for name in ('MapLabel', 'BuyBackLabel'):   # MvM's "RESPAWN INSTANTLY" is written straight over the map too
        blk = kv.find(body, name)
        if blk is not None:
            kv.set(blk, 'font', 'RK_SpecMap')
    # the tip in the corner: the longest of the game's take seven lines of this lettering, and the stock's box, made for
    # its small one, cut the first and the last of them
    tip = kv.find(body, 'TipLabel')
    if tip is not None and kv.get(tip, 'ypos') is not None:
        kv.setmany(tip, ypos='r%d' % (TIP_H + 3), tall=TIP_H)
    # the camera key hints were on the top bar: without it they ran over the engineer's building cards (top left, also
    # shown while dead), so the group moves to the bottom left and ends right above the tip. Only the stock
    # top-left group moves (numeric ypos), not the centred "change class" line
    group = [e[1] for e in body if isinstance(e[1], list) and SPEC_KEYS.search(e[0])
             and not (kv.get(e[1], 'xpos') or 'c').lower().startswith(('c', 'r'))
             and digits(kv.get(e[1], 'ypos'))]
    if group:
        bottom = max(int(kv.get(b, 'ypos')) + int(kv.get(b, 'tall') or 0) for b in group)
        for b in group:
            kv.set(b, 'ypos', 'r%d' % (TIP_H + 6 + bottom - int(kv.get(b, 'ypos'))))
    kv.remove(body, 'RK_RespawnCard')  # older builds drew the card as a separate (always visible) image
    lbl = kv.find(body, 'ReinforcementsLabel')
    if lbl is None:
        return
    # the game creates this one as a plain vgui Label: fgcolor_override, not fgcolor. The card starts under the row
    # below the timer (OVERTIME, CTF's captures)
    top = ingame.ROW_Y + ingame.ROW_H + 1
    kv.remove(lbl, 'fgcolor')
    wide, tall, font = RESPAWN_SIZES[picks.get('respawnsize')]
    kv.setmany(lbl, xpos='c-%d' % (wide // 2), ypos=top, wide=wide, tall=tall, zpos=2, font=font,
               fgcolor_override='RK_Text', textAlignment='center', paintbackground=0, paintborder=1,
               border='RK_RespawnCard')
    # MvM (the tournament's file): the game stacks the team's boxes and the wave panel under the top bar's height. It
    # was gone with the bar, and the boxes stood behind this card: the bar keeps its height and no width, so nothing
    # of it is painted. The card at the top, "RESPAWN INSTANTLY" under it, then the boxes
    mvm, buy = kv.find(lbl, 'if_mvm'), kv.find(body, 'BuyBackLabel')
    if mvm is not None and buy is not None:
        for key in ('xpos', 'wide'):
            kv.remove(mvm, key)
        kv.set(mvm, 'ypos', 2)
        kv.setmany(buy, ypos=2 + tall + 1, tall=14)
        kv.set(kv.find(body, 'topbar'), 'wide', 0)
        kv.add_block(kv.find(body, 'topbar'), 'if_mvm', dict(tall=2 + tall + 1 + 14 + 2))
    # the game's "Press [ , ] to Change Class" line (ypos 68) goes under it
    blk = kv.find(body, 'ClassOrTeamLabel')
    if blk is not None and digits(kv.get(blk, 'ypos')) and int(kv.get(blk, 'ypos')) < top + tall + 2:
        kv.set(blk, 'ypos', top + tall + 2)


MENU_DIRS = ('resource/ui/build_menu/', 'resource/ui/destroy_menu/', 'resource/ui/disguise_menu/',
             'resource/ui/hudmenutauntselection')  # the taunt menu (G) is built like them
MENU_TEXT = {'tandarker': '236 232 232 255', 'redsolid': '200 196 198 255'}  # no crimson text: BLU stays blue (the card's tone shows the state)
MENU_CARDS = {'menu_bg': (470, 170, 50), 'menu_bg_build': (450, 170, 37), 'menu_bg_eureka': (250, 170, 37)}  # wide, tall, head
MENU_STATES = (('cant_afford', 'red'), ('already_built', 'dim'), ('unavailable', 'dim'), ('inactive', 'dim'))
BOX = ('xpos', 'ypos', 'wide', 'tall')


def patch_menu(root, rel):
    """Engineer build / destroy and spy disguise menus. Their tan backgrounds and slot cards are icons from the
    game's texture list (CIconPanel), so they are hidden and art is laid in their place: ink sheet (MENU_CARDS, its
    head as high as stock's line under the title), slot cards toned by state (crimson ready, grey built / unavailable,
    crimson not enough metal). The title and its icon stuck out of the sheet's top: inside its head. The key chips are such
    icons too: hidden, and each number label carries an crimson chip as its own border (RK_KeyChip). The game shows
    and hides chips and numbers separately (the disguise menu's simple mode switches them per step), so a chip of its
    own showed up empty, or covered its number."""
    body = next((e[1] for e in root if isinstance(e[1], list)), None)
    if body is None or '/pipboy/' in rel:  # the PDA skin's menus keep their own art
        return
    state = next((st for key, st in MENU_STATES if key in rel.split('/')[-1]), 'on')
    menu_head(body)
    chips = {}  # chip box by name suffix: NumberBg -> NumberLabel / NewNumberLabel, NumberBg1 -> NumberLabel1
    for ent in list(body):
        blk = ent[1]
        if not isinstance(blk, list):
            continue
        icon = (kv.get(blk, 'icon') or '').lower()
        if icon == 'ico_key_blank':
            if kv.get(blk, 'wide') != '0':
                chips[ent[0].lower()[len('numberbg'):]] = [kv.get(blk, key) for key in BOX]
            kv.setmany(blk, wide=0, tall=0)
            continue
        img = 'menu_item_' + state if icon.startswith('hud_menu_item_bg') else None
        if icon == 'hud_menu_bg':
            img = {'450': 'menu_bg_build', '250': 'menu_bg_eureka'}.get(kv.get(blk, 'wide'), 'menu_bg')
        if ent[0] == 'Divider':   # the line under the head is the sheet's own
            kv.setmany(blk, tall=0, visible=0)
        if img is None or kv.get(blk, 'visible') == '0':
            continue
        x, y, w, h, z = (kv.get(blk, key) or '0' for key in BOX + ('zpos',))
        kv.setmany(blk, visible=0, wide=0, tall=0)
        # the sheet and the slot cards in the local player's team colour
        kv.add_block(body, 'RK_' + ent[0], ingame.timg('RK_' + ent[0], x, y, w, h, img, z=z))
    for ent in body:  # the numbers move onto their chip's box (the engineer menus centre them across the slot)
        name = ent[0].lower()
        if isinstance(ent[1], list) and 'numberlabel' in (kv.get(ent[1], 'fieldName') or name).lower():
            chip = chips.get(name[name.find('numberlabel') + len('numberlabel'):])
            if chip:
                kv.setmany(ent[1], **dict(zip(BOX, chip)))
            # the stock labels name a font no scheme defines (HudMenuNumberFont, falling back to a tiny Default) and
            # draw dull (grey over their colour): a real font, dark on the crimson chip, centred
            kv.setmany(ent[1], zpos=5, border='RK_KeyChip', paintborder=1, font='RK_Button', dulltext=0,
                       brighttext=0, fgcolor='10 10 12 255', textAlignment='center')
    # the metal cost and mode lines: the stock cards were tan, so a ready card wrote them near black (TanDarker),
    # which vanished on our toned cards; light now, and the not-enough-metal red a hot one that reads on dark
    for ent in kv.walk(body):
        if isinstance(ent[1], list):
            continue
        if ent[0].lower() in ('fgcolor', 'fgcolor_override', 'iconcolor'):
            ent[1] = MENU_TEXT.get(ent[1].lower(), ent[1])
    # the taunt menu's slots are item panels, and the game's code frames them after it has read this file: with the tile of
    # the taunt's quality, near opaque and shared with the backpack. On GLASS that frame is switched off, and a thin plate
    # of ours lies behind each slot instead. The Steam Controller's file keeps the game's frame: it marks the chosen slot
    import picks
    if picks.get('panels') == 'glass' and not rel.endswith('_sc.res'):
        for ent in [e for e in body if isinstance(e[1], list) and e[0].startswith('TauntModelPanel')]:
            kv.set(ent[1], 'paintborder', 0)
            name = 'RK_Slot' + ent[0][len('TauntModelPanel'):]
            kv.add_block(body, name, {
                'ControlName': 'EditablePanel', 'fieldName': name, **{k: kv.get(ent[1], k) or '0' for k in BOX}, 'zpos': 2,
                'visible': 1, 'enabled': 1, 'mouseinputenabled': 0, 'paintbackground': 0, 'border': 'RK_SlotGlass'})


def menu_head(body):
    """The head of the engineer's, the Eureka Effect's, the Spy's and the taunt menus: the icon and the title in the
    HUD's title face inside the sheet's head, without drop shadows, the hints in the notice face. The taunt menu's film
    reel goes."""
    bg = kv.find(body, 'MainBackground')
    title = kv.find(body, 'TitleLabel')
    if bg is None or title is None:   # a slot's file
        return
    top = int(kv.get(bg, 'ypos') or 0)
    for n in ('IcoReelIcon', 'TitleLabelDropshadow', 'BuildIconShadow'):
        blk = kv.find(body, n)
        if blk is not None:
            kv.setmany(blk, visible=0, wide=0, tall=0)
    x = 17
    for n in ('BuildIcon', 'DestroyIcon', 'SpyIcon'):
        blk = kv.find(body, n)
        if blk is not None:
            kv.setmany(blk, xpos=14, ypos=top + 5, wide=28, tall=28)
            x = 47
    kv.setmany(title, xpos=x, ypos=top + 5, tall=28, font='RK_Title', fgcolor='236 232 232 255', allcaps=1)
    two = kv.find(body, 'ToggleLabel') or kv.find(body, 'WeaponTauntLabel')   # a line of hints under the title
    for n in ('WeaponTauntLabel', 'ToggleLabel', 'CancelLabel'):
        blk = kv.find(body, n)
        if blk is not None:
            kv.setmany(blk, font='RK_NoticeBody', fgcolor='200 196 198 255')
            if two is None:
                kv.set(blk, 'ypos', top + 13)


DISGUISE = (10, 30, 200, 32)   # the disguise card in its panel (stock's box)


def patch_disguise_status(root):
    """The "disguised as" card, in the colour of the team the Spy is disguised as (the game picks teambg_2 / _3 by
    it): the disguise's health on the target ID's tag, its name and its weapon beside it in the target ID's fonts."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    bg = kv.find(body, 'DisguiseStatusBG')
    if bg is None:
        return
    x, y, w, h = DISGUISE
    kv.setmany(bg, xpos=x, ypos=y, wide=w, tall=h, image=T + 'disguise_red', teambg_1=T + 'disguise_red',
               teambg_2=T + 'disguise_red', teambg_3=T + 'disguise_blue', src_corner_width=0, src_corner_height=0,
               draw_corner_width=0, draw_corner_height=0)
    for key in ('teambg_2_lodef', 'teambg_3_lodef'):
        kv.remove(bg, key)
    tag = kv.find(body, 'SpectatorGUIHealth')
    tw, th = ingame.TAG
    if tag is not None:
        # exactly the tag: the stock box is wider, and past the tag's edge the game's fill (three gauges wide, see
        # ingame.patch_spec_health) showed as a white sliver
        kv.setmany(tag, xpos=x + 4, ypos=y + (h - th) // 2, wide=tw, tall=th)
        if ingame.HPBAR == 'pillar':   # the disguise's health is the target ID's tag too
            kv.set(tag, 'HealthBonusPosAdj', ingame.tag_overheal_adj())
    lx = x + 4 + tw + 5
    for n, ly, lh, font, color in (('DisguiseNameLabel', y + 3, 14, 'RK_TidName', 'RK_Text'),
                                   ('WeaponNameLabel', y + 17, 11, 'RK_TidData', 'RK_TextMid')):
        # plain vgui Labels: fgcolor_override (fgcolor is CExLabel only)
        kv.setmany(kv.find(body, n), xpos=lx, ypos=ly, wide=x + w - 6 - lx, tall=lh, font=font, textinsetx=0,
                   textAlignment='west', fgcolor_override=color)


def patch_escort(root):
    """Payload track on a strip (single cart; the multi-cart layout keeps the stock look)."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    if kv.find(body, 'LevelBar') is None:   # the track the strip is laid along
        kv.missing('LevelBar')
        return
    strip = kv.add_block(body, 'RK_EscortStrip', ingame.timg('RK_EscortStrip', 50, 106, 300, 40, 'escort_strip',
                                                             z=-1))
    # two carts and a track with hills bring a rail of their own (cart_track_neutral_opaque)
    for cond in ('if_multiple_trains', 'if_single_with_hills'):
        strip.append([cond, [['visible', '0', None], ['wide', '0', None]], None])
    # the cart's pin a little higher: its point stopped on the home and checkpoint rings (the game only moves the
    # panel sideways; the multi-cart layout keeps its own height)
    item = kv.find(body, 'EscortItemPanel')
    if item is not None:
        kv.set(item, 'ypos', 2)
        two_carts(body)
        escort_teardrop(item)
        cardsize.hang_notes(body)


def escort_teardrop(item):
    """While you are at the cart: an arrow beside it as it moves, or the reason it does not, on a card of its own over
    the centre card's line (cardsize.hang_notes). The stock tan teardrop between them was half as wide as the longest
    of the texts, whose ends were cut off, and lay under the Medic's Über card and the Demoman's stickies. Two carts:
    a smaller card; the arrow is left to the count on the cart."""
    drop = kv.find(item, 'EscortTeardrop')
    nw, nh = build_art.CP_NOTE
    for cond, wide, w, h, font, arrow in ((None, 80, nw, nh, None, 14),
                                          ('if_multiple_trains', 52, 52, 26, 'DefaultVerySmall', 0)):
        x = (wide - w) // 2
        for name, box in (('', dict(xpos=0, wide=wide)),
                          ('Teardrop', dict(visible=0, tall=0, iconColor='0 0 0 0')),
                          ('Blocked', dict(xpos=x, ypos=0, wide=w, tall=h, zpos=2, icon='', border='RK_CartNote')),
                          ('ProgressText', dict(xpos=x + 1, ypos=-2, wide=w - 2, tall=h + 4,
                                                fgcolor_override='236 234 242 255', **({'font': font} if font else {}))),
                          ('Capping', dict(xpos=59, wide=arrow, tall=arrow))):
            node = drop if not name else kv.find(drop, name)
            if cond:
                node = kv.find(node, cond)
                if name in ('', 'Capping'):
                    kv.remove(node, 'ypos')
            kv.setmany(node, **box)


def two_carts(body):
    """Payload race: the two tracks TWO_DOWN units lower and the carts' badges a fifth smaller, about the tips that
    touch their tracks: the upper badge, with the count of the players on it, stood under the centre card. The badges'
    panel reaches TWO_LIFT higher, for the note over that card."""
    down, lift, k = cardsize.TWO_DOWN, cardsize.TWO_LIFT, 0.8
    cx, tips = 26, {'top': 73, 'bottom': 71}       # the badge's middle and its tip, in the stock's panel
    blocks = lambda blk: [(c.lower(), b) for c, b, _ in blk if isinstance(b, list) and c.lower().startswith('if_multiple_trains')]
    num = lambda b, key: None if kv.get(b, key) is None else int(float(kv.get(b, key)))
    for name, blk, _ in body[1:]:
        if isinstance(blk, list):
            for _, b in blocks(blk):
                if num(b, 'ypos') is not None:
                    kv.set(b, 'ypos', num(b, 'ypos') + down - (lift if name == 'EscortItemPanel' else 0))
    item = kv.find(body, 'EscortItemPanel')
    alert = kv.find(item, 'EscortItemImageAlert')       # the stock's upper cart takes the lone cart's place for it
    if kv.find(alert, 'if_multiple_trains') is None:
        at = next((i for i, e in enumerate(alert) if isinstance(e[1], list)), len(alert))
        alert.insert(at, ['if_multiple_trains', [[k, kv.get(alert, k), None] for k in ('xpos', 'ypos', 'wide', 'tall')], None])
        kv.set(kv.find(alert, 'if_multiple_trains'), 'ypos', num(alert, 'ypos') + 2)      # its glow: off the centre card
    for name, blk, _ in item:
        if not isinstance(blk, list) or name == 'EscortTeardrop':
            continue
        text = str(kv.get(blk, 'ControlName', '')).endswith('Label')       # its box as tall as it was, on the same middle
        for cond, b in blocks(blk):
            part = 'bottom' if cond.endswith('bottom') or name == 'EscortItemImageBottom' else 'top'
            tall = num(b, 'tall') or num(kv.find(blk, 'if_multiple_trains') or [], 'tall') or 0
            if num(b, 'ypos') is not None:
                y = tips[part] + (num(b, 'ypos') - tips[part]) * k - (tall * (1 - k) / 2 if text else 0)
                kv.set(b, 'ypos', round(y) + lift)
            if text:
                continue
            if num(b, 'xpos') is not None:
                kv.set(b, 'xpos', round(cx + (num(b, 'xpos') - cx) * k))
            for key in ('wide', 'tall'):
                if num(b, key) is not None:
                    kv.set(b, key, round(num(b, key) * k))


def patch_cp_progress(root):
    """The capture ring gets an ink rim instead of the tan teardrop. The teardrops keep their width, which the game
    places the ring by when the points stand in two rows (without it the ring came to lie on the point above). The
    ring and the note in its place fill the room between the points and the centre cards (cardsize.cp_ring): they
    lay under the Medic's Über card and the Demoman's stickies."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    for n in ('Teardrop', 'TeardropSide'):
        blk = kv.find(body, n)
        if blk is not None:
            kv.setmany(blk, visible=0, tall=0, iconColor='0 0 0 0')
    kv.add_block(body, 'RK_CpRim', ingame.timg('RK_CpRim', 0, 0, 0, 0, 'cp_rim', z=21))
    # the reason a point cannot be taken, on a card. The stock sign, which the game shows with the text and only then,
    # carries the card as its border (its own picture is dropped: it crossed the text)
    kv.setmany(kv.find(body, 'Blocked'), zpos=22, icon='', border='RK_CpNote')
    kv.setmany(kv.find(body, 'ProgressText'), fgcolor_override='236 234 242 255')
    cardsize.cp_ring(body)


def patch_cp_icon(root):
    """A point being taken: the figure and how many they are, white with an ink edge on the icon. The game's code writes
    the number in black; a label that is not enabled is drawn in its disabled colour instead, which it leaves alone."""
    body = next(e[1] for e in root if isinstance(e[1], list))
    w, h = build_art.CP_CAPPER
    kv.setmany(kv.find(body, 'CapPlayerImage'), wide=w, tall=h, image=T + 'cp_capper')
    w, h = build_art.CP_COUNT
    kv.setmany(kv.find(body, 'CapNumPlayers'), xpos=33 - w, ypos=(33 - h) // 2, wide=w, tall=h, textAlignment='west',
               textinsetx=1, font='RK_CpCount', border='RK_CpCount', enabled=0, disabledfgcolor2_override='236 232 232 255')
    kv.setmany(kv.find(body, 'CPTimerBG'), image=T + 'cp_timer')


def unpin(node):
    """A panel pinned to its parent's right or bottom edge (pinCorner 1-3) keeps its distance to that edge as it was
    when its settings were read: when the parent's size changes after that (the game's resolution changed, a page
    sized by the code), it moves, off the place this HUD gave it (the loadout's ITEMS / TAUNTS, 300 px up at
    1920 x 1080). In the files the HUD ships, every panel that does not also resize with its parent is pinned top
    left: where its xpos and ypos say."""
    n = 0
    for _, val, _ in node:
        if isinstance(val, list):
            pin = str(kv.get(val, 'pinCorner', '0')).strip()
            if pin in ('1', '2', '3') and str(kv.get(val, 'autoResize', '0')).strip() == '0':
                kv.set(val, 'pinCorner', 0)
                n += 1
            n += unpin(val)
    return n


def stock_files(work):
    """Fill work/ with the game's stock UI files and the class / objective art the textures are drawn from: from
    --stock DIR (an extracted copy), or from TF2's VPKs. Returns (UI files found, folder holding materials/)."""
    if '--stock' in sys.argv:
        src = sys.argv[sys.argv.index('--stock') + 1]
        n = 0
        for dirpath, _, files in os.walk(src):
            for fn in files:
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, src).replace('\\', '/').lower()
                if rel.startswith(('resource/', 'scripts/', 'materials/')):
                    dst = os.path.join(work, *rel.split('/'))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy(full, dst)
                    n += not rel.startswith('materials/')
        return n, work
    if not os.path.isfile(os.path.join(vpk.TF, 'tf2_misc_dir.vpk')):  # update.bat shows this and stops
        sys.exit(f"TF2's game files are not in {vpk.TF}\n" + (
            f'Let Steam finish installing or updating TF2, then run {owner.UPDATER} again.' if IN_CUSTOM else
            f"Put this HUD folder into {os.path.join('...', 'Team Fortress 2', 'tf', 'custom')} and run {owner.UPDATER} "
            'from there.'))
    vpk.extract('../hl2/hl2_misc', ['resource/ui/basechat.res'], work)
    n = vpk.extract('tf2_misc', ['resource/*.res', 'resource/ui/*.res', 'resource/ui/*/*.res',
                                 'resource/ui/*/*/*.res', 'resource/ui/*/*/*/*.res', 'scripts/hudlayout.res',
                                 'scripts/hudanimations_manifest.txt'], work)
    pdir = os.path.join(work, 'tex')
    vpk.extract('tf2_textures', ['materials/vgui/class_portraits/*.vtf', 'materials/vgui/class_sel_sm_*.vtf',
                                 'materials/sprites/obj_icons/*.vtf', 'materials/hud/objectives_flagpanel*.vtf'], pdir)
    return n, pdir


LOCK = 'rk_build.lock'   # in the project folder: held while an update runs (single_run)
_LOCK = []


def single_run():
    """One update at a time from this folder: a second one started while the first runs (update.bat opened twice)
    stops at once, nothing changed. The lock is the system's own on an open file, so it ends with the process however
    that ends (nothing stale to clear). Returns the file, kept open until then."""
    try:
        f = open(os.path.join(OUT, LOCK), 'a+')
    except OSError as e:
        sys.exit(f'The update could not start: {os.path.join(OUT, LOCK)} could not be made ({e}). Nothing was changed.')
    try:
        f.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        sys.exit(f'Another update of the HUD is running from this folder. Let it finish, then run {owner.UPDATER} again if '
                 'you need to. Nothing was changed.')
    return f


def drop_stage(stage):
    """A new build that is not going in place (STAGE) is deleted; what a program holds open in it stays, reported, for
    the next update's recover_parts."""
    if not stage:
        return
    owner.delete_tree(stage)
    if os.path.lexists(stage):
        warn(f'{stage} could not be deleted in full (a program has a file in it open); it holds only the new build\'s '
             'files, and the next update deletes it')


def stop_unchanged(why):
    """An update stopping before the HUD in place is replaced: why, and that nothing else changed (the picks read are
    kept: picks.commit ran before)."""
    print(f'ERROR: {why}')
    print('       The HUD in place and TF2\'s settings were not changed; your HUD Settings picks are kept for the next')
    print('       update. Close what may have the HUD\'s folder open (TF2, an Explorer window, an antivirus scan) and')
    print(f'       run {owner.UPDATER} again.')
    keep_warnings()
    sys.exit(1)


def main():
    import doctor
    _LOCK.append(single_run())   # held until the process ends
    running = doctor.tf2_running()
    if running:  # Windows locks the files TF2 has open: deleting them halfway would leave a broken HUD
        sys.exit(f"TF2 is still running ({', '.join(running)}). Close it, then run the update again. "
                 'Nothing was changed.')
    if int(PIL.__version__.split('.')[0]) < 9:   # Pillow draws the pictures: one this old cannot measure text, or crashes on it
        sys.exit(f'ERROR: Pillow {PIL.__version__}, which draws the HUD\'s pictures, is too old here: it takes version 9 or '
                 'newer.\n       ' + (f'Open a Command Prompt, run   "{sys.executable}" -m pip install --upgrade pillow   and '
                                      'then update.bat again.' if os.name == 'nt' else
                                      'Run ./update.sh once more: it sets up its own.'))
    install = '--install' in sys.argv
    if install:
        preflight_install()
    try:   # a build stopped halfway is put right before anything is read from the HUD's parts (the videos in them)
        recover_parts()
        put_back_held()
    except OSError as e:
        print(f'ERROR: what an earlier update left halfway could not be put right ({e}).')
        print('       Nothing else was changed: your HUD Settings picks were not read, and wait in TF2\'s cfg folder for')
        print('       the next update. Close what may have the HUD\'s folder open (TF2, an Explorer window, an antivirus')
        print(f'       scan) and run {owner.UPDATER} again.')
        try:
            held = _theirs_held(os.path.join(OUT, SWAP_OLD))
        except OSError:
            held = []
        if held:
            print(f'       Your own files from the HUD\'s folders are safe in {", ".join(held)};')
            print('       the next update puts them back.')
        keep_warnings()
        sys.exit(1)
    video = video_info()
    import patchnotes
    if kv.STRICT and patchnotes.VERSION != menu.VERSION:   # a release check: the patch notes' newest entry and
        # the VERSION file (the menu's footer) must agree
        warn(f'VERSION says {menu.VERSION}, the patch notes\' newest entry is {patchnotes.VERSION}')
    menu.VIDEO = video is not None  # the main menu puts the video behind it when there is one
    menu.VIDEO_PARTS = video['parts'] if video else 0
    menu.VIDEO_SHADED = bool(video and video.get('shade'))
    # HUD Settings' picks (picks.py, the HUD crosshair, the kill sound, the crosshair SAVE): read first, then kept
    # together with what they still have to change in TF2 (PENDING), and only then are the game's marks of them deleted
    import picks
    try:
        picks.load(OUT, vpk.TF)
        extras.crosshair_pick(OUT, vpk.TF)            # read now: HUD Settings shows the picks in red
        blackwall.killsound_choice(OUT, vpk.TF)
        own, problem = extras.crosshair_keep(OUT, vpk.TF)   # the player's own crosshair, for HUD Settings' MINE
        pending = load_pending()
    except OSError as e:   # a store, a list or the pending changes there but not readable: nothing is guessed
        print(f'ERROR: your HUD Settings picks could not be read ({e}).')
        print('       The HUD and TF2 were not changed, and the picks stay for the next update. Close what may have')
        print(f'       the HUD\'s folder open (an Explorer window, an antivirus scan) and run {owner.UPDATER} again.')
        keep_warnings()
        sys.exit(1)
    if problem:
        warn(problem)
    units, px = extras.screen_units(vpk.TF)   # a narrow screen (4:3, 5:4) brings CLOSE / WIDE in to fit it
    ingame.set_screen(units, px and px[1])
    minmode.set_screen(units)
    loadout.set_screen(units)
    screens.set_screen(units)
    ingame.set_spread(picks.get('spread'))
    ingame.set_hpbar(picks.get('hpbar'))
    minmode.set_spread(picks.get('spread'))
    if px:
        narrowed = 'the cards come in to fit it' if ingame.INNER < ingame.SPREADS.get(picks.get('spread'), 0) else \
            'LARGE cards stay over the objective, as in CORNERS' if ingame.SPREAD_MODE != picks.get('spread') else ''
        print(f'  screen: {px[0]}x{px[1]}' + (f' (narrow: {narrowed}; after changing the resolution run {owner.UPDATER} '
                                               'again)' if narrowed else ''))
    # the one-time changes a fresh pick asks of TF2's config (its crosshair back on for DEFAULT / MINE, the target
    # ID's strength back to 100 for SEE-THROUGH): kept in PENDING, config by config, until game_settings has made
    # them, so an update that stops before (or a build that installs nothing) does not lose them with the marks
    xh = extras.crosshair_fresh()
    if xh in ('default', 'mine'):
        pending['crosshair_on'] = None        # a new pick: in every config
    elif xh:
        pending.pop('crosshair_on', None)     # one of the HUD's picked since: TF2's stays off
    if picks.fresh('tidbg'):
        if picks.get('tidbg') == 'see':
            pending['tid_see'] = None
        else:
            pending.pop('tid_see', None)
    try:   # PENDING first, then every pick, and only then are the marks deleted (picks.commit)
        save_pending(pending)
        stuck = picks.commit(OUT)
    except OSError as e:
        print(f'ERROR: your HUD Settings picks could not be saved ({e}).')
        print('       The HUD and TF2 were not changed, and the picks stay for the next update. Close what may have')
        print(f'       the HUD\'s folder open (an Explorer window, an antivirus scan) and run {owner.UPDATER} again.')
        keep_warnings()
        sys.exit(1)
    for path, e in stuck:
        warn(f'{path} could not be deleted ({e}). Its pick is kept, and the next update does not read it again; '
             'delete it by hand if it stays')
    print(f"  health and ammo distance: {picks.get('spread')}; crosshair size: {picks.get('xhsize')}; "
          f"flatline death screen: {picks.get('flatline')}; card size: {picks.get('cardsize')}; "
          f"target ID size: {picks.get('tidsize')}; low HP glitch: {picks.get('lowhp')}; "
          f"target ID background: {picks.get('tidbg')}; health bar: {picks.get('hpbar')}; "
          f"panels: {picks.get('panels')}; objective size: {picks.get('objsize')}; "
          f"respawn timer size: {picks.get('respawnsize')}; speedometer: {picks.get('speedo')}")
    work = tempfile.mkdtemp(prefix='rk_stock_')
    stage = None
    try:
        n, pdir = stock_files(work)
        print(f'extracted {n} stock files')
        if vpk.CHANGED:
            warn(f"{len(vpk.CHANGED)} of TF2's own files are not as it shipped them, e.g. {vpk.CHANGED[0]}: a mod "
                 f'changed them, or Steam was still updating TF2 (then let it finish and run {owner.UPDATER} again)')
        # the HUD's parts are made afresh in a stage of their own (outputs_in): the HUD in place, the player's files in
        # it, stays as it is until a whole, checked build replaces it (replace_parts)
        try:
            theirs = owned_files(OUT, BUILT, parts=HUD_PARTS)[1]
            keep = kept_paths(video)
            stage = new_stage(keep)
        except OSError as e:
            stop_unchanged(f'the HUD\'s folders could not be read or made ready for the build ({e}).')
        refs = [os.path.join(OUT, *rel.split('/')) for rel in theirs if rel.lower().endswith(('.res', '.txt', '.vmt'))]
        refs = [path for path in refs if os.path.isfile(path)]
        with outputs_in(stage):
            build_parts(work, pdir, own, refs)
        check_stage(stage)
    except SystemExit:
        drop_stage(stage)
        raise
    except BaseException as e:   # a game update the build does not know yet, a full disk...: the HUD in place stays
        drop_stage(stage)
        full = isinstance(e, OSError) and e.errno == errno.ENOSPC
        if full or isinstance(e, vpk.Damaged):
            if full:
                print('ERROR: the disk is full. An update needs about 600 MB of room while it runs. Make some, then run')
                print(f'       {owner.UPDATER} again.')
            else:
                print(f"ERROR: one of TF2's game files is not whole ({e}).")
                print('       Let Steam finish updating TF2, or have it check them (TF2 > Properties > Installed Files),')
                print(f'       then run {owner.UPDATER} again.')
            print('       The HUD in place and TF2\'s settings were not changed; your HUD Settings picks are kept for the')
            print('       next update.')
            keep_warnings()
            sys.exit(1)
        print(f'ERROR: the build stopped ({type(e).__name__}: {e}).')
        print('       The HUD in place and TF2\'s settings were not changed; your HUD Settings picks are kept for the')
        print('       next update. If this stays, send rk_report.txt and the text above.')
        keep_warnings()
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
    try:
        back, clashes = replace_parts(stage, {_abs_key(p) for p in keep})
    except OSError as e:
        left = getattr(e, 'left_at', None)
        if not left:
            drop_stage(stage)
            stop_unchanged(f'the HUD in place could not be replaced with the new build ({e}).')
        print(f'ERROR: the HUD in place could not be replaced with the new build ({e}), nor all of it put back:')
        for where, belongs in left:
            print(f'       {belongs} is in {where} now.')
        base, held = getattr(e, 'held_at', (None, []))
        if base and held:
            print(f'       Your own {len(held)} file(s) from the HUD\'s folders are safe in {base}.')
        print(f'       Close what may have the HUD\'s folder open and run {owner.UPDATER} again: it puts all of it back first.')
        print('       TF2\'s settings were not changed; your HUD Settings picks are kept for the next update.')
        keep_warnings()
        sys.exit(1)
    say_held()   # the last try of this update to put back what an earlier one held aside was before the swap
    if back:
        print(f'  kept {len(back)} file(s) of yours in the HUD\'s folders: ' + ', '.join(back[:5])
              + (' ...' if len(back) > 5 else ''))
    if clashes:
        warn(f'{len(clashes)} file(s) or folder(s) of yours were where the HUD now has a file or folder of its own; '
             'they are kept beside it: ' + ', '.join(clashes[:5]) + (' ...' if len(clashes) > 5 else ''))
    print('built ->', OUT)

    # the HUD in place first; only then the rest of the game (other copies, TF2's config, other mods' kill sounds): an
    # install that fails leaves all of that as it was
    if install:
        dst = os.path.join(vpk.TF, 'custom', HUD_NAME)
        if IN_CUSTOM:  # already in tf/custom: the build above was the install
            dst = OUT
        else:   # preflight_install has made sure dst is an installed copy (or nothing)
            try:
                theirs, clashes = install_copy(dst)
            except OSError as e:   # a file held open (an Explorer window, an antivirus scan), a full disk...
                print(f'ERROR: the HUD could not be put in place ({e}).')
                print('       Close what may have its folder open (an Explorer window, an antivirus scan) and run')
                left = getattr(e, 'left_at', None)
                if left:   # the folder that was there could not be moved back from where it was put aside
                    print(f'       {owner.UPDATER} again. The folder that was at {dst} is at {left} now, with all its')
                    print('       files: move it back there by hand. TF2\'s settings are as they were; your HUD Settings')
                    print('       picks are kept for the next update.')
                else:
                    print(f'       {owner.UPDATER} again. The copy that was there and TF2\'s settings are as they were; your HUD')
                    print('       Settings picks are kept for the next update.')
                keep_warnings()
                sys.exit(1)
            if theirs:
                print(f'  kept {len(theirs)} file(s) of yours in the HUD folder: ' + ', '.join(theirs[:5])
                      + (' ...' if len(theirs) > 5 else ''))
            if clashes:
                warn(f'{len(clashes)} file(s) or folder(s) of yours were where the HUD now has a file or folder of '
                     'its own; they are kept beside it: ' + ', '.join(clashes[:5])
                     + (' ...' if len(clashes) > 5 else ''))
        print('installed ->', dst)
    if install or IN_CUSTOM:   # a build in tf/custom is the HUD in place too
        game_settings(pending)
        remove_other_copies(dst if install else OUT)
    if install:
        clear_sound_cache(dst)
        set_desktop_icon(os.path.join(dst, 'resource', 'game.ico'))
    blackwall.own_killsound_hint(dst if install else OUT, vpk.TF)   # where the HUD is in the end
    picks.clear_retired(OUT, vpk.TF)
    keep_warnings()


def build_parts(work, pdir, own, refs=()):
    """The HUD's parts, made afresh in OUT (the stage, outputs_in) from TF2's stock files in work (and the class and
    objective art in pdir): every file the build writes. own: the player's own crosshair (MINE), as kept. refs: the
    player's own files in the HUD in place that may draw on its textures (prune_textures keeps those)."""
    import picks
    custom = {
        'resource/ui/hudplayerhealth.res': lambda root: (ingame.patch_health(root), blackwall.patch_health(root),
                                                          extras.crosshair_panel(root, extras.crosshair_pick(OUT, vpk.TF)),
                                                          speedo.panels(root),
                                                          minmode.health(root)),
        'resource/ui/hudplayerclass.res': lambda root: (ingame.patch_class(root), minmode.player_class(root),
                                                         blackwall.patch_class(root)),
        'resource/ui/hudammoweapons.res': lambda root: (ingame.patch_ammo(root), minmode.ammo(root)),
        'resource/ui/huddamageaccount.res': ingame.patch_damage,
        'resource/ui/mainmenuoverride.res': lambda root: menu.mainmenu(root, screens.hud_settings_popup),
        'resource/ui/matchmakingdashboard.res': menu.dashboard,
        'resource/ui/steamfriendpanel.res': menu.patch_friend,
        'resource/ui/dashboardpartymember.res': menu.patch_party_member,
        'resource/ui/classselection.res': menu.classselection,
        'resource/ui/charinfopanel.res': screens.charinfo,
        'resource/ui/charinfoloadoutsubpanel.res': screens.loadout_sub,
        'resource/ui/classloadoutpanel.res': loadout.class_loadout,
        'resource/ui/loadoutpresetpanel.res': loadout.preset_panel,
        'resource/ui/econ/backpackpanel.res': screens.backpack,
        'resource/ui/itemselectionpanel.res': screens.item_selection,
        'resource/ui/craftingpanel.res': screens.crafting,
        'resource/ui/craftingstatusdialog.res': screens.crafting_dialog,
        'resource/ui/newrecipefounddialog.res': screens.crafting_dialog,
        'resource/ui/votehud.res': extras.vote,
        'resource/ui/scoreboard.res': screens.scoreboard,
        'scripts/hudlayout.res': lambda root: (patch_hudlayout(root), minmode.layout(root)),
        'resource/ui/hudaccountpanel.res': ingame.patch_account,
        'resource/ui/hudhealthaccount.res': ingame.patch_health_account,
        'resource/ui/hudspellselection.res': ingame.patch_spell,
        'resource/ui/huditemeffectmeter_killstreak.res': lambda root: (ingame.patch_killstreak(root), minmode.killstreak(root)),
        'resource/ui/teammenu.res': menu.teammenu,
        'resource/ui/hudobjectiveflagpanel.res': patch_flagpanel,
        'resource/ui/flagstatus.res': patch_flagstatus,
        'resource/ui/basechat.res': ingame.patch_chat,
        'resource/ui/statsummary.res': screens.statsummary,
        'resource/ui/spectatorguihealth.res': ingame.patch_spec_health,
        'resource/ui/spectatortournamentguihealth.res': ingame.patch_tournament_health,
        'resource/ui/healthiconpanel.res': ingame.patch_health_icon,
        'resource/ui/freezepanelkillerhealth.res': patch_killer_health,
        'resource/ui/huddemomanpipes.res': ingame.patch_pipes,
        'resource/ui/huddemomancharge.res': lambda root: ingame.patch_charge(root, track=False),
        'resource/ui/hudbowcharge.res': ingame.patch_charge,
        'resource/ui/hudflamerocketcharge.res': ingame.patch_charge,
        'resource/ui/hudmediccharge.res': lambda root: (ingame.patch_uber(root), blackwall.patch_uber(root)),
        'resource/ui/hudkillstreaknotice.res': patch_streak_notice,
        'resource/ui/hudmatchstatus.res': lambda root: (ingame.patch_matchstatus(root), extras.match_doors(root)),
        'resource/ui/hudobjectivetimepanel.res': ingame.patch_timepanel,
        'resource/ui/hudroundcounter.res': ingame.patch_roundcounter,
        'resource/ui/hudobjectivekothtimepanel.res': ingame.patch_koth_timers,
        'resource/ui/hudstopwatch.res': ingame.patch_stopwatch,
        'resource/ui/hudpasstimeballstatus.res': ingame.patch_passtime,
        'resource/ui/hudobjectiveplayerdestruction.res': ingame.patch_player_destruction,
        'resource/ui/hudpasstimepassnotify.res': glass_code_frames,
        'resource/ui/winpanel.res': screens.winpanel,
        'resource/ui/hudarenawinpanel.res': screens.arena_winpanel,
        'resource/ui/freezepanel_basic.res': lambda root: (patch_freezepanel(root), blackwall.flatline_panels(root),
                                                           glass_itempanel(root)),
        'resource/ui/invitenotification.res': patch_invite,
        'resource/ui/statpanel_base.res': patch_statpanel,
        'resource/ui/hudtournament.res': lambda root: (patch_tournament(root),
                                                       ingame.patch_player_boxes(root, ready=True),
                                                       glass_code_frames(root)),
        'resource/ui/targetid.res': ingame.patch_targetid,
        'resource/ui/mapinfomenu.res': menu.mapinfo,
        'resource/ui/textwindow.res': menu.textwindow,
        'resource/ui/textwindow_sc.res': menu.textwindow,
        'resource/ui/textwindowcustomserver.res': menu.textwindow,
        'resource/ui/textwindowcustomserver_sc.res': menu.textwindow,
        'resource/ui/spectator.res': lambda root: (patch_spectator(root), glass_itempanel(root)),
        'resource/ui/spectatortournament.res': lambda root: (patch_spectator(root), glass_itempanel(root),
                                                             ingame.patch_player_boxes(root),
                                                             glass_code_frames(root)),
        'resource/ui/spectator_sc.res': lambda root: (patch_spectator(root), glass_itempanel(root)),  # Steam Controller
        'resource/ui/spectatorcoach.res': patch_coach,
        'resource/ui/revivedialog.res': patch_revive,
        'resource/ui/disguisestatuspanel.res': patch_disguise_status,
        'resource/ui/objectivestatusescort.res': patch_escort,
        'resource/ui/controlpointprogressbar.res': patch_cp_progress,
        'resource/ui/controlpointicon.res': patch_cp_icon,
        'resource/ui/hudrocketpack.res': patch_rocketpack,
        'resource/ui/hudinspectpanel.res': patch_inspect,
        'resource/ui/huditemattributetracker.res': patch_tracker,
        'resource/ui/pvprankpanel.res': menu.patch_rank,
        'resource/ui/econ/questviewsubpanel.res': quest_button,
        # the queue pages: Start Search switched off (no map picked, a friend without the game) was grey on crimson, next
        # to invisible (buttons_rest_colour), and their titles' letters were cut off (whole_letters)
        **{f'resource/ui/matchmakingdashboard{n}.res': queue_page for n in (
            'casualcriteria', 'comp', 'eventmatch', 'mvmcriteria')},
        **extras.RES,  # notification toasts, the casual match summary, MvM
    }
    if cardsize.OBJ_SIZES.get(picks.get('objsize'), 1.0) != 1.0:      # moves its two tracks; the stock file fits M
        custom[cardsize.TWO_CARTS] = lambda root: None
    if picks.get('panels') == 'glass':      # only its boxes' alpha; the stock file fits SOLID
        custom['resource/ui/hudweaponselection.res'] = glass_code_frames
    font_heights(open(os.path.join(work, 'resource/clientscheme.res'), encoding='utf-8', errors='replace').read())
    medic = os.path.join(work, 'resource', 'ui', 'hudmediccharge.res')
    if not os.path.exists(medic):
        write(medic, STOCK_MEDIC)
    killer = os.path.join(work, 'resource', 'ui', 'freezepanelkillerhealth.res')
    if not os.path.exists(killer):  # laid out from scratch anyway (patch_killer_health)
        write(killer, '"Resource/UI/FreezePanelKillerHealth.res"\n{\n}\n')
    flame = os.path.join(work, 'resource', 'ui', 'hudflamerocketcharge.res')
    if not os.path.exists(flame):  # the Dragon's Fury's charge-up loads this one; laid out by ingame.patch_charge
        write(flame, '"Resource/UI/HudFlameRocketCharge.res"\n{\n\t"ChargeMeter"\n\t{\n'
                     '\t\t"ControlName"\t"ContinuousProgressBar"\n\t\t"fieldName"\t"ChargeMeter"\n\t}\n}\n')
    shipped = 0
    kept_stock = []
    for dirpath, _, files in os.walk(work):
        for fn in files:
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, work).replace('\\', '/').lower()
            if not rel.endswith('.res') or rel in ('resource/clientscheme.res', 'resource/sourcescheme.res',
                                                  'resource/chatscheme.res'):
                continue
            try:
                shipped += ship_res(full, rel, custom)
            except Exception as e:  # noqa: BLE001  one file must not stop the whole HUD
                if kv.STRICT:
                    raise
                kept_stock.append((rel, e))
    print(f'  res files shipped: {shipped}')
    for rel, e in kept_stock:
        # a game update changed this file in a way the build does not know yet: TF2's own version is
        # used for it (it was not written), the rest of the HUD is built and installed as usual
        warn(f'{rel} could not be laid out ({type(e).__name__}: {e}); TF2\'s own is used')
    report_missing('laid out')

    client = build_scheme(open(os.path.join(work, 'resource/clientscheme.res'), encoding='utf-8', errors='replace').read())
    write(os.path.join(OUT, 'resource/clientscheme.res'), client)
    chat_src = os.path.join(work, 'resource/chatscheme.res')
    if os.path.exists(chat_src):
        write(os.path.join(OUT, 'resource/chatscheme.res'),
              build_chatscheme(open(chat_src, encoding='utf-8', errors='replace').read(), client))
    ss = os.path.join(work, 'resource/sourcescheme.res')
    if os.path.exists(ss):  # GameUI dialogs (loading window...) take their colours from here
        write(os.path.join(OUT, 'resource/sourcescheme.res'),
              retint_scheme(open(ss, encoding='utf-8', errors='replace').read()))
    os.makedirs(os.path.join(OUT, 'resource', 'fonts'), exist_ok=True)
    for fn in [fn for fn, _ in SHIPPED_FONTS] + [fn for fn, _ in linux_fonts.files()]:
        shutil.copy(os.path.join(HERE, 'fonts', fn), os.path.join(OUT, 'resource', 'fonts', fn.lower()))
    shutil.copy(os.path.join(HERE, 'fonts', 'OFL.txt'), os.path.join(OUT, 'resource', 'fonts', 'ofl.txt'))
    write(os.path.join(OUT, 'resource/ui/chatfilters.res'), ingame.chat_filters())
    dim = '120' if picks.panel_a(255) == 255 else '185'       # on GLASS the other time was lost over a bright scene
    write(os.path.join(OUT, 'scripts/hudanimations_rk.txt'), ANIMS.replace('@DIM', dim) + blackwall.anims(picks.get('lowhp') != 'off') + ingame.CHAT_ANIMS + ANIMS_HITMARKER + ANIMS_MENU + menu.XP_ANIMS)
    write(os.path.join(OUT, 'scripts/hudanimations_manifest.txt'),
          'hudanimations_manifest\n{\n\t"file"\t\t"scripts/hudanimations.txt"\n'
          '\t"file"\t\t"scripts/hudanimations_rk.txt"\n\t"file"\t\t"scripts/hudanimations_tf.txt"\n}\n')
    bg = 'background_reaper_video' if os.path.isfile(STILL) else 'background_reaper'  # see loading_still
    bgs = '\n'.join(f'\t{i}\t"{bg}"' for i in range(1, 5))
    write(os.path.join(OUT, 'scripts/chapterbackgrounds.txt'),
          f'"chapters"\n{{\n{bgs}\n}}\n"BackgroundMaps"\n{{\n{bgs}\n}}\n')
    if menu.VIDEO:
        # the main menu's class picture (TFCharacterImage) is the shade over the video (menu.mainmenu): the game
        # picks that picture from this file and hides the panel in a game. With the shade in the video's frames
        # (tools/video.py --shade) the panel shows nothing
        pic = 'mm_video' if menu.VIDEO_SHADED else 'mm_video_shade'   # see menu.mainmenu
        write(os.path.join(OUT, 'scripts/characterbackgrounds.txt'),
              '"CharacterBackgrounds"\n{\n\t"reaper_shade"\n\t{\n\t\t"image"\t"replay/thumbnails/rk/%s"\n'
              '\t\t"weight"\t"1"\n\t}\n}\n' % pic)
    game_menu(work)
    write(os.path.join(OUT, 'info.vdf'), f'"{HUD_NAME}"\n{{\n\t"ui_version"\t"3"\n}}\n')

    # HUD Settings' CARD SIZE, TARGET ID SIZE and OBJECTIVE SIZE, over the finished files. Each step's files are written
    # only when the whole step went through (no step reads back a file it wrote itself): a size that cannot be applied
    # (a game update moved what it scales) leaves all its panels at M, instead of half of them, or a stopped update
    for step, what in ((cardsize.apply, 'card size'), (cardsize.apply_tid, 'target ID size'),
                       (cardsize.apply_obj, 'objective size')):
        writes = {}
        kv.CURRENT[0] = what
        try:
            step(OUT, writes.__setitem__)
        except Exception as e:  # noqa: BLE001
            if kv.STRICT:
                raise
            warn(f'the {what} could not be applied ({type(e).__name__}: {e}); it stays at M')
            continue
        for path, text in writes.items():
            write(path, text)
    report_missing('sized')
    land_disguise()
    print('  generating artwork...')
    build_art.build(OUT, portraits=pdir)
    loadout.sounds(OUT)  # the loadout page's button sounds
    extras.crosshair_mine_cfg(OUT, own)  # the player's own crosshair, for HUD Settings' MINE
    print('  own crosshair kept: ' + ((own['cl_crosshair_file'] or 'the weapons\' own') if own else 'none yet'))
    print('  crosshair: ' + (extras.crosshair_pick(OUT, vpk.TF) or 'the game\'s own'))
    blackwall.sounds(OUT, vpk.TF)  # the Blackwall's sounds (near death, ÜberCharge full, the kill sound), in the HUD
    redirect_objective_materials()
    menu_video()
    intro_video()
    prune_textures(protect=(), refs_from=refs)   # in the stage every texture is the HUD's
    menu_music()


def land_disguise():
    """A Spy's new disguise: the game's animation shows the mask large in the middle of the screen and flies it to where
    the stock HUD has the portrait, the screen's corner. In ours it lands on its own place, wherever the layout and CARD
    SIZE have put the portrait (HudSpyDisguiseHide; MINMODE shares it, an animation has no second set of values)."""
    path = os.path.join(OUT, 'resource/ui/hudplayerclass.res')
    if not os.path.isfile(path):
        return
    root = kv.parse(open(path, encoding='utf-8').read())
    mask = kv.find(next(e[1] for e in root if isinstance(e[1], list)), 'PlayerStatusSpyOutlineImage')
    if mask is None:
        return
    x, y, w, h = (kv.get(mask, k, '0') for k in ('xpos', 'ypos', 'wide', 'tall'))
    path = os.path.join(OUT, 'scripts/hudanimations_rk.txt')
    text = open(path, encoding='utf-8').read()
    for var, stock, ours in (('Position', '3 413', f'{x} {y}'), ('Size', '55 55', f'{w} {h}')):
        line = f'\tAnimate PlayerStatusSpyOutlineImage\t{var}\t"%s"'
        text = text.replace(line % stock, line % ours)
    write(path, text)


def report_missing(done):
    """Panels the build lays out that TF2's files no longer have (a game update renamed or dropped them): one warning
    naming each, by file. The rest of the HUD is built as usual; those spots keep TF2's look."""
    found = kv.take_missing()
    if not found:
        return
    by_file = {}
    for rel, name, where in found:   # one entry per panel, every place of the build that looked for it
        by_file.setdefault(rel, {}).setdefault(name, []).append(where)
    count = sum(len(names) for names in by_file.values())
    warn(f'TF2\'s files no longer have {count} panel(s) the HUD expects, so they were not {done} (a game update?): '
         + '; '.join(f'{rel}: ' + ', '.join(f'{n} ({", ".join(w)})' for n, w in names.items())
                     for rel, names in sorted(by_file.items())))


PRELOAD = 'vguipreload.res'


def preloader():
    """Casual Preloader keeps its textures loaded through one line it adds to the HUD's main menu, a #base of a file in its
    own VPK. An update writes the menu anew and the line was gone until the preloader was installed again: the build adds
    it itself while that VPK is in tf/custom. Not in a build that is only made to be given to others."""
    if not ('--install' in sys.argv or IN_CUSTOM):
        return False
    folder = os.path.join(vpk.TF or '', 'custom')
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return False
    import doctor
    import struct
    for name in names:
        if name.lower() in ('_casual_preloader.vpk', '_casual_preloader_dir.vpk'):
            try:
                if 'resource/ui/' + PRELOAD in doctor.vpk_files(os.path.join(folder, name)):
                    return True
            except (OSError, ValueError, IndexError, struct.error):    # damaged, or open in another program
                pass
    return False


def ship_res(full, rel, custom):
    """One of TF2's .res files, laid out in the HUD's look and written into the HUD (True), or left to the game
    (False: nothing of ours changes it)."""
    kv.CURRENT[0] = rel
    text = open(full, encoding='utf-8', errors='replace').read()
    root = kv.parse(text)
    changed = reskin_res(root)
    changed |= strip_minmode(root)
    changed |= recolor_logos(root)
    changed |= score_lines(root, rel)
    if METER_FILE.search(rel) and not rel.endswith('killstreak.res'):  # first: the card patches refine it
        patch_meter_style(root)
        changed = True
    if rel in custom:
        custom[rel](root)
        changed = True
    elif rel.startswith('resource/ui/hud_obj_'):
        patch_building(root, rel)
        changed = True
    elif rel.startswith('resource/ui/notifications/'):
        patch_notification(root, rel)
        changed = True
    elif rel in NOTICES:
        patch_notice(root, rel)
        changed = True
    elif rel.startswith(('resource/ui/huditemeffectmeter', 'resource/ui/hudpowerupeffectmeter')):
        # hudpowerupeffectmeter: Mannpower's powerup charge, a meter like the others (the stock file had it
        # over the health card's foot)
        ingame.patch_meter(root, rel)
        changed = True
    elif screens.DIALOG_FILE.match(rel):
        screens.confirm_dialog(root)
        changed = True
    elif rel.startswith(MENU_DIRS):
        patch_menu(root, rel)
        changed = True
    changed |= buttons_rest_colour(root)
    if not changed:
        return False
    if rel != 'resource/ui/mainmenuoverride.res':
        fill_wide_screens(root)
    glass_panels(root, rel)
    shadows_behind(root)
    whole_letters(root)
    texts_on_dark(root, rel)
    unpin(root)
    if rel == 'resource/ui/mainmenuoverride.res' and preloader():
        root.insert(0, ['#base', PRELOAD, None])
    normalize_base(root)
    silence_other_health_warnings(root, rel)
    linux_texts(root)
    grey_low(root)
    write(os.path.join(OUT, rel), kv.dump(root) + '\n')
    return True


def grey_low(root):
    """TanDark is what the game's code writes the option names, boxes and ticks of Advanced Options in: light enough to
    read there, they looked switched off. A layout, or the scheme, that names it wants a dim text or line: that stays the
    HUD's low grey."""
    for ent in kv.walk(root):
        if isinstance(ent[1], str) and ent[1].lower() == 'tandark':
            ent[1] = 'RK_GreyLow'


def queue_page(root):
    """Start Search: crimson, and a lighter one under the pointer (the stock's moss green there)."""
    for blk in [ent[1] for ent in kv.walk(root) if isinstance(ent[1], list)]:
        if kv.get(blk, 'defaultBgColor_override') == 'GreenSolid':
            kv.set(blk, 'armedBgColor_override', '255 52 76 255')


def quest_button(root):
    """The contract map's Activate button: while it is switched off the game's code gives it a ground in TanDark, and
    the scheme's grey for what is switched off was lost on that. Black, as in the stock."""
    for ent in kv.walk(root):
        if ent[0] == 'ActivateButton' and isinstance(ent[1], list):
            kv.set(ent[1], 'disabledfgcolor2_override', '0 0 0 255')


def score_lines(root, rel=''):
    """The lines in SCORE_FONT and in ROW_FONT keep the stock's size, in a font of their own; True when there were any."""
    lines = []
    for blk in [root] + [ent[1] for ent in kv.walk(root) if isinstance(ent[1], list)]:
        bar = (kv.get(blk, 'ControlName') or '').lower().endswith('progressbar')     # it names a font, but has no text
        for ent in blk:
            if isinstance(ent[1], list):
                if rel in NO_FONT and NO_FONT[rel].match(ent[0]) and kv.get(ent[1], 'font') is None:
                    lines.append(ent)
                    kv.set(ent[1], 'font', ROW_LINE)
            elif ent[1].lower() == SCORE_FONT.lower():
                lines.append(ent)
                ent[1] = SCORE_LINE
            elif ent[1].lower() == ROW_FONT.lower() and 'font' in ent[0].lower() and not bar:   # (other keys use the word)
                lines.append(ent)
                ent[1] = ROW_LINE
    return bool(lines)


def row_font(stock):
    """The scoreboard's rows' text, screens.row_text units high on every screen from 600 lines up. Like the stock's font it
    has lines in pixels below 1200 lines, but none where the text is much smaller than elsewhere (14 pixels of 900)."""
    tall = screens.row_text()
    if not tall:
        return copy.deepcopy(stock)
    lines = [copy.deepcopy(sub[1]) for sub in stock
             if isinstance(sub[1], list) and (kv.get(sub[1], 'yres') or '').startswith('480 ')]
    for lo, hi in zip(RES_BANDS, RES_BANDS[1:]):
        if 600 <= lo < 1200:
            lines.append(font_block(GAME_FACE, tall * lo // 480, weight=900)[0][1] + [['yres', f'{lo} {hi - 1}', None]])
    lines.append(font_block(GAME_FACE, tall, weight=900)[0][1])
    for blk in lines:
        kv.set(blk, 'range', '0x0000 0x017F')
    return [[str(i + 1), blk, None] for i, blk in enumerate(lines)]


def linux_texts(root):
    """The updater is update.sh on Linux: the texts that name update.bat say so there."""
    for blk in [root] + [ent[1] for ent in kv.walk(root) if isinstance(ent[1], list)]:
        for i in range(len(blk) - 1, -1, -1):
            k, v, c = blk[i]
            if isinstance(v, str) and 'update.bat' in v and c is None:
                blk[i:i + 1] = [[k, v, linux_fonts.OTHERS], [k, v.replace('update.bat', 'update.sh'), linux_fonts.LINUX]]


def buttons_rest_colour(root):
    """A button paints its plain fgcolor (often the stock file's Black) until its first state change, when its
    defaultFgColor_override takes over: a button the game does not focus first (MAP INFO's BACK) stayed black on
    black until the pointer went over it. Its fgcolor is its resting colour now; without one of its own (the
    tournament box's Ready, the training's Replay, the store's Add to cart) the scheme's. Switched off, one with a light
    or a coloured ground of its own is written in black as in the stock: the scheme's grey is for the dark ones. Held
    down, the scheme's text is black for its red ground: one that paints no ground keeps the colour it has under the
    pointer. True when a text stood dark on dark so: the HUD ships that file then, whatever else it changes in it (the
    pages of the map's intro and of the round)."""
    unread = False
    for blk in [ent[1] for ent in kv.walk(root) if isinstance(ent[1], list)]:
        if 'button' not in (kv.get(blk, 'ControlName') or '').lower():
            continue
        rest, first = kv.get(blk, 'defaultFgColor_override'), kv.get(blk, 'fgcolor')
        if rest is not None:
            unread |= dark_text(first) and not dark_text(rest)
            kv.set(blk, 'fgcolor', rest)
        elif dark_text(first):
            unread = True
            kv.set(blk, 'fgcolor', 'Button.TextColor')
        if lit_ground(kv.get(blk, 'defaultBgColor_override')) and kv.get(blk, 'disabledfgcolor2_override') is None:
            kv.set(blk, 'disabledfgcolor2_override', '0 0 0 255')
        if kv.get(blk, 'paintbackground') == '0' and kv.get(blk, 'depressedFgColor_override') is None:
            kv.set(blk, 'depressedFgColor_override', kv.get(blk, 'armedFgColor_override') or 'Button.ArmedTextColor')
    return unread


FONT_TALL = {}              # by name, lowercase: the line height of the fonts that grow with the screen (font_heights)


def font_heights(scheme_text):
    """The scheme's fonts and the HUD's own, for whole_letters."""
    FONT_TALL.clear()
    fonts = kv.find(kv.find(kv.parse(scheme_text), 'Scheme'), 'Fonts') or []
    own = {**RK_FONTS, **ingame.FONTS, **menu.FONTS, **loadout.FONTS, **extras.FONTS}
    for name, blk in [(f[0], f[1]) for f in fonts] + list(own.items()):
        first = next((e[1] for e in blk if isinstance(e[1], list)), None) if isinstance(blk, list) else None
        tall = None if first is None or kv.get(first, 'yres') is not None else kv.get(first, 'tall')
        if tall and digits(tall):
            FONT_TALL[name.lower()] = int(tall)


def whole_letters(root):
    """The stock's letters are capitals of two sizes: its labels are a few units lower than a line of their font. In
    this HUD's font the feet of a g or a p stood out of them and were cut off ("Competitive", "Party"). Such a label is
    as high as its line, its text stays where it was, and it takes no clicks from what it reaches over now. Not one
    that others are pinned to, nor one with a ground or a frame of its own, nor one hidden by its height (0)."""
    ents = [ent for ent in kv.walk(root) if isinstance(ent[1], list)]
    held = {(kv.get(ent[1], 'pin_to_sibling') or '').lower() for ent in ents} - {''}
    for name, blk, *_ in ents:
        tall, y = kv.get(blk, 'tall') or '', kv.get(blk, 'ypos') or ''
        line = FONT_TALL.get((kv.get(blk, 'font') or '').lower())
        if line is None or not (kv.get(blk, 'ControlName') or '').lower().endswith('label') or name.lower() in held \
                or not digits(tall) or not 0 < int(tall) <= line - 3 or line - int(tall) >= 12 \
                or not re.fullmatch(r'[rc]?-?\d{1,4}', y) \
                or any(kv.get(blk, k) not in (None, '0', '') for k in ('wrap', 'centerwrap', 'border', 'paintbackground',
                                                                       'pin_to_sibling')) \
                or any(e[0].lower().endswith('_minmode') for e in blk):
            continue
        where, more = (kv.get(blk, 'textAlignment') or 'west').lower(), line - int(tall)
        if not where.startswith(('north', 'south')):    # its middle stays: as much over it as under it
            more += more % 2
        up = 0 if where.startswith('north') else more if where.startswith('south') else more // 2
        kv.setmany(blk, tall=int(tall) + more, ypos=moved_down(y, -up), mouseinputenabled=0)
        # its place under a condition goes the same way (a casual match's score stood low in its bar)
        for key, cond, *_ in blk:
            place = kv.get(cond, 'ypos') or '' if isinstance(cond, list) and key.lower().startswith('if_') else ''
            if re.fullmatch(r'[rc]?-?\d{1,4}', place) and kv.get(cond, 'tall') is None:
                kv.set(cond, 'ypos', moved_down(place, -up))


def moved_down(y, d):
    """A place from the top (12), the foot (r12) or the middle (c12, c-12) of the parent, d units further down."""
    if y[0] in 'rc':
        return y[0] + str(int(y[1:]) + (-d if y[0] == 'r' else d))
    return str(int(y) + d)


def lit_ground(val):
    """A button's own ground, light or coloured: by its numbers, or its name in the scheme (SaleGreen, TanDark)."""
    val = SCHEME_BY_NAME.get((val or '').lower(), val or '')
    n = val.split()
    if len(n) in (3, 4) and all(map(digits, n)):
        return luma(val) >= 75 and (len(n) == 3 or int(n[3]) >= 128)
    return 'green' in val.lower()


def dark_text(val, under=90):
    """A text colour too dark for this HUD's black cards: a neutral grey, by its numbers or its name in the scheme."""
    val = SCHEME_BY_NAME.get((val or '').lower(), val or '')
    m = re.fullmatch(r'\s*(\d+)\s+(\d+)\s+(\d+)(?:\s+\d+)?\s*', val)
    return m is not None and luma(val) < under and max(map(int, m.groups())) - min(map(int, m.groups())) <= 12


SCHEME_BY_NAME = {k.lower(): v for k, v in SCHEME_COLORS.items()}
INK_TITLE, INK_TEXT = '236 232 232 255', '206 202 206 255'
ON_DARK = ('resource/ui/explanationpopup.res', 'resource/ui/steamworkshopitem.res')   # laid on such a card by the game


def texts_on_dark(root, rel):
    """The stock's light tan cards (the help bubbles behind the "?" buttons, the workshop's page) are black here, and
    their texts were still the stock's dark brown: next to invisible. Light now, like the store's filter names, dark
    grey on dark grey. Only training's modes keep a light card: their pictures are brown drawings for one."""
    if rel == 'resource/ui/training/modeselection/modepanel.res':
        frame = next((e[1] for e in kv.walk(root) if e[0] == 'ImageFrame'), None)
        if frame is not None:
            kv.remove(frame, 'border')
            kv.setmany(frame, bgcolor_override='206 200 198 255', PaintBackgroundType=0)
        return
    def walk(node, card):
        for ent in node:
            if not isinstance(ent[1], list):
                continue
            blk, ctl = ent[1], (kv.get(ent[1], 'ControlName') or '').lower()
            on = card or ctl == 'cexplanationpopup' or \
                (kv.get(blk, 'border') or '').lower() == 'mainmenuhighlightborder'
            if 'label' in ctl and (kv.get(blk, 'fgcolor') or '').lower() == 'storedarktan':
                kv.set(blk, 'fgcolor', '160 156 160 255')
            if on and 'label' in ctl:
                for key in ('fgcolor', 'fgcolor_override'):
                    if dark_text(kv.get(blk, key)):
                        kv.set(blk, key, INK_TITLE if 'title' in ent[0].lower() else INK_TEXT)
            # a drop-down list or a text field without a light ground of its own (Select Style's list): what is
            # picked or typed in it was the stock's dim brown, a dim grey on the black dialog
            if ctl.endswith(('combobox', 'textentry')) and not lit_ground(kv.get(blk, 'bgcolor_override')):
                for key in ('fgcolor_override', 'selectionTextColor_override'):
                    if dark_text(kv.get(blk, key), 140):
                        kv.set(blk, key, INK_TITLE)
            walk(blk, on)
    walk(root, rel in ON_DARK)


def shadows_behind(root):
    """A label's drop shadow (its twin named ...Dropshadow) at the label's own zpos: which draws on top was left to
    the order of the files. One step behind the label now, everywhere."""
    for blk in [root] + [ent[1] for ent in kv.walk(root) if isinstance(ent[1], list)]:
        for e in blk:
            if not isinstance(e[1], list) or not e[0].lower().endswith('dropshadow'):
                continue
            main = kv.find(blk, e[0][:-len('dropshadow')])
            if main is None:
                continue
            try:
                z = int(float(kv.get(main, 'zpos', 0)))
                if int(float(kv.get(e[1], 'zpos', 0))) >= z:
                    kv.set(e[1], 'zpos', z - 1)
            except (ValueError, OverflowError):   # no number, or 'inf': that shadow is left as it is
                pass


def fill_wide_screens(root):
    """The menus' scenes are 16:9 pictures right-aligned at the screen's height (RK_Scene: 'rs1', 'o1.778'); wider
    screens (21:9) were black to their left. A copy stretched over the whole screen goes behind each: hidden on 16:9
    and narrower, it fills the sides on wider ones."""
    for body in (e[1] for e in root if isinstance(e[1], list)):
        for name in ('RK_Scene', 'RK_SceneC'):
            blk = kv.find(body, name)
            if blk is None or str(kv.get(blk, 'wide')) != 'o1.778' or kv.find(body, name + 'Fill') is not None:
                continue
            fill = copy.deepcopy(blk)
            kv.setmany(fill, fieldName=name + 'Fill', xpos=0, wide='f0', zpos=int(kv.get(blk, 'zpos', 0)) - 1)
            body.insert(body.index(next(e for e in body if e[1] is blk)), [name + 'Fill', fill, None])


def clear_sound_cache(dst):
    """TF2 keeps the start of a mod's sounds in .sound.cache files; after the kill sound changes, a stale one plays a
    broken mix of the old and the new sound. They go (in the installed HUD, wherever update.bat ran from, and any
    named after the HUD beside it in tf/custom) and TF2 writes fresh ones."""
    found = []
    for base in {os.path.normcase(os.path.abspath(p)) for p in (dst, OUT)}:
        for d, subs, files in os.walk(base):
            subs[:] = _not_links(d, subs)   # what a link points to is not the HUD's
            found += [os.path.join(d, f) for f in files if f.lower().endswith('.sound.cache')]
    custom = os.path.dirname(os.path.abspath(dst))
    if os.path.isdir(custom):
        found += [os.path.join(custom, f) for f in os.listdir(custom)
                  if f.lower().startswith(HUD_NAME.lower()) and f.lower().endswith('.sound.cache')]
    for f in found:
        try:
            os.remove(f)
        except OSError:
            pass


def is_our_install(path):
    """A folder of this HUD: its info.vdf's root key is the HUD's name (a word in a comment of another mod's is not)."""
    return kv.root(os.path.join(path, 'info.vdf'))[0] == HUD_NAME


OS_FILES = {'desktop.ini', 'thumbs.db', '.ds_store'}       # what Windows / macOS leave in folders
MANIFEST = 'rk_installed.txt'   # in an installed copy (tf/custom/reaper-hud): every file that install put there
BUILT = 'rk_built.txt'          # in the project folder: every file the last build made in the HUD's parts
LEGACY = owner.LEGACY           # every file the repository shipped before those lists existed
PENDING = 'rk_pending.txt'      # in the project folder: what the picks still have to change in TF2 (game_settings)
_key = owner.key                # a path as compared ('/' between folders; lowercase on Windows)
free_name = owner.free_name     # a name that overwrites nothing (not for a backup of the player's: owner.backup_name)


def is_project(path):
    """A project folder of the HUD (a git clone, a ZIP with the build): someone's work, never deleted or replaced."""
    return os.path.exists(os.path.join(path, '.git')) or os.path.isdir(os.path.join(path, 'tools'))


def _raise(e):
    raise e


_NAME_SURROGATE = 0x20000000   # a Windows reparse point that names another place (IsReparseTagNameSurrogate): a
                               # symbolic link, a junction; not one a program keeps a file in (a OneDrive file, say)


def _linked(st):
    """st (an lstat) is of a link: a symbolic link, or on Windows a junction or another reparse point naming another
    place (os.path.islink and os.walk take a junction for a folder of its own)."""
    if stat.S_ISLNK(st.st_mode):
        return True
    if not getattr(st, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return False
    tag = getattr(st, 'st_reparse_tag', None)   # (none before Python 3.8: any reparse point is taken for a link)
    return tag is None or bool(tag & _NAME_SURROGATE)


def is_link(path):
    """path is a link (_linked). In the HUD's folders a link is an entry of its own, like a file: never looked into
    or followed (what it points to is somewhere else, not the HUD's), the player's (a build makes none), and moved
    as itself. OSError when it cannot be looked at."""
    return _linked(os.lstat(path))


def _link_or_unknown(path):
    """is_link, and True when path cannot be looked at: never written into or gone into on a guess."""
    try:
        return is_link(path)
    except OSError:
        return True


def _not_links(d, subs):
    """The folders in subs (names in d) that are no link, for os.walk to go into: one that cannot be looked at is left
    out too (never gone into on a guess)."""
    keep = []
    for s in subs:
        try:
            if not is_link(os.path.join(d, s)):
                keep.append(s)
        except OSError:
            pass
    return keep


def _folders_in(root):
    """root and every folder under it, deepest first, for taking away the empty ones: a link is no folder here (never
    looked into)."""
    found = []
    for d, subs, _ in os.walk(root):
        subs[:] = _not_links(d, subs)
        found.append(d)
    return found[::-1]


def links_in(root):
    """The links in root (is_link), as paths relative to it with '/'; ['.'] when root itself is one. OSError when a
    folder in it cannot be read."""
    if is_link(root):
        return ['.']
    return [rel for rel in files_in(root) if is_link(os.path.join(root, *rel.split('/')))]


def files_in(root):
    """Every file under root, as paths relative to it with '/', and every link (is_link: an entry of its own, never
    looked into). A folder in it that cannot be read raises OSError: a list with a gap would let what is in that
    folder be taken for nothing (and the player's files there be lost)."""
    out = []
    for d, subs, fs in os.walk(root, onerror=_raise):
        links = [s for s in subs if is_link(os.path.join(d, s))]
        subs[:] = [s for s in subs if s not in links]
        out += [os.path.relpath(os.path.join(d, f), root).replace(os.sep, '/') for f in fs + links]
    return out


def empty_folders(root, parts=None):
    """The folders with nothing in them under root (or under its `parts`), as paths relative to root with '/'. A
    folder of the player's is theirs like a file, empty or not: carried over too (hold_theirs, install_copy). A link
    is not looked into (files_in names it). OSError when a folder cannot be read, as files_in."""
    tops = [root] if parts is None else [os.path.join(root, e) for e in parts if os.path.isdir(os.path.join(root, e))
                                         and not is_link(os.path.join(root, e))]
    out = []
    for top in tops:
        for d, subs, fs in os.walk(top, onerror=_raise):
            if not subs and not fs and os.path.normpath(d) != os.path.normpath(root):
                out.append(os.path.relpath(d, root).replace(os.sep, '/'))
            subs[:] = [s for s in subs if not is_link(os.path.join(d, s))]
    return out


def with_folders(rels):
    """Every path in rels and every folder on its way, as compared (_key): all the names they take in a folder."""
    out = set()
    for rel in rels:
        parts = rel.rstrip('/').split('/')
        out.update(_key('/'.join(parts[:i])) for i in range(1, len(parts) + 1))
    return out


def install_files():
    """What an install of this build puts in tf/custom: [(source, path in the install)]. A link of the player's in the
    project folder (is_link) is not among them: it stays there, and a copy of it would not be the link."""
    out = []
    for entry in HUD_PARTS + ('README.txt', 'LICENSE.txt'):
        src = os.path.join(OUT, entry)
        if os.path.lexists(src) and is_link(src):
            continue
        if os.path.isdir(src):
            out += [(os.path.join(src, *rel.split('/')), entry + '/' + rel) for rel in files_in(src)
                    if not is_link(os.path.join(src, *rel.split('/')))]
        elif os.path.isfile(src):
            out.append((src, entry))
    return out


_listed = owner.read_list


_DIGESTS = {}


def _made_by_hud(path, rel):
    """A file a build made without git or a list (before rk_built.txt / rk_installed.txt): the menu music under a game
    track's name, the picked kill sound. Known by its content (music/menu.mp3 / .wav, tools/sounds/ks_*.wav, unchanged
    since 1.0), so a file of the player's under such a name stays the player's."""
    r = rel.lower()
    name = r.rsplit('/', 1)[-1]
    music = r.startswith('sound/ui/') and name.startswith('gamestartup') and r.endswith(('.mp3', '.wav'))
    if not music and r != 'sound/ui/killsound.wav':
        return False
    if not _DIGESTS:
        import doctor
        _DIGESTS['music'] = {doctor.digest(MUSIC[:-4] + e) for e in ('.mp3', '.wav')} - {None}
        _DIGESTS['kill'] = {doctor.digest(os.path.join(blackwall.SND, n + '.wav'))
                            for n, *_ in blackwall.KILLSOUNDS} - {None}
    import doctor
    return doctor.digest(path) in _DIGESTS['music' if music else 'kill']


def owned_files(path, listing, parts=None):
    """Whose the files in a copy of the HUD are (an install, another copy, the project folder): (the HUD's, the
    player's), as paths relative to it. The HUD's: the ones the list its last install or build kept names (`listing`:
    rk_installed.txt / rk_built.txt; with none yet, every file the repository has shipped: LEGACY), the files of the
    version checked out there when it is a git checkout (owner.shipped: a new version's new files), the music and kill
    sound a build made (by content, _made_by_hud), the lists themselves, the sound caches TF2 writes and the system's
    files. Every other file, at any depth and under any name, is the player's, and so is every link (is_link: a
    build makes none, whatever path it is at). parts: only files under these entries.
    OSError when the list is there but cannot be read, or a folder cannot be read: whose a file is is not guessed."""
    owned = _listed(os.path.join(path, listing), whole=True)   # raises when there but unreadable or damaged
    if owned is None:   # no list yet (an install or a build before the lists existed): the repository's
        owned = _listed(LEGACY) or set()
    # and the files the version checked out there holds: update.bat fetches a new version with git before the build
    # that lists its new files (owner.shipped; none when the folder is no git checkout)
    owned = owned | owner.shipped(path)
    own = {_key(n) for n in (MANIFEST, BUILT, PENDING, 'info.vdf', 'README.txt', 'LICENSE.txt')}
    rels = files_in(path) if parts is None else part_files(path, parts)
    hud, theirs = [], []
    for rel in rels:
        name = rel.lower().rsplit('/', 1)[-1]
        full = os.path.join(path, *rel.split('/'))
        if is_link(full):
            theirs.append(rel)
        elif (_key(rel) in owned or _key(rel) in own or name.endswith('.sound.cache') or name in OS_FILES
                or _made_by_hud(full, rel)):
            hud.append(rel)
        else:
            theirs.append(rel)
    return hud, theirs


def part_files(root, parts):
    """The files under root's `parts` (folders or single files), as paths relative to root with '/'; a part that is a
    link is one entry (is_link), as a file is."""
    rels = []
    for entry in parts:
        full = os.path.join(root, entry)
        if os.path.lexists(full) and is_link(full):
            rels.append(entry)
        elif os.path.isdir(full):
            rels += [entry + '/' + r for r in files_in(full)]
        elif os.path.isfile(full):
            rels.append(entry)
    return rels


def load_pending():
    """PENDING: {change: None (every config, not begun) or {config's path: None (not begun) or (the value, the config's
    size:time before, the fingerprint of what was written) when it was being written and its record could not be kept
    after}}. A line is a change alone; a change and a config's path after a tab; or that, 'sent', the value, the
    size:time and the fingerprint (an older line has none). OSError when the file is there but cannot be read."""
    out = {}
    path = os.path.join(OUT, PENDING)
    if not os.path.lexists(path):
        return out
    with open(path, encoding='utf-8-sig', errors='surrogateescape') as f:
        lines = f.read().splitlines()
    for line in lines:
        if not line.strip() or line.startswith('#'):
            continue
        parts = line.split('\t')
        change = parts[0].strip()
        if len(parts) < 2 or not parts[1].strip():
            out[change] = None
        elif out.get(change, ()) is not None:
            state = None
            if len(parts) >= 5 and parts[2] == 'sent':
                state = (parts[3], parts[4], parts[5] if len(parts) >= 6 and parts[5] else None)
            out.setdefault(change, {})[parts[1]] = state
    return out


def save_pending(items):
    """PENDING written whole (picks.write_store), or gone when nothing is left; raises when it cannot be written."""
    import picks
    path = os.path.join(OUT, PENDING)
    lines = []
    for change in sorted(items):
        where = items[change] if isinstance(items, dict) else None
        if where is None:
            lines.append(change)
            continue
        for p in sorted(where):
            state = where[p] if isinstance(where, dict) else None
            if state is None:
                lines.append(f'{change}\t{p}')
            else:
                lines.append('\t'.join([change, p, 'sent'] + [x for x in state if x]))
    if lines:
        picks.write_store(path, '\n'.join(lines) + '\n')
    elif os.path.lexists(path):
        os.remove(path)


def settle(state, cvar, data, now):
    """A one-time change that was being written to a config when its record could not be kept after ('sent': the
    value, the config's size:time before, the fingerprint of what was written), settled from the config as it was read
    now (extras.config_snapshot: its bytes, its size:time): 'done' (it is what was written), 'redo' (exactly as it was
    before: the write never landed) or 'theirs' (written since, by the player or TF2: kept as it is)."""
    value, before, written = state
    if written and hashlib.sha1(data).hexdigest() == written:
        return 'done'
    if not written and extras.cvar_in(data, cvar) == value:   # an older record, without the fingerprint
        return 'done'
    return 'redo' if now == before else 'theirs'


def game_settings(pending):
    """What the HUD's settings change outside the HUD, once it is in place: TF2's own crosshair and the target ID's
    strength in TF2's configs (extras: tf/cfg and the Steam Cloud's copies), another mod's kill sound set aside for
    the picked one or put back (blackwall).

    Each config is read once (extras.config_snapshot), and all that is decided about it comes from that one read: the
    changes made with every build while their pick holds (crosshair 0 for a HUD crosshair, 255 for GLASS / SOLID; the
    next build makes them again) and the one-time changes in `pending` (PENDING), each settled for that config. A
    config that cannot be read now (or looked at: access denied, held open) is not written at all this time, not even
    for the every-build changes, so everything it has waiting stays exactly as it was; only a config known not to be
    there is left out (extras.config_places), and a change not begun anywhere yet waits whole while a Steam Cloud
    folder cannot be listed. Each config is then written once, with all of its changes, and only while it is still as
    it was read (extras.write_config): a change another program made to it meanwhile stays, and its changes wait.

    Before any config is written, PENDING says which one-time changes are being written to it, how it was before and
    the fingerprint of what is written ('sent'); after, it keeps only those that could not be made, each for that
    config alone, reported. A record that cannot be kept before means no one-time change now (they wait for the next
    update), and no write at all to a config with a 'sent' line still to be made; one that cannot be kept after is
    settled by the next update from the configs themselves (settle): what was written is done, a config written since
    is the player's and is not changed again, one exactly as it was before gets the change."""
    import picks
    if not vpk.TF:
        return
    tid = picks.get('tidbg')
    every, jobs = {}, {}
    if extras.crosshair_pick(OUT, vpk.TF) in [n for n, _, _ in extras.CROSSHAIRS]:
        every['crosshair'] = '0'
    if tid in ('glass', 'solid'):
        every['tf_hud_target_id_alpha'] = str(extras.TID_ALPHA[tid])
    if 'crosshair_on' in pending and extras.crosshair_choice() in ('default', 'mine'):
        jobs['crosshair_on'] = ('crosshair', '1', pending['crosshair_on'])
    if 'tid_see' in pending and tid == 'see':
        jobs['tid_see'] = ('tf_hud_target_id_alpha', str(extras.TID_ALPHA['see']), pending['tid_see'])
    found, unsure, unlisted = extras.config_places(vpk.TF)
    for folder, e in unlisted:
        warn(f'the Steam Cloud\'s folder {folder} could not be read ({e}), so TF2\'s settings in it are not known this '
             'time: they are changed by the next update' + (', and so are the one-time changes your new HUD Settings '
                                                             'picks make in every config' if any(
                                                                 jobs[c][2] is None for c in jobs) else ''))
    configs = {}   # config, as compared: [its path, {change: its state in PENDING}] (one per file, however spelled)
    for p in found + list(unsure):
        configs.setdefault(extras.config_key(p), [p, {}])
    known = list(configs)   # the configs there now: those a change not begun anywhere yet is for
    whole = {}     # a change not begun anywhere, kept as it is: not every config it is for is known now
    for change in sorted(jobs):
        where = jobs[change][2]
        if where is None and unlisted:
            whole[change] = None
        elif where is None:
            for k in known:
                configs[k][1][change] = None
        else:
            for p, state in where.items():
                mine = configs.setdefault(extras.config_key(p), [p, {}])[1]
                if mine.get(change) is None:   # one file named twice: a 'sent' line is what tells how it went
                    mine[change] = state
    kept = {}      # change: {config: state} that stay exactly as they are (a config that cannot be read now)
    sent = {}      # change: {config: 'sent' state} for the configs about to be written
    writes = []    # [path, as read, as written, {one-time change: (setting, value)}, its changes, a 'sent' line redone]
    for p, mine in configs.values():
        try:
            data, now = extras.config_snapshot(p)
        except OSError as e:
            if extras.not_there(e):
                continue   # no such config (any more): nothing to change (TF2's defaults are these values)
            for change, state in mine.items():
                kept.setdefault(change, {})[p] = state
            warn(f'TF2\'s settings at {p} could not be read ({e}); nothing in it was changed, and its changes are made '
                 'by the next update')
            continue
        plan, redo = {}, False
        for change, state in sorted(mine.items()):
            cvar, value, _ = jobs[change]
            if state is None or settle(state, cvar, data, now) == 'redo':
                plan[change] = (cvar, value)
                redo = redo or state is not None
        changes = dict(every)
        changes.update(plan.values())
        new = extras.cvars_applied(data, changes)
        if new == data:
            continue   # all of it is so already
        writes.append([p, data, new, plan, changes, redo])
        for change, (cvar, value) in plan.items():
            sent.setdefault(change, {})[p] = (value, now, hashlib.sha1(new).hexdigest())
    record = dict(whole)
    for part in (kept, sent):
        for change, where in part.items():
            record.setdefault(change, {}).update(where)
    try:
        save_pending(record)   # what is being written, before any config is
    except OSError as e:
        warn(f'{os.path.join(OUT, PENDING)} could not be updated ({e}), so the one-time changes to TF2\'s settings '
             'wait for the next update')
        record = None
        for w in writes:   # those made with every build still are, but not in a config whose 'sent' line still has to
            # be made: written now, it would be taken for the player's change next time
            w[2], w[3], w[4] = (w[1] if w[5] else extras.cvars_applied(w[1], every)), {}, dict(every)
    left = dict(whole)
    for change, where in kept.items():
        left.setdefault(change, {}).update(where)
    said = set()
    for p, data, new, mine, changes, _ in writes:
        if new == data:
            continue
        r = extras.write_config(p, data, new)
        if r == extras.CHANGED:   # what this config had changed, for the lines below
            for cvar in changes:
                if extras.cvar_in(data, cvar) != extras.cvar_in(new, cvar):
                    said.add({'crosshair': 'crosshair_on' if 'crosshair_on' in mine else 'off'}.get(
                        cvar, 'tid_see' if 'tid_see' in mine else 'alpha'))
        elif r != extras.SAME:
            warn(f'TF2\'s settings at {p} were not changed: {r}. Its changes are made by the next update (close TF2 '
                 f'and Steam, then run {owner.UPDATER} again)')
            for change in mine:
                left.setdefault(change, {})[p] = None
    for key, text in (('off', 'TF2\'s own crosshair turned off in its settings (the HUD draws the picked one)'),
                      ('crosshair_on', 'TF2\'s own crosshair turned back on in its settings (DEFAULT / MINE picked)'),
                      ('alpha', f"target ID background strength set to {extras.TID_ALPHA.get(tid, 100)} in TF2's settings"),
                      ('tid_see', f"target ID background strength set to {extras.TID_ALPHA['see']} in TF2's settings")):
        if key in said:
            print('  ' + text)
    if record is not None:
        try:
            save_pending(left)
        except OSError as e:
            warn(f'{os.path.join(OUT, PENDING)} could not be updated ({e}); the next update checks those configs '
                 'before changing them again')
    try:
        blackwall.other_sounds(OUT, vpk.TF)
    except OSError as e:
        warn(f'another mod\'s kill sound could not be set aside or put back for your pick ({e}); the next update '
             'tries again')


def preflight_install():
    """Before anything changes (the settings' marks, TF2's config, kill sounds, other copies): an update stopped halfway
    is put back first, then an install that would have to stop, over a project folder or another mod at
    tf/custom/reaper-hud, or over a copy that is or holds a link of the player's (stop_for_links), stops here and
    leaves all as it was."""
    if IN_CUSTOM or not vpk.TF:
        return
    dst = os.path.join(vpk.TF, 'custom', HUD_NAME)
    old = os.path.join(vpk.TF, 'rk_install_old')
    if os.path.isdir(old) and not os.path.exists(dst):   # stopped between moving the copy out and the new one in
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        os.rename(old, dst)
        print(f'  put back the copy an earlier update had moved out -> {dst}')
    if not os.path.isdir(dst):
        return
    vdf = os.path.join(dst, 'info.vdf')
    if is_project(dst) or (os.path.isfile(vdf) and not is_our_install(dst)):
        what = 'a project folder of the HUD (.git / tools)' if is_project(dst) else 'another mod'
        print(f'ERROR: {dst} is {what}, so the update stopped before changing anything (your HUD Settings picks')
        print(f'       were not read and wait for the next update). Run {owner.UPDATER} from that folder instead, or move it')
        print(f'       out of tf/custom, then run {owner.UPDATER} here again.')
        sys.exit(1)
    try:
        links = links_in(dst) if is_our_install(dst) else []
    except OSError as e:   # a folder of it that cannot be read could hide a link: nothing is guessed
        print(f'ERROR: {dst} could not be read in full ({e}),')
        print('       so the update stopped before changing anything (your HUD Settings picks were not read and wait')
        print('       for the next update). Close what may have it open (an Explorer window, an antivirus scan) and run')
        print(f'       {owner.UPDATER} again.')
        sys.exit(1)
    if links:
        stop_for_links(dst, links)


def stop_for_links(dst, links):
    """An install over a copy that is, or holds, a link of the player's (is_link) stops before changing anything:
    the install copies the HUD into place, and a copy of a link would not be the link."""
    what = 'is a link to a folder somewhere else' if links == ['.'] else (
        'holds a link of yours (to a folder or file somewhere else): ' + ', '.join(links[:5])
        + (' ...' if len(links) > 5 else ''))
    print(f'ERROR: {dst} {what}.')
    print('       An install copies the HUD into place, and a copy of a link would not be the link, so the update')
    print('       stopped before changing anything (your HUD Settings picks were not read and wait for the next')
    print(f'       update). Move the link out of that place, run {owner.UPDATER} again, then put the link back.')
    sys.exit(1)


def install_copy(dst):
    """This build into tf/custom/reaper-hud. The HUD's files are replaced and the player's files in it (owned_files)
    and their folders with nothing in them stay where they are; one where the HUD now has a file (or a folder) of its
    own is kept beside it as <name>.rk_yours, past every name there, a folder's too; so is a folder of the player's on
    the way to one, where the HUD has a file now (one new name for all that is in it). Without an
    info.vdf of the HUD's, the folder is moved whole to tf/custom_disabled instead. A list of what was put there
    (MANIFEST) is for the next update. All is put together in tf/rk_install_new first and swapped in at the end: a
    failure on the way leaves the copy that was there (preflight_install puts back one stopped between the two
    renames). Returns (the player's files kept, those kept as .rk_yours)."""
    stage = os.path.join(vpk.TF, 'rk_install_new')   # in tf, not tf/custom: TF2 does not load it
    old = os.path.join(vpk.TF, 'rk_install_old')
    if os.path.isdir(old):
        if not os.path.exists(dst):   # stopped between the two renames (preflight_install puts it back first too)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.rename(old, dst)
            if is_project(dst) or (os.path.isfile(os.path.join(dst, 'info.vdf')) and not is_our_install(dst)):
                raise OSError(f'{dst} is a project folder or another mod, put back where it was; not replaced')
        elif links_in(old):   # left by an older updater with a link of the player's in it: never deleted, kept whole
            print(f'  moved what an earlier update left in {old} (a link of yours is in it) -> {move_aside(old)}')
        else:   # left after a swap that went through: its player files are in dst already
            owner.delete_tree(old, must=True)
    if os.path.isdir(stage):   # a stage left by an install that stopped: only the HUD's new files
        owner.delete_tree(stage, must=True)
    new = install_files()
    ours = os.path.isdir(dst) and is_our_install(dst)
    links = links_in(dst) if ours else []   # (preflight_install stops on these before anything changes)
    if links:
        raise OSError(f'{dst} is or holds a link of yours ({", ".join(links[:5])}); a copy of it would not be the '
                      f'link: move it out of there, run {owner.UPDATER} again, then put it back')
    theirs = owned_files(dst, MANIFEST)[1] + [d + '/' for d in empty_folders(dst)] if ours else []
    new_keys = {_key(rel) for _, rel in new}
    new_dirs = with_folders([rel for _, rel in new]) - new_keys
    taken = with_folders([rel for _, rel in new] + theirs)   # every name there, a folder's too (an empty one as well)
    copies, folders, clashes, renamed = [], [], [], {}
    for rel in theirs:   # where each file and folder of the player's goes in the new copy
        parts = rel.rstrip('/').split('/')
        for i in range(1, len(parts)):   # a folder on the way whose name a file of the HUD's takes now: kept beside it
            k = _key('/'.join(parts[:i]))
            if k in new_keys:
                if k not in renamed:
                    renamed[k] = owner.next_name('/'.join(parts[:i]) + '.rk_yours', taken)
                    taken.add(_key(renamed[k]))
                    clashes.append(renamed[k] + '/')
                parts[:i] = renamed[k].split('/')
        to = '/'.join(parts)
        if _key(to) in new_keys or (not rel.endswith('/') and _key(to) in new_dirs):
            # the HUD has a file (or a folder) of its own here now: the player's is kept beside it, one past the
            # highest .rk_yours number there (owner.next_name: the newest is the highest)
            to = owner.next_name(to + '.rk_yours', taken)
            taken.add(_key(to))
            clashes.append(to + ('/' if rel.endswith('/') else ''))
        if rel.endswith('/'):
            folders.append(to)
        else:
            copies.append((os.path.join(dst, *rel.split('/')), to))
    aside = None
    try:
        for src, rel in new + copies:
            to = os.path.join(stage, *rel.split('/'))
            os.makedirs(os.path.dirname(to), exist_ok=True)
            shutil.copy2(src, to)
        for rel in folders:
            os.makedirs(os.path.join(stage, *rel.split('/')), exist_ok=True)
        with open(os.path.join(stage, MANIFEST), 'w', encoding='utf-8') as f:
            f.write('\n'.join(sorted(rel for _, rel in new)) + '\n')
        os.makedirs(os.path.dirname(dst), exist_ok=True)   # a first install: tf/custom may not be there yet
        if os.path.isdir(dst) and not ours:   # no info.vdf of the HUD's: not known to be its copy, kept whole
            aside = move_aside(dst)
        moved = False
        if os.path.isdir(dst):
            os.rename(dst, old)
            moved = True
        try:
            os.rename(stage, dst)
        except OSError as e:   # the folder that was there goes back where it was
            back = old if moved else aside
            if back and not os.path.exists(dst):
                try:
                    os.rename(back, dst)
                except OSError:
                    e.left_at = back   # main says where it is now, with all its files
            raise
    except OSError:
        owner.delete_tree(stage)
        raise
    if aside:
        print(f'  {dst} held no info.vdf of the HUD, so it was moved whole to {aside}')
    owner.delete_tree(old)
    return theirs, clashes


def move_aside(path):
    """A folder out of tf/custom into tf/custom_disabled under a free name (as tools/doctor.py moves mods): nothing
    deleted, and moving it back restores it. One rename, on the same drive: the folder moves whole or not at all (a
    program holding one of its files open stops it with OSError, and the folder stays as it was; a copy and delete
    would leave it split between the two places)."""
    disabled = os.path.join(vpk.TF, 'custom_disabled')
    os.makedirs(disabled, exist_ok=True)
    name, n = os.path.basename(path), 2
    to = os.path.join(disabled, name)
    while os.path.lexists(to):
        to = os.path.join(disabled, f'{name} ({n})')
        n += 1
    os.rename(path, to)
    return to


def remove_other_copies(keep):
    """Two copies of the HUD in tf/custom load together and mix their files (counters drawn from one copy's
    layout with the other's panels go missing or land off screen). Another copy (an older custom/reaper-hud, an extra
    ZIP folder) holding only the HUD's files (owned_files) is moved out of tf/custom and deleted; one holding any file
    of the player's, or any folder with nothing in it, is moved to tf/custom_disabled whole; a project folder (with
    .git or tools) is only reported. A copy that cannot be moved (a program has a file of it open) is reported and
    left; the update goes on."""
    custom = os.path.join(vpk.TF, 'custom')
    if not os.path.isdir(custom):
        return
    for entry in sorted(os.listdir(custom)):
        p = os.path.join(custom, entry)
        if not os.path.isdir(p) or os.path.normcase(os.path.abspath(p)) == os.path.normcase(os.path.abspath(keep)):
            continue
        if not is_our_install(p):
            continue
        if is_project(p):
            warn(f'another The Reaper HUD folder is in tf/custom and loads together with this one: {p}. It is a '
                 'project folder (.git / tools), so it was left alone: delete one of them (keep the one you run '
                 f'{owner.UPDATER} in), then restart TF2.')
            continue
        try:
            if is_link(p) or owned_files(p, MANIFEST)[1] or empty_folders(p):   # an empty folder is the player's too,
                to = move_aside(p)                                                # and a link (the link itself moves)
                print(f'moved another copy of the HUD out of tf/custom (it holds files or folders of yours, or is a '
                      f'link of yours; nothing was deleted) -> {to}')
            else:   # out of tf/custom first, in one step: a copy with a file held open is not left half deleted
                trash = free_name(os.path.join(vpk.TF, 'rk_remove_' + entry))
                os.rename(p, trash)
                owner.delete_tree(trash)
                print('removed another copy of the HUD (two copies mix their files) ->', p)
                if os.path.lexists(trash):
                    warn(f'the other copy of the HUD is out of tf/custom, but not all of it could be deleted: what is '
                         f'left (only the HUD\'s files) is in {trash}, where TF2 does not load it. Delete it later.')
        except OSError as e:   # the copy is whole where it was: one rename moves it or nothing (move_aside)
            warn(f'another copy of the HUD loads together with this one and could not be moved out of tf/custom '
                 f'({e}): {p}. Nothing in it was changed. Close what has its files open (TF2, an Explorer window, '
                 f'an antivirus scan) and run {owner.UPDATER} again, or move that folder out of tf/custom yourself.')


def normalize_base(node):
    """Lowercase #base include paths and convert backslashes for Linux case-sensitive filesystems."""
    for ent in node:
        if ent[0].lower() == '#base' and isinstance(ent[1], str):
            ent[1] = ent[1].replace('\\', '/').lower()


def silence_other_health_warnings(root, rel):
    """Prevent non-player health panels (spectator, target ID, killcam, disguise, match status) from firing
    HudHealthDyingPulse and playing the player's low-HP Blackwall sound when viewing a low-HP teammate."""
    if rel == 'resource/ui/hudplayerhealth.res':
        return
    for ent in kv.walk(root):
        if not isinstance(ent[1], list):
            continue
        blk = ent[1]
        ctrl = (kv.get(blk, 'ControlName') or '').lower()
        fld = (kv.get(blk, 'fieldName') or '').lower()
        if kv.get(blk, 'HealthDeathWarning') is not None or ctrl == 'ctfspectatorguihealth' or fld == 'spectatorguihealth':
            kv.set(blk, 'HealthDeathWarning', '0.0')


def set_desktop_icon(ico):
    """Point the Steam desktop shortcut at the HUD's icon (Windows only)."""
    if os.name != 'nt':
        return
    url = os.path.join(os.path.expanduser('~'), 'Desktop', 'Team Fortress 2.url')
    if not os.path.exists(url):
        return
    # bytes: Windows writes shortcut files in the system's code page (a Turkish ç in a path as E7), which read as
    # UTF-8 and written back would turn into replacement characters, the original icon's line (;orig) included
    try:
        ico_b = ico.encode('ascii')
    except UnicodeEncodeError:   # a path a shortcut file may not hold as written: the icon stays as it is
        print('desktop shortcut icon left as it is (the HUD\'s path has letters outside plain ASCII)')
        return
    try:
        with open(url, 'rb') as f:
            data = f.read()
        nl = b'\r\n' if b'\r\n' in data else b'\n'
        lines = data.splitlines()
        if not any(l.startswith(b';orig ') for l in lines):
            lines += [b';orig ' + l for l in lines if l.startswith(b'IconFile=')]
        new = nl.join(b'IconFile=' + ico_b if l.startswith(b'IconFile=') else l for l in lines) + nl
        if new == data:
            return
        with open(url, 'r+b') as f:   # (not emptied before it is known that it can be written)
            f.write(new)
            f.truncate()
    except OSError as e:   # read-only, held open, or Windows' controlled folder access keeps programs off the desktop
        print(f'desktop shortcut icon left as it is ({e})')
        return
    print('desktop shortcut icon ->', ico)


if __name__ == '__main__':
    term.colours()
    main()
