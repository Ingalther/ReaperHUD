(DON'T FEAR) THE REAPER HUD  -  a red and black cyberpunk TF2 HUD
Made by Ingalther  -  version 1.4.8
==============================================================

Beyond the Wall (黒壁の彼方): black glass, crimson light and a broken signal, seen through the
terminals of a Japanese megacorporation.

Discord: https://discord.gg/YyzBcAAYa2

INSTALLATION
------------
1) Download the newest ZIP from https://github.com/Ingalther/ReaperHUD/releases/latest
   (or Code > Download ZIP) and extract it.
2) Put the extracted folder (ReaperHUD-main) into
   ...\steamapps\common\Team Fortress 2\tf\custom\
   resource, scripts, materials and info.vdf must sit directly inside it.
3) Remove any other HUD from custom and restart TF2.

Linux / Steam Deck: the same, with two differences.
- The folder is ~/.local/share/Steam/steamapps/common/Team Fortress 2/tf/custom/
  (Steam from Flatpak: ~/.var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/...).
- Rename the extracted folder to reaper-hud: TF2 on Linux can leave out a folder with capital letters
  in its name. ./update.sh (see UPDATING) does that for you.

WHAT'S IN IT
------------
- Main menu: a looping video of the Wall's circuitry behind the REAPER logo, your profile and rank,
  the friends panel, quick buttons (server browser, create server, music on / off), and its own
  menu music and startup video.
- In game: health and ammo as black glass cards either side of the crosshair, with the live class
  model as an ID photo and red and cyan glitch copies on the digits; item meters, ÜberCharge, metal
  and sticky strips, the kill streak row, teammates' slots at the top with their health and respawn
  time.
- Glitches set off by the game: near death the Blackwall breaks through the screen (with its sound),
  the ammo card flickers when low, the über strip flickers READY when full.
- Team colours: crimson on RED, azure on BLU, the whole HUD over.
- Kill feed, damage numbers, target ID (a health tag over the player you look at), killcam, win
  panel, notifications, Engineer / Spy menus, a hitmarker and directional damage arcs.
- Class select as a code matrix, a split team select, an armoury-style loadout page, and the
  backpack, crafting, scoreboard, MvM and loading screens in the same look.

REAPER PATCH NOTES
------------------
"Reaper Patch Notes" in the main menu, under HUD Settings: point at it to see what changed in the
latest update and what comes next.

HUD SETTINGS
------------
"HUD Settings" in the main menu:
- Layout: CENTRED (default) or MINMODE        (console: cl_hud_minmode 0 / 1)
- Distance: how far out the health and ammo cards sit: CLOSE (default), WIDE, CORNERS or CORNERS+ (right in
  the bottom corners); CARD SIZE: S, M (default) or L
- Player: 3D MODEL or 2D IMAGE                (console: cl_hud_playerclass_use_playermodel 1 / 0)
- Health bar: PILLAR (default), a wide liquid column with a 75 / 50 / 25 scale, overheal climbing it as a second, white
  level, and the same bar in the target ID's health; or CLASSIC, the thin gauge
- Low HP glitch: ON (default) or OFF: the Blackwall's glitch and sound at low health; off, the health card only turns red
- Panels: SOLID (default) or GLASS: what the HUD shows while you play lets the scene show through: the health, ammo,
  ÜberCharge and building cards, the item meters, the kill feed, the match status at the top, the notices, the
  Engineer's and Spy's menus, the death and respawn cards, the item cards, the payload track and the scoreboard
- Crosshair: six of the HUD's own, your own (MINE) or the game's (DEFAULT); SIZE: S, M (default) or L.
  TF2's own crosshair stays until update.bat has added the HUD's
- Speedometer: OFF (default) or ON: how fast you move, as a small grey number under the crosshair
- Target ID background: SEE-THROUGH (default), GLASS (a clear card) or SOLID (a dark card for bright maps)
- Target ID size: M (default), L or XL: the name, building info, ÜberCharge and health of whom or what you look at
- Objective size: S, M (default) or L: the payload track, the control point icons and the capture ring
- Kill sound: six Blackwall sounds, TF2's own, or off
- Death screen: OFF (default) or FLATLINE, Cyberpunk 2077's death screen over the death cam
- Respawn timer size: S, M (default) or L: the "Respawn in" card at the top while you are dead
- Quick fixes: one click each for broken sounds, broken HUD colours and invisible players
The distance, the card size, the health bar, the low HP glitch, the panels, the crosshair, its size, the speedometer, the target ID background and size, the objective size, the kill sound, the death screen and the respawn timer size take effect through update.bat:
pick, close TF2, run update.bat.

GOOD TO KNOW
------------
- Interface files only (layouts, animations, images, sounds): nothing VAC looks at. The images use
  the path sv_pure allows, so the HUD works on Valve's casual servers too.
- No fonts to install: the HUD brings its own.
- On screens narrower than 16:9 the cards come in as far as they need to fit: CLOSE and WIDE on 4:3
  and 5:4, WIDE a little on 16:10. LARGE cards stand a little higher on 4:3 and 5:4, over the
  objective (CORNERS+ as high as CORNERS). update.bat reads the resolution TF2 last ran at: after
  changing it, run update.bat again.
- The launch option -novid skips the startup video; -nostartupsound mutes the menu music.

UPDATING
--------
With TF2 closed, run update.bat. It pulls the latest version, rebuilds the HUD from TF2's current
files and checks the install: another HUD or a mod in tf\custom that mixes its files in with this
one's is named and can be moved into tf\custom_disabled (nothing is deleted). It writes
rk_report.txt next to itself: send that along with a screenshot when you report a problem.
Files of your own in the HUD's folders stay; one where the HUD now needs that name is kept beside
it as <name>.rk_yours.
update.bat needs Git, Python 3, Pillow and numpy (all free) and offers to install the missing ones.
On Linux and the Steam Deck, open a terminal in the HUD's folder and run ./update.sh instead: it does
the same, wherever this file says update.bat. It needs git and Python 3; Pillow and numpy it sets up
by itself, in tools/.venv.

UNINSTALL
---------
First, in HUD Settings, pick CROSSHAIR > DEFAULT and KILL SOUND > TF2, close TF2 and run update.bat:
that turns TF2's own crosshair back on and puts back a kill sound of yours the HUD had set aside.
Then delete the HUD folder from tf\custom and restart TF2. Skipped that step? Type crosshair 1 in
the console, and rename any killsound.wav.rk_off in tf\custom or tf\sound\ui back to killsound.wav.
Had GLASS or SOLID as the target ID background? Type tf_hud_target_id_alpha 100 for TF2's default.
The desktop shortcut keeps the HUD's icon: delete it and make a new one in Steam (Team Fortress 2 >
Manage > Add desktop shortcut).

The menu music, startup video, menu video and Blackwall sounds come from Cyberpunk 2077
(CD PROJEKT RED). This is a fan-made HUD, not affiliated with CD PROJEKT RED or Valve.

Licence: CC BY-NC-SA 4.0 (see LICENSE.txt). The fonts in tools/fonts are under the SIL Open
Font License 1.1 (see tools/fonts/OFL.txt).
