"""REAPER PATCH NOTES on the main menu (menu.patch_notes): the 9th entry under HUD SETTINGS; under the pointer it shows this
page beside the buttons. Edit the text here for each update; the page is drawn by menu.patch_notes_art.

game: a menu cannot open a panel of its own on hover, so the entry is one big CExImageButton whose armed picture
is the page (its SubImage, placed on the page's box); clear panels over the rest of the button keep the pointer
from arming it anywhere but on the entry itself.
"""

VERSION = '1.4.6'

# the first thing on the page, in red
ALERT = ('LOW HP GLITCH IS BACK',
         "The Blackwall's full-screen glitch under half health was broken since 1.2: only the red health card showed. "
         "It is back now. Don't want it? HUD SETTINGS > LOW HP GLITCH > OFF.")

NEW = [
    'HEALTH BAR: PILLAR, a wider bar with a 75 / 50 / 25 scale. CLASSIC keeps the old one.',
    'HUD SETTINGS in a clearer order, with previews for HEALTH BAR and LOW HP GLITCH.',
    'Target ID: SIZE (M / L / XL) and BACKGROUND (SEE-THROUGH / SOLID).',
    'CARD SIZE for the health and ammo cards, LOW HP GLITCH on or off.',
    'Bigger, easier to read target ID, meter labels and resistance icons.',
    'Fixed: kill sounds at the wrong pitch, FIND A GAME hidden until hovered.',
]

NEXT = [
    'Bigger text on the Engineer building panels.',
    'Semi-transparent panels: health, ammo, buildings, scoreboard.',
    'A softer crosshair outline option.',
    'Your crosshair stays until update.bat adds the HUD one.',
]

FOOT = 'Settings: 08 HUD SETTINGS. Most apply after you close TF2 and run update.bat.'
