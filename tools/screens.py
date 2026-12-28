"""Full-screen menus: main menu, top bar, class / team select, inventory, crafting, scoreboard, win panel."""
import math
import os

import re

import kv
import speedo

# the HUD's version (VERSION at the project root): shown small in the main menu's bottom right corner, and the
# number of the GitHub release
VERSION = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'VERSION'),
               encoding='utf-8').read().strip()

T = 'replay/thumbnails/rk/'
SCENE = '../console/background_reaper_widescreen'
TEXT = '236 232 232 255'
GREY = '138 132 138 255'
RED = '224 26 46 255'
OFF = 9999  # parks a panel off screen; code can still toggle it without it showing up
# the inventory's pages (class loadout, backpack, item picker, crafting) start this far down the screen, in units: the
# inventory's property sheet starts under the frame's title bar and its tabs take tabheight + yoffset (34) of it
# (measured in game in 0.3: the LOADOUT tab's top at 37, the class cards at 93 with class_ypos 40)
PAGE_Y = 53


def _root(root):
    return next(e[1] for e in root if isinstance(e[1], list))


def _block(name, entries):
    return [[k, v if isinstance(v, list) else str(v), None] for k, v in entries.items()]


def add(body, name, entries, first=False):
    if kv._none(body, record=True):     # a panel gone from TF2's own file (kv.py)
        return
    kv.remove(body, name)
    ent = [name, _block(name, entries), None]
    if first:
        body.insert(1, ent)
    else:
        body.append(ent)


def image(name, x, y, w, h, img, z=0, drawcolor=None, **extra):
    e = {'ControlName': 'ImagePanel', 'fieldName': name, 'xpos': x, 'ypos': y, 'zpos': z, 'wide': w, 'tall': h,
         'visible': 1, 'enabled': 1, 'scaleImage': 1, 'image': img, 'mouseinputenabled': 0}
    if drawcolor:
        e['drawcolor'] = drawcolor
    e.update(extra)
    return e


def box(name, x, y, w, h, z=0, bg=None, border=None):
    e = {'ControlName': 'EditablePanel', 'fieldName': name, 'xpos': x, 'ypos': y, 'zpos': z, 'wide': w, 'tall': h,
         'visible': 1, 'enabled': 1, 'mouseinputenabled': 0}
    if bg:
        e['bgcolor_override'] = bg
        e['PaintBackgroundType'] = 0
    if border:
        e['border'] = border
        e['paintborder'] = 1
    return e


def scene_backdrop(body, z=-30, shade=150):
    """The menu scene behind a full-screen menu, dimmed so the UI on top stays readable."""
    add(body, 'RK_Scene', image('RK_Scene', 0, 0, 'f0', 480, SCENE, z=z), first=True)
    add(body, 'RK_SceneShade', image('RK_SceneShade', 0, 0, 'f0', 480, T + 'shade_full', z=z + 1,
                                     drawcolor=f'255 255 255 {shade}'), first=True)


# ------------------------------------------------------------------ main menu
# The main menu itself (and its top bar, rank card, friends) is laid out in menu.py, from the style preview.


# ------------------------------------------------------------------ HUD Settings popup
# vgui res files cannot open a new window, so the popup reuses the stock MOTD panel: the main menu code shows it on
# "motd_show" and hides it on "motd_hide". Its news widgets are parked and replaced with the layout picker.
# The two layouts are the plain / *_minmode keys of the in-game cards (ingame.py, INNER); picking one sets
# cl_hud_minmode and reloads the HUD.
LAYOUT_OPTIONS = [  # (button, preview art, cl_hud_minmode, name, description)
    ('RK_LayoutCentred', 'layout_centred', 0, 'CENTRED', 'Health and ammo either side of the crosshair (default)'),
    ('RK_LayoutMin', 'layout_minmode', 1, 'MINMODE', 'Bare numbers either side, no cards'),
]
POPUP_W, POPUP_H = 640, 414  # under the rest: the CROSSHAIR row from y 252, the KILL SOUND row from y 330
CHARACTER_OPTIONS = (('RK_Char3D', '3D MODEL', 1), ('RK_Char2D', '2D IMAGE', 0))  # cl_hud_playerclass_use_playermodel
# QUICK FIXES, the right column: console commands players look up when the game acts up, one click each
# (button, command, what it does)
QUICK_X = 376
QUICK_FIXES = [
    ('FIX SOUND', 'snd_restart', 'Stops broken, looping sounds'),
    ('RELOAD HUD', 'hud_reloadscheme', 'Fixes broken HUD colours and panels'),
    ('FIX PLAYERS', 'record fix; stop', 'Fixes invisible players and animations'),
    ('PRACTICE MAP', 'map itemtest', 'Loads itemtest, a map to practise on'),
    ('DEMO PLAYER', 'demoui', 'Opens the demo player'),
    ('RECONNECT', 'retry', 'Reconnects to the last server'),
]
# what a button runs when it is more than the command it shows: after the loadout's BLU preview (r_skin 1, see
# TEAM_PREVIEW) every model on the practice map would be drawn blue
QUICK_FIX_RUN = {'map itemtest': 'r_skin 0; map itemtest'}


def hud_settings_button(body, i, y):
    """'HUD Settings' entry at the end of the left column, drawn like the stock entries above it."""
    blk = _block('RK_HudSettingsButton', {
        'ControlName': 'CExImageButton', 'fieldName': 'RK_HudSettingsButton', 'autoResize': 0, 'visible': 1,
        'enabled': 1, 'tabPosition': 0, 'labelText': '', 'dulltext': 0, 'brighttext': 0, 'default': 1,
        'Command': 'motd_show', 'sound_depressed': 'UI/buttonclick.wav', 'sound_released': 'UI/buttonclickrelease.wav'})
    kv.remove(body, 'RK_HudSettingsButton')
    body.append(['RK_HudSettingsButton', blk, None])


def label_block(name, x, y, w, h, text, font, fg, align='west', z=2):
    return {'ControlName': 'CExLabel', 'fieldName': name, 'xpos': x, 'ypos': y, 'zpos': z, 'wide': w, 'tall': h,
            'visible': 1, 'enabled': 1, 'labelText': text, 'textAlignment': align, 'font': font, 'fgcolor': fg}


def hud_settings_popup(motd):
    if motd is None:     # the main menu's MOTD panel gone from TF2's file: no HUD Settings popup rather than no HUD
        kv.missing('MOTD_Panel')
        return
    kv.setmany(motd, xpos='c-%d' % (POPUP_W // 2), ypos=34, zpos=60, wide=POPUP_W, tall=POPUP_H, border='',
               paintborder=0, PaintBackgroundType=0, bgcolor_override='0 0 0 0')
    for e in motd:
        if isinstance(e[1], list) and e[0].startswith('MOTD_') and e[0] != 'MOTD_CloseButton':
            kv.setmany(e[1], xpos=OFF, visible=0)
    kv.setmany(kv.find(motd, 'MOTD_CloseButton'), xpos=POPUP_W - 30, ypos=14, zpos=10, wide=14, tall=14)
    add(motd, 'RK_PopupBG', image('RK_PopupBG', 0, 0, POPUP_W, POPUP_H, T + 'popup', z=-1))
    add(motd, 'RK_PopupTitle', label_block('RK_PopupTitle', 22, 12, 250, 24, 'HUD SETTINGS', 'RK_Title', TEXT))
    add(motd, 'RK_PopupSection', label_block('RK_PopupSection', 22, 42, QUICK_X - 36, 12, 'HEALTH AND AMMO LAYOUT',
                                             'RK_Mono', RED))
    for i, (name, img, mode, title, desc) in enumerate(LAYOUT_OPTIONS):
        x = 22 + i * 168
        blk = _block(name, {'fieldName': name, 'visible': 1, 'enabled': 1, 'tabPosition': 0,
                            'sound_depressed': 'UI/buttonclick.wav', 'sound_released': 'UI/buttonclickrelease.wav',
                            'sound_armed': 'UI/buttonrollover.wav'})
        kv.remove(motd, name)
        motd.append([name, blk, None])
        card_button(motd, blk, img, x, 60, 160, 90, f'engine cl_hud_minmode {mode}; hud_reloadscheme')
        # the main menu runs "engine ..." commands only when they reach it: two levels up from inside MOTD_Panel,
        # like the stock close button
        kv.set(blk, 'actionsignallevel', 2)
        for suffix, y, text, font, color in (('Name', 154, title, 'RK_Menu', TEXT),
                                             ('Desc', 168, desc, 'RK_Small', GREY)):
            add(motd, name + suffix, label_block(name + suffix, x, y, 160, 12, text, font, color))
    note(motd, 'RK_PopupNote0', 184, 'Applies instantly. Same as cl_hud_minmode 0 / 1 in the console.',
         w=QUICK_X - 36)
    import picks
    # PLAYER CHARACTER: the live 3D model or TF2's own 2D class art on the ID card (the game's own setting, no reload)
    add(motd, 'RK_PopupSection2', label_block('RK_PopupSection2', 22, 202, QUICK_X - 36, 12, 'PLAYER CHARACTER',
                                              'RK_Mono', RED))
    for i, (name, img, title, value) in enumerate((('RK_Char3D', 'char_3d', '3D MODEL', 1),
                                                   ('RK_Char2D', 'char_2d', '2D IMAGE', 0))):
        preview_card(motd, name, img, 22 + i * 168, 218, 160, 90, title,
                     f'engine cl_hud_playerclass_use_playermodel {value}')
    note(motd, 'RK_PopupNote3', 326, 'Applies instantly. Same as cl_hud_playerclass_use_playermodel 1 / 0.',
         w=QUICK_X - 36)
    add(motd, 'RK_PopupDivider', {'ControlName': 'ImagePanel', 'fieldName': 'RK_PopupDivider', 'xpos': QUICK_X - 14,
                                  'ypos': 44, 'zpos': 2, 'wide': 1, 'tall': 290, 'visible': 1, 'enabled': 1,
                                  'fillcolor': '224 26 46 90'})
    add(motd, 'RK_PopupSection3', label_block('RK_PopupSection3', QUICK_X, 42, POPUP_W - QUICK_X - 22, 12,
                                              'QUICK FIXES', 'RK_Mono', RED))
    for i, (text, command, desc) in enumerate(QUICK_FIXES):
        y = 60 + i * 31
        popup_button(motd, f'RK_Fix{i}', QUICK_X, y, text, f'engine {QUICK_FIX_RUN.get(command, command)}')
        for suffix, dy, label_text, color in (('Desc', -1, desc, '200 196 198 255'), ('Cmd', 9, command, RED)):
            add(motd, f'RK_Fix{i}{suffix}', label_block(f'RK_Fix{i}{suffix}', QUICK_X + 100, y + dy,
                                                        POPUP_W - QUICK_X - 118, 10, label_text, 'RK_Small', color))
    # DISTANCE: where the health and ammo cards sit (picks.py: through update.bat, like the kill sound)
    divider(motd, 'RK_PopupDivider1', 344)
    add(motd, 'RK_PopupDistSection', label_block('RK_PopupDistSection', 22, 350, 300, 12,
                                                 'HEALTH AND AMMO DISTANCE', 'RK_Mono', RED))
    for i, (value, title) in enumerate(DISTANCES):
        preview_card(motd, f'RK_Dist_{value}', f'dist_{value}', 22 + i * 152, 366, 144, 81, title,
                     picks.command('spread', value))
    note(motd, 'RK_PopupNote1', 466, 'Pick one, close TF2 and run update.bat. MINMODE follows the distance.',
         w=330)
    # CARD SIZE: the health and ammo cards smaller or larger (cardsize.py; MINMODE keeps its size)
    add(motd, 'RK_PopupCardSizeLabel', label_block('RK_PopupCardSizeLabel', 410, 465, 70, 14, 'CARD SIZE',
                                                   'RK_Small', RED))
    for i, value in enumerate(('s', 'm', 'l')):
        popup_button(motd, f'RK_CardSize_{value}', 480 + i * 46, 464, value.upper(),
                     picks.command('cardsize', value), w=40, h=14)
    # HEALTH BAR: the health card's bar, CLASSIC (the thin gauge) or PILLAR (ingame.GAUGES); beside it LOW HP GLITCH
    # (blackwall.anims): the Blackwall's screen at low health, or only the red card. Both are the health card's, four
    # cards in one row like DISTANCE
    divider(motd, 'RK_PopupDivider6', HB_Y - 6)
    half = 2 * 152
    add(motd, 'RK_PopupHpBarSection', label_block('RK_PopupHpBarSection', 22, HB_Y, 280, 12, 'HEALTH BAR',
                                                  'RK_Mono', RED))
    add(motd, 'RK_PopupLowHpLabel', label_block('RK_PopupLowHpLabel', 22 + half, HB_Y, 280, 12, 'LOW HP GLITCH',
                                                'RK_Mono', RED))
    for i, (setting, value, title) in enumerate((('hpbar', 'classic', 'CLASSIC'), ('hpbar', 'pillar', 'PILLAR'),
                                                 ('lowhp', 'on', 'ON'), ('lowhp', 'off', 'OFF'))):
        name = f'RK_HpBar_{value}' if setting == 'hpbar' else f'RK_LowHp_{value}'
        preview_card(motd, name, f'{setting}_{value}', 22 + i * 152, HB_Y + 16, 144, 81, title,
                     picks.command(setting, value))
    note(motd, 'RK_PopupNote10', HB_Y + 116, 'PILLAR: a wider bar with a scale; overheal fills it in white.', w=half - 10)
    note(motd, 'RK_PopupNote11', HB_Y + 116, 'OFF: the health card only turns red, no screen glitch or sound.',
         w=half - 10, x=22 + half)
    note(motd, 'RK_PopupNote12', HB_Y + 128, 'Pick one, close TF2 and run update.bat.', w=POPUP_W - 44)
    tx = 22 + 2 * 168 + 20
    # PANELS: the HUD's panels solid, or glass that lets the scene through (picks.GLASS_A, picks.panel_a; the health
    # card's gauge and the ÜberCharge bar keep an opaque housing under their segment sheets)
    divider(motd, 'RK_PopupDivider7', PL_Y - 6)
    add(motd, 'RK_PopupPanelsSection', label_block('RK_PopupPanelsSection', 22, PL_Y, 300, 12, 'PANELS', 'RK_Mono',
                                                   RED))
    for i, (value, title) in enumerate((('solid', 'SOLID'), ('glass', 'GLASS'))):
        preview_card(motd, f'RK_Panels_{value}', f'panels_{value}', 22 + i * 168, PL_Y + 16, 160, 90, title,
                     picks.command('panels', value))
    blk = label_block('RK_PopupNote13', tx, PL_Y + 16, POPUP_W - tx - 22, 60, 'GLASS: everything the HUD shows '
                      'while you play lets the scene show through: cards, meters, kill feed, notices, menus and the '
                      'scoreboard. Pick one, close TF2 and run update.bat.', 'RK_Small', '128 124 130 255')
    blk.update(wrap=1, textAlignment='north-west')
    add(motd, 'RK_PopupNote13', blk)
    # CROSSHAIR: the HUD's own crosshairs (extras.py) and their size
    divider(motd, 'RK_PopupDivider2', XH_Y - 6)
    import extras
    extras.crosshair_section(motd, XH_Y, add, label_block, card_button, _block, RED, GREY, POPUP_W)
    nx = 22 + (len(extras.CROSSHAIRS) + 3) * (extras.XH_CARD + 8) + 6
    # SIZE under the note
    add(motd, 'RK_PopupSizeLabel', label_block('RK_PopupSizeLabel', nx, XH_Y + 57, 40, 14, 'SIZE', 'RK_Small', RED))
    for i, value in enumerate(('s', 'm', 'l')):
        popup_button(motd, f'RK_XhSize_{value}', nx + 44 + i * 36, XH_Y + 56, value.upper(),
                     picks.command('xhsize', value), w=34, h=14)
    # SPEEDOMETER: the player's speed under the crosshair, or not (speedo.py)
    divider(motd, 'RK_PopupDivider9', SP_Y - 6)
    add(motd, 'RK_PopupSpeedoSection', label_block('RK_PopupSpeedoSection', 22, SP_Y, 300, 12, 'SPEEDOMETER', 'RK_Mono',
                                                   RED))
    for i, value in enumerate(('off', 'on')):
        preview_card(motd, f'RK_Speedo_{value}', f'speedo_{value}', 22 + i * 168, SP_Y + 16, 160, 90, value.upper(),
                     picks.command('speedo', value))
    blk = label_block('RK_PopupNote16', tx, SP_Y + 16, POPUP_W - tx - 22, 60, 'ON: how fast you move, as a small grey '
                      'number under the crosshair. A Scout runs at 400, a Soldier at 240. Pick one, close TF2 and run '
                      'update.bat.', 'RK_Small', '128 124 130 255')
    blk.update(wrap=1, textAlignment='north-west')
    add(motd, 'RK_PopupNote16', blk)
    # TARGET ID BACKGROUND: the target ID's card see-through (the game's alpha 100), glass or solid (255, and a glass
    # or dark card after update.bat); the alpha applies at once, the card with update.bat. On the right its SIZE
    # (cardsize.apply_tid)
    divider(motd, 'RK_PopupDivider5', TB_Y - 6)
    add(motd, 'RK_PopupTidBgSection', label_block('RK_PopupTidBgSection', 22, TB_Y, 300, 12, 'TARGET ID BACKGROUND',
                                                  'RK_Mono', RED))
    for i, (value, title, alpha) in enumerate((('see', 'SEE-THROUGH', 100), ('glass', 'GLASS', 255),
                                               ('solid', 'SOLID', 255))):
        preview_card(motd, f'RK_TidBg_{value}', f'tidbg_{value}', 22 + i * 152, TB_Y + 16, 144, 81, title,
                     f'engine tf_hud_target_id_alpha {alpha}; host_writeconfig {picks.SETTINGS["tidbg"][0]}{value}')
    note(motd, 'RK_PopupNote9', TB_Y + 116, 'GLASS: a clear card, SOLID: a dark one, for bright maps. Their strength '
         'applies at once, the card itself after you close TF2 and run update.bat.')
    rx = 22 + 3 * 152 + 12
    add(motd, 'RK_PopupTidLabel', label_block('RK_PopupTidLabel', rx, TB_Y, 140, 12, 'TARGET ID SIZE', 'RK_Mono', RED))
    for i, value in enumerate(('m', 'l', 'xl')):
        popup_button(motd, f'RK_TidSize_{value}', rx + i * 40, TB_Y + 18, value.upper(),
                     picks.command('tidsize', value), w=36, h=14)
    blk = label_block('RK_PopupNote8', rx, TB_Y + 36, POPUP_W - rx - 22, 60, 'Bigger names, building info, '
                      'Uber and health for whom or what you look at. Pick one, close TF2 and run update.bat.',
                      'RK_Small', '128 124 130 255')
    blk.update(wrap=1, textAlignment='north-west')
    add(motd, 'RK_PopupNote8', blk)
    # OBJECTIVE SIZE: the payload track and the control points smaller or larger (cardsize.apply_obj)
    divider(motd, 'RK_PopupDivider8', OB_Y - 6)
    add(motd, 'RK_PopupObjSection', label_block('RK_PopupObjSection', 22, OB_Y, 300, 12, 'OBJECTIVE SIZE', 'RK_Mono',
                                                RED))
    for i, (value, title) in enumerate((('s', 'S'), ('m', 'M'), ('l', 'L'))):
        preview_card(motd, f'RK_ObjSize_{value}', f'objsize_{value}', 22 + i * 152, OB_Y + 16, 144, 81, title,
                     picks.command('objsize', value))
    blk = label_block('RK_PopupNote14', rx, OB_Y + 16, POPUP_W - rx - 22, 70, 'The payload track and the control '
                      'points at the bottom, and the capture ring by them. Pick one, close TF2 and run update.bat.',
                      'RK_Small', '128 124 130 255')
    blk.update(wrap=1, textAlignment='north-west')
    add(motd, 'RK_PopupNote14', blk)
    # KILL SOUND: the Blackwall's kill sounds (blackwall.py), the build makes the pick TF2's kill sound
    divider(motd, 'RK_PopupDivider3', KS_Y - 6)
    import blackwall
    blackwall.killsound_section(motd, KS_Y, add, label_block, card_button, _block, RED, GREY, POPUP_W)
    # DEATH SCREEN: the flatline screen over the death cam, or not (blackwall.py)
    divider(motd, 'RK_PopupDivider4', DS_Y - 6)
    add(motd, 'RK_PopupDeathSection', label_block('RK_PopupDeathSection', 22, DS_Y, 300, 12, 'DEATH SCREEN',
                                                  'RK_Mono', RED))
    for i, (value, title) in enumerate((('off', 'OFF'), ('flatline', 'FLATLINE'))):
        preview_card(motd, f'RK_Death_{value}', f'death_{value}', 22 + i * 168, DS_Y + 16, 160, 90, title,
                     picks.command('flatline', 'on' if value == 'flatline' else 'off'))
    # RESPAWN TIMER SIZE: the "Respawn in" card at the top while dead (build.RESPAWN_SIZES), on the right
    rx = 22 + 3 * 152 + 12
    add(motd, 'RK_PopupRespawnLabel', label_block('RK_PopupRespawnLabel', rx, DS_Y, 160, 12, 'RESPAWN TIMER SIZE',
                                                  'RK_Mono', RED))
    for i, value in enumerate(('s', 'm', 'l')):
        popup_button(motd, f'RK_RespawnSize_{value}', rx + i * 40, DS_Y + 18, value.upper(),
                     picks.command('respawnsize', value), w=36, h=14)
    blk = label_block('RK_PopupNote15', rx, DS_Y + 36, POPUP_W - rx - 22, 60, 'The respawn countdown at the top '
                      'while you are dead. Pick one, close TF2 and run update.bat.', 'RK_Small', '128 124 130 255')
    blk.update(wrap=1, textAlignment='north-west')
    add(motd, 'RK_PopupNote15', blk)
    note(motd, 'RK_PopupNote7', DS_Y + 124, 'FLATLINE: Cyberpunk 2077\'s death screen over the death cam. Pick one, '
         'close TF2 and run update.bat.')
    mark_picks(motd)
    scroll(motd)
    fit_popup(motd)


# HUD Settings' rows under the top two columns, in the scrolling part (y: the popup's units)
DISTANCES = (('close', 'CLOSE'), ('wide', 'WIDE'), ('corners', 'CORNERS'), ('cornersplus', 'CORNERS+'))
# in the order: the health card (DISTANCE above, HEALTH BAR), PANELS, CROSSHAIR, SPEEDOMETER, TARGET ID, OBJECTIVE SIZE,
# KILL SOUND, DEATH SCREEN
HB_Y = 488
PL_Y = HB_Y + 152
XH_Y = PL_Y + 146
SP_Y = XH_Y + 82
TB_Y = SP_Y + 146
OB_Y = TB_Y + 138
KS_Y = OB_Y + 124
DS_Y = KS_Y + 86
SCROLL_Y = 40   # the scrolling part starts under the title; the title, the frame and the close button stay


def divider(motd, name, y):
    add(motd, name, {'ControlName': 'ImagePanel', 'fieldName': name, 'xpos': 22, 'ypos': y, 'zpos': 2,
                     'wide': POPUP_W - 44, 'tall': 1, 'visible': 1, 'enabled': 1, 'fillcolor': '224 26 46 90'})


def preview_card(motd, name, img, x, y, w, h, title, command):
    """A picture card (its crimson-framed twin under the pointer) with its name under it."""
    blk = _block(name, {'fieldName': name, 'visible': 1, 'enabled': 1, 'tabPosition': 0,
                        'sound_depressed': 'UI/buttonclick.wav', 'sound_released': 'UI/buttonclickrelease.wav',
                        'sound_armed': 'UI/buttonrollover.wav'})
    kv.remove(motd, name)
    motd.append([name, blk, None])
    card_button(motd, blk, img, x, y, w, h, command)
    kv.set(blk, 'actionsignallevel', 2)
    add(motd, name + 'Name', label_block(name + 'Name', x, y + h + 3, w, 12, title, 'RK_Menu', TEXT))


def scroll(motd):
    """Everything under the title goes into a scrolling panel (TF2's CExScrollingEditablePanel, as in the casual
    map picker): the mouse wheel or the bar at the right scrolls it. Inside it a button is one level deeper, so its
    command climbs one level more to reach the main menu."""
    keep = {'RK_PopupBG', 'RK_PopupTitle'}
    inner = []
    for e in list(motd):
        if isinstance(e[1], list) and e[0].startswith('RK_') and e[0] not in keep:
            motd.remove(e)
            y = kv.get(e[1], 'ypos')
            if y is not None and re.fullmatch(r'-?[0-9]{1,9}', str(y)):   # a whole number (the popup's own blocks)
                kv.set(e[1], 'ypos', int(y) - SCROLL_Y)
            level = kv.get(e[1], 'actionsignallevel')
            if level is not None:
                kv.set(e[1], 'actionsignallevel', int(level) + 1)
            inner.append(e)
    kv.remove(motd, 'RK_PopupScroll')
    blk = _block('RK_PopupScroll', {
        'ControlName': 'CExScrollingEditablePanel', 'fieldName': 'RK_PopupScroll', 'xpos': 0, 'ypos': SCROLL_Y,
        'zpos': 5, 'wide': POPUP_W - 8, 'tall': POPUP_H - SCROLL_Y - 8, 'visible': 1, 'enabled': 1,
        'paintbackground': 0, 'allow_mouse_wheel_to_scroll': 1, 'mouseinputenabled': 1, 'bottom_buffer': 12,
        'skip_autoresize': 1})
    bar = _block('ScrollBar', {'ControlName': 'ScrollBar', 'FieldName': 'ScrollBar', 'xpos': 'rs1-4', 'ypos': 0,
                               'tall': 'f0', 'wide': 4, 'zpos': 1000, 'nobuttons': 1, 'proportionaltoparent': 1})
    bar.append(['Slider', _block('Slider', {'fgcolor_override': RED}), None])
    for b in ('UpButton', 'DownButton'):
        bar.append([b, _block(b, {'ControlName': 'Button', 'FieldName': b, 'visible': 0}), None])
    blk.append(['ScrollBar', bar, None])
    blk.extend(inner)
    motd.append(['RK_PopupScroll', blk, None])


def fit_popup(motd):
    """The window on a screen narrower than itself (5:4; EDGE): as wide as the screen, and what is in it a hair closer
    together. Its sides were off the screen, the scroll bar and the edge of the close button with them."""
    if not EDGE:
        return
    w = POPUP_W - 2 * EDGE
    left, k = 8, (w - 20) / (POPUP_W - 40)     # what stands from 22 to 622 in the window, from 8 to 12 short of its end

    def squeeze(blocks):
        for e in blocks:
            if not isinstance(e[1], list) or not e[0].startswith('RK_') or e[0] in ('RK_PopupBG', 'RK_PopupScroll'):
                continue
            x, wide = kv.get(e[1], 'xpos'), kv.get(e[1], 'wide')
            if all(re.fullmatch(r'-?[0-9]{1,9}', str(v)) for v in (x, wide)):
                kv.setmany(e[1], xpos=round(left + (int(x) - 22) * k), wide=max(1, round(int(wide) * k)))

    kv.setmany(motd, xpos='c-%d' % (w // 2), wide=w)
    kv.set(kv.find(motd, 'RK_PopupBG'), 'wide', w)
    kv.setmany(kv.find(motd, 'MOTD_CloseButton'), xpos=w - 22)
    squeeze(motd)
    blk = kv.find(motd, 'RK_PopupScroll')
    kv.set(blk, 'wide', w)
    squeeze(blk)


def selected(motd, name):
    """A popup button drawn as picked: crimson, dark lettering."""
    blk = kv.find(motd, name)
    if blk is not None:
        kv.setmany(blk, defaultBgColor_override=RED, defaultFgColor_override='7 7 9 255')


def mark_picks(motd):
    """What update.bat applied, in red, so the player sees what is on (a click shows only after update.bat: a
    menu cannot read a setting). The cards' resting pictures turn to their crimson ones, the buttons crimson."""
    import picks
    import extras
    import blackwall
    selected(motd, f"RK_XhSize_{picks.get('xhsize')}")
    selected(motd, f"RK_CardSize_{picks.get('cardsize')}")
    selected(motd, f"RK_TidSize_{picks.get('tidsize')}")
    selected(motd, f"RK_RespawnSize_{picks.get('respawnsize')}")
    cards = [(f"RK_Card_RK_Dist_{picks.get('spread')}", f"dist_{picks.get('spread')}_h"),
             (f"RK_Card_RK_TidBg_{picks.get('tidbg')}", f"tidbg_{picks.get('tidbg')}_h"),
             (f"RK_Card_RK_ObjSize_{picks.get('objsize')}", f"objsize_{picks.get('objsize')}_h"),
             (f"RK_Card_RK_HpBar_{picks.get('hpbar')}", f"hpbar_{picks.get('hpbar')}_h"),
             (f"RK_Card_RK_LowHp_{picks.get('lowhp')}", f"lowhp_{picks.get('lowhp')}_h"),
             (f"RK_Card_RK_Panels_{picks.get('panels')}", f"panels_{picks.get('panels')}_h"),
             (f"RK_Card_RK_Speedo_{picks.get('speedo')}", f"speedo_{picks.get('speedo')}_h"),
             ('RK_Card_RK_Death_' + ('flatline' if picks.get('flatline') == 'on' else 'off'),
              'death_' + ('flatline' if picks.get('flatline') == 'on' else 'off') + '_h')]
    xh = extras.crosshair_choice()
    if xh in [n for n, _, _ in extras.CROSSHAIRS]:
        cards.append((f'RK_Card_RK_Xh_{xh}', f'xh_{xh}_s'))
    elif xh in ('default', 'mine'):
        cards.append((f'RK_Card_RK_Xh_{xh}', f'xh_{xh}_h'))
    ks = blackwall.killsound_choice(None, None) if blackwall._ks else None
    if ks:
        cards.append((f'RK_Card_RK_Ks_{ks}', f'ksc_{ks}_h'))
    for card, img in cards:
        blk = kv.find(motd, card)
        if blk is not None:
            kv.set(blk, 'image', T + img)


def popup_button(motd, name, x, y, text, command, w=92, h=18):
    """Flat black button, crimson on hover, hot crimson while pressed; actionsignallevel 2 so its "engine ..."
    command reaches the main menu."""
    add(motd, name, {
        'ControlName': 'CExButton', 'fieldName': name, 'xpos': x, 'ypos': y, 'zpos': 6, 'wide': w,
        'tall': h, 'visible': 1, 'enabled': 1, 'tabPosition': 0, 'labelText': text, 'font': 'RK_Button',
        'textAlignment': 'center', 'Command': command, 'actionsignallevel': 2,
        'paintbackground': 1, 'defaultBgColor_override': '24 22 26 240', 'armedBgColor_override': RED,
        'depressedBgColor_override': '255 52 76 255', 'defaultFgColor_override': TEXT,
        'armedFgColor_override': '7 7 9 255', 'depressedFgColor_override': '7 7 9 255',
        'sound_depressed': 'UI/buttonclick.wav', 'sound_released': 'UI/buttonclickrelease.wav'})


def note(motd, name, y, text, x=22, w=None):
    add(motd, name, label_block(name, x, y, w or POPUP_W - x - 18, 12, text, 'RK_Small', '128 124 130 255'))


# ------------------------------------------------------------------ class select
CLASS_ORDER = [('scout', 'numScout'), ('soldier', 'numSoldier'), ('pyro', 'numPyro'), ('demoman', 'numDemoman'),
               ('heavyweapons', 'numHeavy'), ('engineer', 'numEngineer'), ('medic', 'numMedic'),
               ('sniper', 'numSniper'), ('spy', 'numSpy'), ('random', None)]


def backdrop(body, shade=150):
    """The main menu's scene, corner brackets and vertical tagline behind a full-screen menu."""
    import menu
    menu.frame_dressing(body)


def card_button(body, blk, img, x, y, w, h, command=None):
    """Card = a static ImagePanel underneath (always drawn) + the button on top whose only visual is the hover
    border. The class menu code rewrites button images, and a button's default border is not applied until its
    first state change, so the resting card cannot live on the button itself."""
    name = kv.get(blk, 'fieldName') or 'card'
    add(body, f'RK_Card_{name}', image(f'RK_Card_{name}', x, y, w, h, T + img, z=5))
    kv.setmany(blk, ControlName='CExImageButton', xpos=x, ypos=y, zpos=6, wide=w, tall=h, labelText='',
               paintbackground=0, paintborder=1, scaleImage=1, border_default='RK_Card_none',
               border_armed=f'RK_Card_{img}_h', border_selected=f'RK_Card_{img}_h', border_depressed=f'RK_Card_{img}_h',
               image_drawcolor='0 0 0 0', image_armedcolor='0 0 0 0', image_selectedcolor='0 0 0 0',
               defaultFgColor_override='0 0 0 0', armedFgColor_override='0 0 0 0',
               depressedFgColor_override='0 0 0 0', selectedFgColor_override='0 0 0 0', pinCorner=0)
    for k in ('image_default', 'image_armed', 'image_selected'):
        kv.remove(blk, k)
    if command:
        kv.set(blk, 'Command', command)
    sub = kv.find(blk, 'SubImage')
    if sub is None:
        sub = _block('SubImage', {})
        blk.append(['SubImage', sub, None])
    kv.setmany(sub, ControlName='ImagePanel', fieldName='SubImage', xpos=0, ypos=0, wide=0, tall=0, visible=0,
               image=T + 'blank')


CARD_BORDERS = ['layout_centred', 'layout_minmode'] + [f'dist_{m}' for m in ('close', 'wide', 'corners', 'cornersplus')] + [
    'char_3d', 'char_2d', 'death_off', 'death_flatline', 'tidbg_see', 'tidbg_glass', 'tidbg_solid', 'objsize_s', 'objsize_m', 'objsize_l', 'hpbar_classic', 'hpbar_pillar', 'lowhp_on', 'lowhp_off', 'panels_solid', 'panels_glass', 'speedo_off', 'speedo_on', 'team_tag_blu', 'team_tag_red', 'sc_thalf_blu', 'sc_thalf_red', 'sc_trandom'] + [
    f'cs_cell_{c}' for c in ('scout', 'soldier', 'pyro', 'demoman', 'heavyweapons', 'engineer', 'medic', 'sniper',
                             'spy', 'random')]


# ------------------------------------------------------------------ team select
# ------------------------------------------------------------------ map info (intro screen before spawning)
# ------------------------------------------------------------------ inventory
def charinfo(root):
    """Inventory (loadout, backpack, crafting, trading behind it): the main menu's scene and frame. No header: the
    sheet's own tabs sit at the top, where it would go; under them a crimson hairline instead of the tan bar, and BACK
    is the other screens' foot button."""
    import menu
    body = _root(root)
    kv.set(kv.find(body, 'character_info'), 'bgcolor_override', '0 0 0 0')
    menu.frame_dressing(body)
    for n in ('BackgroundHeader', 'BackgroundFooter'):
        kv.setmany(kv.find(body, n), image=T + 'blank', visible=0, wide=0, tall=0)
    kv.setmany(kv.find(body, 'FooterLine'), image=T + 'blank', fillcolor='224 26 46 80', tall=1, ypos=424)
    line = kv.find(kv.find(body, 'Sheet') or [], 'HeaderLine')
    if line is not None:
        kv.setmany(line, image=T + 'blank', fillcolor='224 26 46 80', ypos=36, tall=1)
    back = kv.find(body, 'BackButton')
    if back is not None:
        menu.foot_button(back, 0)


HUB_W = 644                 # units: nine class cards of 68 with 4 between
HUB_CARD = (68, 136)
EDGE = 0                    # units of a 640 wide page off each side of the screen (20 on 5:4)
NARROW = False              # 4:3 and 5:4: a 640 wide page reaches the screen's edges
HUB_ROSTER_Y, HUB_SYS_Y = 22, 228
HUB_PAGES = ('ShowBackpack', 'ShowCrafting', 'ShowArmory', 'ShowTrade', 'ShowPaintkits')


def set_screen(units):
    """The player's screen's width in units (extras.screen_units), None: not known. The inventory's first page needs 656
    and most pages 640: 4:3 has 640 and 5:4 600, where the outer class cards, the ? button, the scoreboard's player
    counts and the crafting page's cards ran off the screen."""
    global HUB_W, HUB_CARD, EDGE, NARROW
    cw = max(48, min(68, int((units - 20 - 8 * 4) // 9))) if units else 68
    HUB_CARD = (cw, 2 * cw)
    HUB_W = 9 * cw + 8 * 4
    EDGE = max(0, min(60, math.ceil(320 - units / 2))) if units else 0
    NARROW = bool(units) and units < 652


def loadout_sub(root):
    """The inventory's first page, a hub in two sections: 01 OPERATIVES, the nine class cards in a glass frame (the
    game places and grows them itself from the class_* keys), and 02 SYSTEMS, the five pages (backpack, crafting,
    catalog, trading, war paints) as numbered tiles with the game's own icons in them."""
    body = _root(root)
    page = kv.find(body, 'CharInfoLoadoutSubPanel')
    for k in ('bgcolor_override', 'infocus_bgcolor_override', 'outoffocus_bgcolor_override'):
        kv.set(page, k, '0 0 0 0')
    x0 = -HUB_W // 2
    cw, ch = HUB_CARD
    cy = HUB_ROSTER_Y + 20
    # the cards: the game's row (class_ypos, class_wide_min with class_xdelta between), growing a little under the
    # mouse and staying inside the frame; the class's item count in the HUD's crimson
    kv.setmany(page, itemcountcolor='224 26 46 255', itemcountcolor_noitems='176 170 176 255', class_ypos=cy + 6,
               class_wide_min=cw, class_xdelta=4, class_tall_min=ch, class_wide_max=cw + 6, class_tall_max=ch + 12,
               selectlabely_default=9999, selectlabely_onchanges=9999)
    for i, btn in enumerate(('scout', 'soldier', 'pyro', 'demoman', 'heavyweapons', 'engineer', 'medic', 'sniper', 'spy')):
        kv.setmany(kv.find(body, btn), xpos=f'c{x0 + i * (cw + 4)}', ypos=cy + 6, wide=cw, tall=ch, scaleImage=1,
                   activeimage=T + f'inv_{btn}_a', inactiveimage=T + f'inv_{btn}')
    add(body, 'RK_HubStrip1', image('RK_HubStrip1', f'c{x0}', HUB_ROSTER_Y, HUB_W, 14, T + 'hub_strip_roster', z=2))
    add(body, 'RK_HubFrame', image('RK_HubFrame', f'c{x0 - 6}', cy, HUB_W + 12, ch + 12, T + 'hub_frame', z=1))
    # the game's "select a class" line is the strip's own now (off screen); in a match, "changes take effect on
    # respawn" sits under the frame in small crimson (it lay across the cards' tops); under it the name and item
    # count the game shows for the card or page under the mouse
    foot = cy + ch + 14
    kv.setmany(kv.find(body, 'LoadoutChangesLabel'), font='RK_Small', allcaps=1, zpos=150, ypos=foot,
               fgcolor_override='224 26 46 255', tall=10)
    for n, font, y in (('ClassLabel', 'RK_FootText', foot + 10), ('ItemsLabel', 'RK_Small', foot + 21)):
        blk = kv.find(body, n)
        if blk is not None:
            kv.setmany(blk, font=font, ypos=y, tall=12)
    kv.setmany(kv.find(body, 'ShowExplanationsButton'), xpos=f'c{-x0 - 18}', ypos=1, wide=18, tall=18)
    # 02: the pages, a tile behind each icon, its name in the tile's foot
    add(body, 'RK_HubStrip2', image('RK_HubStrip2', f'c{x0}', HUB_SYS_Y, HUB_W, 14, T + 'hub_strip_systems', z=2))
    tw, th, ty = 112, 88, HUB_SYS_Y + 20
    gap = (HUB_W - 5 * tw) // 4
    for i, n in enumerate(HUB_PAGES):
        tx = x0 + i * (tw + gap)
        add(body, f'RK_HubTile{i + 1}', image(f'RK_HubTile{i + 1}', f'c{tx}', ty, tw, th, T + f'hub_tile_{i + 1}', z=1))
        btn = kv.find(body, n + 'Button')
        if btn is not None:
            kv.setmany(btn, xpos=f'c{tx + (tw - 52) // 2}', ypos=ty + 13, wide=52, tall=52)
        lbl = kv.find(body, n + 'Label')
        if lbl is not None:
            kv.setmany(lbl, font='RK_FootText', allcaps=1, fgcolor_override='236 232 232 255')


def overlay_page(name):
    """Sub-pages drawn over the class grid: must stay opaque, so they carry their own copy of the scene, placed as the
    inventory's own (menu.frame_dressing: right-aligned, 16:9, the screen's height) so it does not jump between pages."""
    def patch(root):
        body = _root(root)
        blk = kv.find(body, name)
        for k in ('bgcolor_override', 'infocus_bgcolor_override', 'outoffocus_bgcolor_override'):
            if kv.get(blk, k) is not None:
                kv.set(blk, k, '7 7 9 255')
        add(body, 'RK_Scene', image('RK_Scene', 'rs1', -PAGE_Y, 'o1.778', 480, SCENE, z=-30), first=True)
        # 225: the designed 48 % dimming through shade_full's linear-light corrected black (see menu.frame_dressing)
        add(body, 'RK_SceneShade', image('RK_SceneShade', 0, -PAGE_Y, 'f0', 480, T + 'shade_full', z=-29,
                                         drawcolor='255 255 255 225'), first=True)
    return patch


# the loadout shows every class in RED; these switch the preview between the teams (loadout.class_loadout). r_skin
# forces a model skin (0: off, the RED default; 1: BLU) and is a cheat setting, so the button turns sv_cheats on
# first: that works when no match is running (a server keeps its own sv_cheats), and joining a match turns cheat
# settings back off by itself
TEAM_PREVIEW = (('RK_TeamBlu', 'team_tag_blu', 'BLU', 'sv_cheats 1; r_skin 1'),
                ('RK_TeamRed', 'team_tag_red', 'RED', 'sv_cheats 1; r_skin 0'))


def tag_button(body, name, img, x, y, w, h, text, command):
    """Small card button with a label the game draws in the HUD's menu font: the card is a static image underneath
    and its hover art the armed border, as in card_button."""
    add(body, name + 'Card', image(name + 'Card', x, y, w, h, T + img, z=5))
    add(body, name, {
        'ControlName': 'CExButton', 'fieldName': name, 'xpos': x, 'ypos': y, 'zpos': 6, 'wide': w, 'tall': h,
        'visible': 1, 'enabled': 1, 'tabPosition': 0, 'labelText': text, 'font': 'RK_Menu',
        'textAlignment': 'center', 'Command': command, 'paintbackground': 0, 'paintborder': 1,
        'border_default': 'RK_Card_none', 'border_armed': f'RK_Card_{img}_h', 'border_depressed': f'RK_Card_{img}_h',
        'defaultFgColor_override': '236 232 232 255', 'armedFgColor_override': '255 255 255 255',
        'depressedFgColor_override': '224 26 46 255', 'sound_depressed': 'UI/buttonclick.wav',
        'sound_released': 'UI/buttonclickrelease.wav', 'sound_armed': 'UI/buttonrollover.wav'})


# ------------------------------------------------------------------ backpack, item selection, crafting
INK_BUTTON = {  # flat ink, crimson on hover, bright crimson while pressed (the HUD Settings popup's buttons)
    'paintbackground': 1, 'defaultBgColor_override': '16 16 18 235', 'armedBgColor_override': '160 18 34 255',
    'depressedBgColor_override': '224 26 46 255', 'selectedBgColor_override': '160 18 34 255',
    'defaultFgColor_override': '236 232 232 255', 'armedFgColor_override': '255 255 255 255',
    'depressedFgColor_override': '7 7 9 255', 'selectedFgColor_override': '255 255 255 255',
    'disabledfgcolor2_override': '96 92 98 255',
    # 0.9: the frame over the fill (extras.ink_button_art): a hot tab on the left, the cut corner
    'paintborder': 1, 'border_default': 'RK_InkBtn', 'border_armed': 'RK_InkBtn_h', 'border_depressed': 'RK_InkBtn_h',
    'border_selected': 'RK_InkBtn_h'}  # the scheme draws disabled text black: ash instead
CRIMSON = '224 26 46 255'
SEARCH_H = 21
SEARCH_CHIP = 25  # manga.search_bar's magnifier chip (about square) plus a gap: the typed text starts after it


def ink_button(blk, font='RK_Menu', main=False):
    """A stock button in the HUD's flat ink style; main: the page's main action, deep crimson at rest."""
    if blk is None:
        return
    kv.setmany(blk, **INK_BUTTON)
    if font:
        kv.set(blk, 'font', font)
    if main:
        kv.set(blk, 'defaultBgColor_override', '44 6 12 240')


DIALOG_FILE = re.compile(r'resource/ui/(econ/)?(confirm\w*|itemrename\w*|genericwaitingdialog|tradingstartdialog|'
                         r'strangecounttransferdialog)\.res$')


def confirm_dialog(root):
    """0.9 (preview 29): the confirm / rename / waiting dialogs as the HUD's cards: the vote panels' black glass page
    with its crimson frame, the title in the HUD's face, every button flat ink with the hot tab (ink_button),
    CONFIRM-like actions (OK / apply / abandon) lit."""
    body = _root(root)
    for k, v, *_ in body:
        if not isinstance(v, list):
            continue
        ctl = (kv.get(v, 'ControlName') or '').lower()
        if ctl in ('frame', 'editablepanel') and v is body[0][1]:
            kv.setmany(v, paintbackground=0, PaintBackgroundType=0, border='RK_MSList_red', paintborder=1)
    def visit(node):
        for k, v, *_ in node:
            if not isinstance(v, list):
                continue
            ctl = (kv.get(v, 'ControlName') or '').lower()
            if ctl in ('cexbutton', 'button'):
                main = any(w in k.lower() for w in ('ok', 'confirm', 'apply', 'abandon', 'accept', 'yes'))
                ink_button(v, main=main)
            elif ctl == 'cexlabel' and 'title' in k.lower():
                kv.setmany(v, font='RK_Title', fgcolor='236 232 232 255')
            visit(v)
    visit(body)
    # leaving a match: the game sets the buttons 15 units under the text's last line (CConfirmDialog::PerformLayout), so
    # with a line of text they lay over the icon beside it. The line stands at the icon's middle now, they clear its foot
    icon, text = kv.find(body, 'AbandonIcon'), kv.find(body, 'ExplanationLabel')
    if icon is not None and text is not None:
        kv.setmany(icon, ypos=52, wide=36, tall=36)
        kv.set(text, 'ypos', 64)


def search_field(body, cx, y, w):
    """The game's name filter (NameFilterTextEntry: the code reads what is typed there) on a search strip
    (manga.search_bar): the strip carries the magnifier, the field sits right of it, see-through, typing in white.
    Its 'Search:' label stays, as a small crimson caption above. cx: units from the screen centre."""
    add(body, 'RK_SearchBar', image('RK_SearchBar', f'c{cx}', y, w, SEARCH_H, T + 'search_bar', z=1))
    kv.setmany(kv.find(body, 'NameFilterTextEntry'), xpos=f'c{cx + SEARCH_CHIP}', ypos=y + 3, zpos=3,
               wide=w - SEARCH_CHIP - 6, tall=SEARCH_H - 6, font='RK_Menu', fgcolor_override='236 232 232 255',
               bgcolor_override='0 0 0 0', paintbackgroundtype=0, paintborder=0)
    kv.setmany(kv.find(body, 'NameFilterLabel'), xpos=f'c{cx + 2}', ypos=y - 11, zpos=1, wide=90, tall=10,
               autoResize=0, font='RK_Small', fgcolor=CRIMSON)


def field_strip(body, name, cx, y, w, h):
    """The search strip without its magnifier, behind a drop-down menu."""
    add(body, name, image(name, f'c{cx}', y, w, h, T + 'search_field', z=0))


def backpack(root):
    """Backpack: the scene backdrop (an opaque page over the class grid), the search strip, the drop-down menus on
    ink strips, flat ink page chips. The page chips' text colour is the game's (by how full each page is: near black
    when empty, tan when partly full, white when full) and the current page's fill is the scheme's TFOrange (deep
    crimson): an ash chip keeps all three readable."""
    overlay_page('backpack_panel')(root)
    body = _root(root)
    search_field(body, 137, 14, 133)
    for name, combo, (cx, w) in (('RK_RarityField', 'ShowRarityComboBox', (-90, 214)),
                                 ('RK_SortField', 'SortByComboBox', (132, 159))):
        field_strip(body, name, cx, 35, w, 19)
        kv.setmany(kv.find(body, combo), zpos=2, fgcolor_override='236 232 232 255',
                   selectionTextColor_override='236 232 232 255', disabledFgColor_override='236 232 232 255')
    kv.setmany(kv.find(body, 'ShowBaseItemsCheckbox'), Font='RK_Menu', textAlignment='west')
    kv.set(kv.find(body, 'CaratLabel'), 'fgcolor_override', CRIMSON)
    chip = kv.find(kv.find(kv.find(body, 'backpack_panel'), 'pagebuttons_kv'), 'Button')
    kv.setmany(chip, PaintBackgroundType=0, paintborder=0, defaultBgColor_override='58 56 60 255',
               armedBgColor_override='160 18 34 255', depressedBgColor_override='224 26 46 255',
               selectedBgColor_override='160 18 34 255')
    for n in ('ShowExplanationsButton', 'CancelApplyToolButton', 'DragToNextPageButton', 'DragToPrevPageButton'):
        ink_button(kv.find(body, n), font=None if n.startswith('Drag') else 'RK_Menu')


def item_selection(root):
    """Picking an item for a loadout slot or a crafting blueprint: full-screen page over the loadout / crafting
    page, so the same scene backdrop; search strip, crimson rules for the dotted tan lines, ink buttons."""
    overlay_page('ItemSelectionPanel')(root)
    body = _root(root)
    search_field(body, 160, 14, 140)
    kv.set(kv.find(body, 'ItemSlotLabel'), 'wide', 210)  # was 375: its box ran under the search field
    for n, y in (('TopLine', 44), ('BottomLine', 334)):
        kv.setmany(kv.find(body, n), ypos=y, tall=1, image=T + 'blank', fillcolor='224 26 46 80', tileImage=0)
    for n in ('CaratLabel', 'CurPageLabel'):
        kv.set(kv.find(body, n), 'fgcolor_override', CRIMSON)
    kv.setmany(kv.find(body, 'OnlyAllowUniqueQuality'), Font='RK_Menu')
    for n in ('CancelButton', 'ShowBackpack', 'ShowSelection', 'PrevPageButton', 'NextPageButton'):
        ink_button(kv.find(body, n))


# crafting page, in units from the screen centre: the recipe list's card on the left (heading, the four category
# icons, the list), the chosen blueprint's card on the right (inside its container, which the game shows only
# while a blueprint is chosen)
CRAFT_LIST = (-306, 4, 302, 362)  # x, y, w, h
CRAFT_ICON, CRAFT_ICON_GAP, CRAFT_ICON_X, CRAFT_ICON_Y = 26, 12, -290, 32
CRAFT_ROW = 15  # recipe row height (the game spaces rows by this plus 2)
CRAFT_PAD = 14  # the blueprint card's inner margin


def crafting(root):
    overlay_page('crafting_panel')(root)
    body = _root(root)
    panel = kv.find(body, 'crafting_panel')
    x, y, w, h = CRAFT_LIST
    in_l = max(0, EDGE + 2 - 320 - x)      # on 5:4 the cards' outer edges come in, clear of what stands in them
    add(body, 'RK_CraftListCard', image('RK_CraftListCard', f'c{x + in_l}', y, w - in_l, h, T + 'craft_list', z=-5))
    kv.setmany(kv.find(body, 'ClassLabel'), xpos='c-290', ypos=10, wide=280, tall=18, font='RK_NoticeTitle',
               textAlignment='north-west', fgcolor_override='236 232 232 255')
    # the four category buttons: the game places them at filter_xoffset + (size + filter_xdelta) * i from the centre
    kv.setmany(panel, filter_xoffset=CRAFT_ICON_X, filter_ypos=CRAFT_ICON_Y, filter_xdelta=CRAFT_ICON_GAP)
    kv.setmany(kv.find(panel, 'recipefilterbuttons_kv'), wide=CRAFT_ICON, tall=CRAFT_ICON, zpos=3)
    for i in range(4):
        cx = CRAFT_ICON_X + (CRAFT_ICON + CRAFT_ICON_GAP) * i - 4
        add(body, f'RK_CraftChip{i}', image(f'RK_CraftChip{i}', f'c{cx}', CRAFT_ICON_Y - 4, CRAFT_ICON + 8,
                                           CRAFT_ICON + 8, T + 'craft_chip', z=1))
    # the recipe list: rows like the main menu's (hairline at rest, crimson wash and edge on hover). The chosen one
    # is held pressed by the game, and CExButton has no pressed-state border: a deep crimson fill and crimson text
    kv.setmany(kv.find(body, 'recipecontainerscroller'), ypos=72, tall=284)
    kv.set(kv.find(body, 'recipecontainer'), 'tall', 284)
    rows = kv.find(panel, 'recipebuttons_kv')
    kv.setmany(rows, font='RK_Menu', tall=CRAFT_ROW, textinsetx=10, use_proportional_insets=1, paintbackground=1,
               paintborder=1, border_default='RK_Nav', border_armed='RK_NavArmed',
               defaultFgColor_override='206 202 204 255', defaultBgColor_override='0 0 0 0',
               armedFgColor_override='255 255 255 255', armedBgColor_override='0 0 0 0',
               depressedFgColor_override=CRIMSON, depressedBgColor_override='70 8 18 230',
               disabledfgcolor2_override='96 92 98 255')
    for k in ('border_depressed', 'border_selected'):
        kv.remove(rows, k)
    # the chosen blueprint: the container grows by the card's margin, everything in it moves in by it
    sel = kv.find(body, 'selectedrecipecontainer')
    kv.setmany(sel, xpos='c0', ypos=4, wide=316, tall=362)
    card = min(316, 320 - EDGE - 2)
    add(sel, 'RK_CraftRecipeCard', image('RK_CraftRecipeCard', 0, 0, card, 362, T + 'craft_recipe', z=-1))
    P = CRAFT_PAD
    kv.setmany(kv.find(sel, 'RecipeTitle'), xpos=P, ypos=8, wide=card - 2 * P, tall=36, font='RK_NoticeTitle',
               fgcolor='236 232 232 255')
    kv.setmany(kv.find(sel, 'RecipeInputStringLabel'), xpos=P, ypos=54, wide=card - 2 * P, fgcolor='206 202 204 255')
    kv.setmany(kv.find(sel, 'InputLabel'), xpos=P, ypos=78, tall=14, font='RK_Menu', fgcolor=CRIMSON)
    kv.setmany(kv.find(sel, 'OutputLabel'), xpos=P, ypos=246, tall=14, font='RK_Menu', fgcolor=CRIMSON)
    # item slots: the game lays them out from the container's left edge, at item_ypos / output_item_ypos
    kv.setmany(panel, item_crafting_offcenter_x=P, item_ypos=94, output_item_ypos=262)
    kv.setmany(kv.find(sel, 'CraftButton'), xpos=P, ypos=320, wide=186 - (316 - card), tall=30, font='RK_NoticeTitle',
               textinsetx=0)
    ink_button(kv.find(sel, 'CraftButton'), font='RK_NoticeTitle', main=True)
    kv.setmany(kv.find(sel, 'FreeAccountLabel'), xpos=P, ypos=320)
    kv.setmany(kv.find(sel, 'UpgradeButton'), xpos=P + 192 - (316 - card), ypos=322, wide=316 - 2 * P - 192,
               textinsetx=0)
    ink_button(kv.find(sel, 'UpgradeButton'))  # was olive green
    tip = kv.find(body, 'TooltipPanel')  # the category icons' hover text
    kv.setmany(kv.find(tip, 'TipLabel'), font='RK_Menu', fgcolor_override='236 232 232 255')


def crafting_dialog(root):
    """"Crafting..." / "New blueprint found" popups: the game's orange-red text in the HUD's colours."""
    body = _root(root)
    for e in body:
        if isinstance(e[1], list) and (kv.get(e[1], 'fgcolor_override') or '').startswith('200 80 60'):
            kv.set(e[1], 'fgcolor_override', CRIMSON)
    for e in body:
        if isinstance(e[1], list) and (kv.get(e[1], 'ControlName') or '').lower() == 'cexbutton':
            ink_button(e[1])


# ------------------------------------------------------------------ scoreboard
# A player's row. The stock leaves 5 units empty between two of them; here they touch, a hairline between them, as in
# the end-of-match table (extras.MS_ROWS). A rank's medal is as large as its column is wide, and the row's edges cut it
# off: at 31 (the stock's column has 18) the star over it and the point under it just fit. medal_width, which looks like
# the setting for it, only sizes the medals of a developer's test switch; it says the same here. The text is larger too
# (row_text), and the numbers' columns with it: the names' one gives the room ("Ping" over its column needs 26 in our
# lettering). For the twelve rows of a full team (score_rows) the page is SCORE_MORE taller than the stock's, which the
# game puts in the middle of the screen, and what stands under the lists that much lower. Not in MvM, which has no lists
# of players.
SCORE_MORE = 16
SCORE_COLUMNS = dict(medal_width=31, medal_column_width=31, killstreak_width=20, score_width=29, ping_width=27, name_width=87)
SCORE_COLUMNS_54 = dict(medal_width=31, medal_column_width=31, ping_width=26)


def score_rows():
    """The two lists: twelve rows under the column names, all in view, and no more: a part of a thirteenth player's row stood
    at the foot of a larger team's list (the stock's shows twelve as well). The game cuts every size to whole pixels, and the
    column names' line is in pixels below 1200 lines, so the height goes by the screen (ingame.SCREEN_H; 290 has room for
    them on the usual ones)."""
    import ingame
    h = ingame.SCREEN_H
    rows = dict(linespacing=22, linegap=1, ypos=70, tall=290)
    if h:
        px = lambda v: int(v * h / 480)
        if h < 600:     # the text is in pixels there
            rows['linespacing'] = 21
        names = 12 if h < 1024 else 14 if h < 1200 else px(9)
        need = 5 + names + 7 + 12 * (px(rows['linespacing']) + px(rows['linegap'])) + 3
        rows['tall'] = math.ceil(need * 480 / h)
    return rows


def row_text():
    """The rows' text in units, in the font the game's code picks for them (build.row_font); the stock's is 9. None: as in
    the stock. On 5:4 the lists are narrower, a larger one would cut the names sooner."""
    return None if EDGE else 11


def scoreboard(root):
    body = _root(root)
    # On 5:4 the page is wider than the screen (the game's own lists lose their outer 15 units there: the medals and the
    # pings): what stands at its two sides comes in, the names' column gives the room
    scores = kv.find(body, 'scores')
    columns = dict(SCORE_COLUMNS_54, name_width=94 - EDGE) if EDGE else SCORE_COLUMNS
    kv.setmany(scores, tall=448 + SCORE_MORE, **columns)
    kv.add_block(scores, 'if_mvm', dict(tall=448))
    if EDGE:
        kv.setmany(kv.find(body, 'BluePlayerList'), xpos=5 + EDGE, wide=310 - EDGE)
        kv.setmany(kv.find(body, 'RedPlayerList'), wide=310 - EDGE)
    # the team heads side by side, the time box between them, the page under them: nothing over another panel (on GLASS
    # that was a darker strip). MvM has no team heads: the page alone, whole
    main = kv.find(body, 'MainBG')
    kv.setmany(main, border='RK_ScorePage', ypos=71, tall=377 + SCORE_MORE)
    kv.setmany(kv.find(main, 'if_mvm'), border='RK_ScoreMain', ypos=0, tall=448)
    for n in ('BlueScoreBG', 'RedScoreBG', 'BlueTeamImage', 'RedTeamImage'):
        kv.setmany(kv.find(body, n), wide=0, tall=0, image=T + 'blank')
    for n, x, art in (('RK_BlueHead', EDGE, 'score_blue'), ('RK_RedHead', 356, 'score_red')):
        add(body, n, image(n, x, -2, 284 - EDGE, 73, T + art, z=0))
        kv.add_block(kv.find(body, n), 'if_mvm', dict(visible=0))

    # the game only shows the team names in tournament mode (small, under the count then); the player count takes
    # the name's place, big, beside the 青 / 赤 stamp. zpos above the banner art (same zpos drew them under it)
    kv.setmany(kv.find(body, 'BlueTeamLabel'), visible=1, xpos=10 + EDGE, ypos=42, wide=142, tall=14, zpos=5,
               font='ScoreboardTeamCountNew', textAlignment='west', fgcolor='128 124 130 255')
    kv.setmany(kv.find(body, 'BlueTeamPlayerCount'), xpos=10 + EDGE, ypos=18, wide=142, tall=24, zpos=5, font='RK_Title',
               textAlignment='west', fgcolor='236 232 232 255')
    kv.setmany(kv.find(body, 'BlueTeamScore'), xpos=170, ypos=6, wide=96, tall=56, font='RK_ScoreBig',
               textAlignment='east', fgcolor='112 164 232 255')
    kv.setmany(kv.find(body, 'BlueTeamScoreDropshadow'), xpos=171, ypos=7, wide=96, tall=56, font='RK_ScoreBig',
               textAlignment='east', fgcolor='0 0 0 200')
    kv.setmany(kv.find(body, 'RedTeamLabel'), visible=1, xpos=488 - EDGE, ypos=42, wide=142, tall=14, zpos=5,
               font='ScoreboardTeamCountNew', textAlignment='east', fgcolor='128 124 130 255')
    kv.setmany(kv.find(body, 'RedTeamPlayerCount'), xpos=488 - EDGE, ypos=18, wide=142, tall=24, zpos=5, font='RK_Title',
               textAlignment='east', fgcolor='236 232 232 255')
    kv.setmany(kv.find(body, 'RedTeamScore'), xpos=374, ypos=6, wide=96, tall=56, font='RK_ScoreBig',
               textAlignment='west', fgcolor='255 120 104 255')
    kv.setmany(kv.find(body, 'RedTeamScoreDropshadow'), xpos=375, ypos=7, wide=96, tall=56, font='RK_ScoreBig',
               textAlignment='west', fgcolor='0 0 0 200')

    # two premade parties: their leaders' pictures, between the count and the score (they stood on the count)
    for t, x in (('Blue', 122), ('Red', 478)):
        kv.setmany(kv.find(body, t + 'LeaderAvatarBG'), xpos=x, ypos=17, wide=42, tall=42)
        kv.setmany(kv.find(body, t + 'LeaderAvatar'), xpos=x + 1, ypos=18, wide=40, tall=40)

    kv.setmany(kv.find(body, 'TimerBG'), xpos=284, ypos=-2, wide=72, tall=73, border='RK_ScoreTime')
    kv.setmany(kv.find(body, 'ServerTimeLeftInsetBG'), wide=0, tall=0)
    kv.setmany(kv.find(body, 'ServerTimeLeftLabel'), xpos=284, ypos=13, wide=72, tall=10, fgcolor='128 124 130 255')
    # without a time limit a sentence stands here instead of the time, in the end-of-match table's larger font
    # (extras.ms_font): room for the three lines it takes in some languages
    kv.setmany(kv.find(body, 'ServerTimeLeftValue'), xpos=286, ypos=22, wide=68, tall=38,
               fgcolor='236 232 232 255')
    line = kv.find(body, 'VerticalLine')  # crimson hairline between the teams
    kv.remove(line, 'fillcolor')
    kv.setmany(line, visible=1, image=T + 'rule_v', scaleImage=1, xpos=313, wide=14, ypos=72, tall=276 + SCORE_MORE)
    kv.setmany(kv.find(body, 'PlayerNameBG'), border='RK_TornTag')
    for n in ('BluePlayerList', 'RedPlayerList'):       # the column names clear of the heads
        kv.setmany(kv.find(body, n), **score_rows())
    # the local player block moves up 8 so the 4th stats row clears the page's bottom edge; the server / map
    # text ends before the tag's slanted right end; the class model sits lower, clear of the last list row
    for n, y in (('PlayerNameBG', 364), ('PlayerNameLabel', 369), ('ServerLabelNew', 367), ('MapName', 377),
                 ('LocalPlayerStatsPanel', 391), ('LocalPlayerDuelStatsPanel', 391),
                 ('Spectators', 345), ('SpectatorsInQueue', 337)):
        blk = kv.find(body, n)
        if blk is not None:
            kv.set(blk, 'ypos', y + SCORE_MORE)
    duel = kv.find(body, 'LocalPlayerDuelStatsPanel')       # its word stood on the icon's top edge
    kv.set(kv.find(duel, 'DuelingLabel'), 'ypos', 0)
    kv.set(kv.find(duel, 'DuelingIcon'), 'ypos', 17)
    # the stock's black bar behind them shows through the glass
    bar = kv.find(body, 'ShadedBar')
    kv.setmany(bar, visible=0, wide=0, tall=0)
    kv.setmany(kv.find(bar, 'if_mvm'), visible=0)
    # MvM's own rows: the name (the mission's beside it, mvm_scoreboard), the line under them, the numbers, the
    # spectators; the server's texts end before the wave's card
    for n, kw in (('PlayerNameLabel', dict(ypos=366)), ('HorizontalLine', dict(ypos=387, wide=485)),
                  ('LocalPlayerStatsPanel', dict(ypos=387)), ('Spectators', dict(ypos=430)),
                  ('ClassImage', dict(xpos=6 + EDGE, ypos=352, wide=92, tall=92)),
                  ('ServerLabel', dict(xpos=14 + EDGE, wide=170)),
                  ('ServerTimeLeft', dict(xpos=446 - EDGE, wide=180)), ('MvMScoreboard', dict(xpos=20))):
        blk = kv.find(body, n)
        kv.setmany(kv.find(blk, 'if_mvm'), **kw)
    # its rows share the end-of-match table's larger font (extras.ms_font): as much of a name as before, the room taken
    # from the numbers (1,234,567 still fits)
    kv.setmany(kv.find(body, 'MvMScoreboard'), name_width=120, stat_width=40)
    for n in ('ServerLabelNew', 'MapName'):
        kv.set(kv.find(body, n), 'wide', 245)
    # (the game squeezes a model whose panel leaves the screen: whole on it on 4:3 and 5:4)
    kv.setmany(kv.find(body, 'classmodelpanel'), xpos=EDGE if NARROW else -6, ypos=205 + SCORE_MORE, wide=118, tall=240)
    # 2D mode (cl_hud_playerclass_use_playermodel 0) shows the class art instead, where the model stands
    kv.setmany(kv.find(body, 'ClassImage'), xpos=4 + EDGE, ypos=332 + EDGE + SCORE_MORE, wide=108 - EDGE, tall=108 - EDGE)
    # the tag's left edge slants in ~17 at the top: the name starts inside it
    kv.set(kv.find(body, 'PlayerNameLabel'), 'xpos', 130)


# The end-of-round pages (win panel, arena's, MvM's lost wave) in their 300 wide panels, centred: narrow enough to stand
# between the health and the ammo card in CLOSE with the microphone by it, in MINMODE between its plates, on 4:3 and
# with CARD SIZE: L too (286 units wide they covered the ends of the cards there)
PAGE_L, PAGE_R = 28, 272
PAGE_W = PAGE_R - PAGE_L
HEAD_W = PAGE_W // 2 - 2


def win_art(body, tall, art):
    """The page of a round's end, and the light shade under its list (on purpose no more: solid ink there turned the
    lower half of the page into a black box). On PANELS: GLASS the page's own art grows denser there instead
    (build_art.win_page), in MINMODE from higher up."""
    import picks
    page = image('RK_WinPage', PAGE_L, 66, PAGE_W, tall, T + art, z=0)
    shade = '0 0 0 70'
    if picks.get('panels') == 'glass':
        page['image_minmode'] = T + art + '_mm'
        shade = '0 0 0 0'
    add(body, 'RK_WinPage', page)
    kv.set(kv.find(body, 'ShadedBar'), 'fillcolor', shade)


def winpanel(root):
    """End-of-round win panel. The game re-sets the stock team borders on its panels every round, so they drop to
    zpos -1 at zero size and our art takes their place: a black glass page (ROUND OVER in its corner), the team
    heads behind the scores, crimson rules instead of the grey lines."""
    body = _root(root)
    kv.setmany(kv.find(body, 'WinPanelBGBorder'), zpos=-1, wide=0, tall=0)  # the page is see-through: no stock box
    win_art(body, 190, 'win_page')
    scores = kv.find(body, 'TeamScoresPanel')
    off = -int(kv.get(scores, 'xpos'))          # its own left edge lies out of the panel
    # the two heads as wide as the page, a gap over it; the digits inside them (they rose over the heads' top) and the
    # party leaders' pictures, in place of the names, under the heads' marks
    for t, img, x, pic, name in (('Blue', 'win_blue', PAGE_L, PAGE_L + 6, PAGE_L + 8),
                                 ('Red', 'win_red', PAGE_R - HEAD_W, PAGE_R - 32, PAGE_R - 90)):
        kv.setmany(kv.find(scores, t + 'ScoreBG'), zpos=-1, wide=0, tall=0)
        add(scores, 'RK_%sScoreBG' % t, image('RK_%sScoreBG' % t, off + x, 11, HEAD_W, 38, T + img, z=0))
        kv.setmany(kv.find(scores, t + 'TeamScore'), font='RK_ScoreBig', ypos=5, tall=50)
        kv.setmany(kv.find(scores, t + 'TeamScoreDropshadow'), font='RK_ScoreBig', ypos=6, tall=50)
        kv.setmany(kv.find(scores, t + 'TeamLabel'), xpos=off + name, wide=80)
        kv.setmany(kv.find(scores, t + 'LeaderAvatarBG'), xpos=off + pic, ypos=21, wide=26, tall=26)
        kv.setmany(kv.find(scores, t + 'LeaderAvatar'), xpos=off + pic + 1, ypos=22, wide=24, tall=24)
    speedo.score_shade(scores, off + (PAGE_L + PAGE_R) // 2, 11, 38)
    text = dict(xpos=PAGE_L + 9, wide=PAGE_W - 18)
    kv.setmany(kv.find(body, 'ShadedBar'), **text)
    # 0.9: RED WINS large, the reason and details under it. The title under the page's own ROUND OVER (it ran across
    # it), the details a full line under the reason, the lists the same step down into the page's empty foot
    for n in ('WinningTeamLabel', 'AdvancingTeamLabel'):
        kv.setmany(kv.find(body, n), font='RK_WinBig', ypos=76, tall=30, **text)
        kv.setmany(kv.find(body, n + 'Dropshadow'), font='RK_WinBig', ypos=77, tall=30, fgcolor='224 26 46 200',
                   xpos=text['xpos'] + 1, wide=text['wide'])
    kv.setmany(kv.find(body, 'WinReasonLabel'), ypos=104, textAlignment='north', **text)
    kv.setmany(kv.find(body, 'DetailsLabel'), ypos=110, **text)
    down = {'ShadedBar': {}, 'TopPlayersLabel': dict(xpos=PAGE_L + 11), 'KillStreakLeaderLabel': dict(xpos=PAGE_L + 11)}
    for n in ('PointsThisRoundLabel', 'KillStreakMaxCountLabel'):
        down[n] = dict(xpos=PAGE_R - 14 - 140, wide=140)
    for n in ('HorizontalLine', 'HorizontalLine2'):
        down[n] = dict(xpos=PAGE_L + 11, wide=PAGE_W - 26, image=T + 'notice_rule', scaleImage=1, tall=5)
        blk = kv.find(body, n)
        if blk is not None:
            kv.remove(blk, 'fillcolor')
            kv.set(blk, 'ypos', int(kv.get(blk, 'ypos')) - 2)
    # a row: the rank's badge (casual), the picture, the name, the class ("Heavy Weapons Guy": 66 units), the number
    for who in ('Player1', 'Player2', 'Player3', 'KillStreakPlayer1'):
        for part, kw in (('Badge', dict(xpos=PAGE_L + 4)), ('Avatar', dict(xpos=PAGE_L + 30)),
                         ('Name', dict(xpos=PAGE_L + 47, wide=95)), ('Class', dict(xpos=PAGE_R - 100)),
                         ('Score', dict(xpos=PAGE_R - 13 - 30, wide=30))):
            down[who + part] = kw
    for n, kw in down.items():
        blk = kv.find(body, n)
        if blk is None:
            kv.missing(n)
            continue
        kv.setmany(blk, ypos=int(kv.get(blk, 'ypos')) + 8, **kw)


def arena_winpanel(root):
    """Arena's end of the round (VS Saxton Hale and Freak Fortress show it too), in the win panel's art and its width (the
    stock's lay over the health and the ammo card; ingame.patch_hudlayout places it). The game puts a stock picture of the
    winners' colour on its page every round, so that one goes to no size; "Playing to 3 wins in a row" on the timer's
    plate, over the gap between the heads and the page."""
    body = _root(root)
    kv.setmany(kv.find(body, 'WinPanelBG'), zpos=-1, wide=0, tall=0)
    win_art(body, 150, 'win_page_wide')
    scores = kv.find(body, 'ArenaWinPanelScores')
    kv.setmany(scores, xpos=PAGE_L, wide=PAGE_W, zpos=1)
    mid = PAGE_W // 2
    for t, img, x, score, name in (('Blue', 'win_blue', 0, mid - 11 - 100, 8),
                                   ('Red', 'win_red', PAGE_W - HEAD_W, mid + 11, PAGE_W - 90)):
        kv.setmany(kv.find(scores, t + 'ScoreBG'), xpos=x, ypos=3, zpos=0, wide=HEAD_W, tall=38, image=T + img, scaleImage=1)
        kv.setmany(kv.find(scores, t + 'TeamScore'), font='RK_ScoreBig', xpos=score, ypos=-3, wide=100, tall=50)
        kv.setmany(kv.find(scores, t + 'TeamScoreDropshadow'), font='RK_ScoreBig', xpos=score + 1, ypos=-2, wide=100, tall=50)
        kv.setmany(kv.find(scores, t + 'TeamLabel'), xpos=name, ypos=16, wide=80)
    streak = dict(xpos=mid - 65, ypos=36, wide=130, tall=12)
    kv.setmany(kv.find(scores, 'ArenaStreaksBG'), image=T + 'ig_timer_state', src_corner_width=0, src_corner_height=0,
               draw_corner_width=0, draw_corner_height=0, **streak)
    kv.setmany(kv.find(scores, 'ArenaStreakLabel'), font='RK_StripLabel', allcaps=1, fgcolor='RK_Text', **streak)
    text = dict(xpos=PAGE_L + 9, wide=PAGE_W - 18)
    for n in ('WinningTeamLabel', 'LosingTeamLabel'):
        kv.setmany(kv.find(body, n), font='RK_WinBig', ypos=76, tall=30, **text)
        kv.setmany(kv.find(body, n + 'Dropshadow'), font='RK_WinBig', ypos=77, tall=30, fgcolor='224 26 46 200',
                   xpos=text['xpos'] + 1, wide=text['wide'])
    kv.setmany(kv.find(body, 'WinReasonLabel'), ypos=101, **text)
    kv.setmany(kv.find(body, 'DetailsLabel'), ypos=111, **text)
    # the list: the crimson rule, a step down with the title over it. A row: the picture, the name with the class under
    # it, the four numbers under their words' ends
    kv.setmany(kv.find(body, 'ShadedBar'), ypos=131, tall=80, **text)
    line = kv.find(body, 'HorizontalLine')
    if line is not None:
        kv.remove(line, 'fillcolor')
        kv.setmany(line, image=T + 'notice_rule', scaleImage=1, xpos=PAGE_L + 11, ypos=141, wide=PAGE_W - 22, tall=5)
    kv.setmany(kv.find(body, 'TopPlayersLabel'), xpos=PAGE_L + 11, ypos=128, wide=100)
    cols = (('DamageThisRoundLabel', 'Damage', 173), ('HealingThisRoundLabel', 'Healing', 205),
            ('LifetimeThisRoundLabel', 'Lifetime', 238), ('KillingBlowsThisRoundLabel', 'Kills', PAGE_R - 11))
    for i, (head, _, right) in enumerate(cols):
        left = cols[i - 1][2] + 2 if i else right - 31
        kv.setmany(kv.find(body, head), xpos=left, ypos=128, wide=right - left, textAlignment='east')
    for n in ('ArenaWinPanelWinnersPanel', 'ArenaWinPanelLosersPanel'):
        panel = kv.find(body, n)
        kv.setmany(panel, xpos=0, ypos=8, wide=300)
        for i in range(3):
            who, y = 'Player%d' % (i + 1), 138 + 22 * i
            kv.setmany(kv.find(panel, who + 'Avatar'), xpos=PAGE_L + 11, ypos=y + 3)
            kv.setmany(kv.find(panel, who + 'Name'), xpos=PAGE_L + 28, ypos=y - 5, wide=94)
            kv.setmany(kv.find(panel, who + 'Class'), xpos=PAGE_L + 28, ypos=y + 4, wide=94)
            for _, part, right in cols:
                kv.setmany(kv.find(panel, who + part), xpos=right - 30, ypos=y, wide=30)


# ------------------------------------------------------------------ loading screen
def statsummary(root):
    """Map loading / performance report: the menu scene behind it instead of the class poster art."""
    body = _root(root)
    kv.setmany(kv.find(body, 'MainBackground'), wide=0, tall=0, visible=0)
    backdrop(body, shade=175)
    kv.setmany(kv.find(body, 'TitleBanner'), image=T + 'blank', tall=0)
    add(body, 'RK_LoadLogo', image('RK_LoadLogo', 25, 29, 251, 56, T + 'mm_logo', z=2))
    kv.setmany(kv.find(body, 'MapLabel'), font='RK_Title', fgcolor='236 232 232 255')
    kv.setmany(kv.find(body, 'OnYourWayLabel'), fgcolor='224 26 46 255')
    kv.setmany(kv.find(body, 'MapType'), fgcolor='128 124 130 255')
