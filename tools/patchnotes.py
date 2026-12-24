"""REAPER PATCH NOTES on the main menu (menu.patch_notes): the 9th entry under HUD SETTINGS; under the pointer it shows
this page beside the buttons. Edit the text here for each update; the page is drawn by menu.patch_notes_draw.

game: a menu cannot open a panel of its own on hover, so the entry is one big CExImageButton whose armed picture
is the page (its SubImage, placed on the page's box); clear panels over the rest of the button keep the pointer
from arming it anywhere but on the entry itself.
"""

# under the note, in a red box
ALERT = ('LOW HP GLITCH IS BACK',
         "The Blackwall's full-screen glitch under half health was broken since 1.2: only the red health card "
         "showed. It is back now. Don't want it? HUD SETTINGS > LOW HP GLITCH > OFF.")

# the first thing on the page, large and in white, over the alert: a note to every player (None: no box)
NOTICE = ('A NOTE ON TESTING',
          'For personal reasons I could not test the updates after 1.2 in game as thoroughly as I would like. If you '
          'run into a bug, please report it on GitHub, on Discord or as a comment on my Steam profile. Thank you for '
          'your patience.')

# every update since 1.0, newest first: (version, [(line, important)]); important lines are drawn in red
VERSIONS = [
    ('1.4.8', [('PILLAR: overheal climbs inside the bar', True),
               ('GLASS: no stray bars or black corners', True),
               ('KOTH: both teams\' times show', True),
               ('CTF score on its own row under the timer', False),
               ('Engineer: metal gained and spent shows', False),
               ('Medic: READY no longer hides the percent', False),
               ('Readable capture count on the points', False),
               ('Round end, arena and MvM screens fixed', False),
               ('GLASS on notices, menus and votes too', False),
               ('Readable switched-off buttons', False),
               ('Fixes: MINMODE, LARGE cards, 4:3 screens', False)]),
    ('1.4.7', [('PILLAR shows overheal over the bar', True),
               ('PILLAR bar in the target ID, with overheal', True),
               ('GLASS on meters, Uber, kill feed and more', True),
               ('RESPAWN TIMER SIZE (S / M / L)', False),
               ('Crosshair OUTLINE option removed', False)]),
    ('1.4.6', [('Low HP glitch back (broken since 1.2)', True),
               ('HEALTH BAR: PILLAR, a wide bar with a scale', True),
               ('PANELS: GLASS, see-through cards', True),
               ('Crosshair OUTLINE: DARK, GREY or LIGHT', False),
               ('OBJECTIVE SIZE: payload track and points', False),
               ('Target ID: GLASS, bigger second line', False),
               ('TF2\'s crosshair stays until update.bat', False),
               ('Bigger Engineer building text', False),
               ('Fixes: CORNERS meters, 4:3 screens, update.bat', False),
               ('REAPER PATCH NOTES on the main menu', False),
               ('HUD Settings reordered, more previews', False)]),
    ('1.4.5', [('LOW HP GLITCH on or off', False),
               ('TARGET ID SIZE (M / L / XL) and TARGET ID BACKGROUND', True),
               ('Readable target ID, meter names and Vaccinator icon', False)]),
    ('1.4.4', [('HUD Settings: DISTANCE, CARD SIZE, CORNERS+, crosshair SIZE', True),
               ('FLATLINE death screen, preview pictures, scrolling', False),
               ('Kill sounds at their own pitch', False),
               ('FIND A GAME and BACK show from the start', False),
               ('Fixes: 21:9 screens, TF2 on another drive, sound cache', False)]),
    ('1.4.2', [('Linux: the HUD\'s fonts load', False)]),
    ('1.4.1', [('No low HP sound while spectating a hurt teammate', False)]),
    ('1.4', [('Linux support: update.sh', True)]),
    ('1.3.1', [('Cow Mangler bar the right way round on BLU', False)]),
    ('1.3', [('Chat redesigned: black glass, COMMS // FILTERS header', True),
             ('Bigger chat text, chat filters in the HUD\'s look', False)]),
    ('1.2', [('Server welcome screen in the HUD\'s look', False),
             ('Scoreboard, chat, kill feed, voice menu in the HUD\'s lettering', False),
             ('Voice menu slides in above the chat', False),
             ('Main menu alerts off the buttons', False)]),
    ('1.1', [('Hitmarker put out on respawn and round restart', False),
             ('Team strips evenly spaced round the timer', False)]),
    ('1.0', [('First release', True)]),
]

VERSION = VERSIONS[0][0]   # the newest listed (the VERSION file should say the same: build.py warns if not)

NEXT = []   # what comes next (none listed: the note above says where to send ideas and bugs)

FOOT = 'Settings: 08 HUD SETTINGS. Most apply after you close TF2 and run update.bat (Linux: update.sh).'
