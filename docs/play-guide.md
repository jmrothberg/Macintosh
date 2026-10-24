# Games for the original Macintosh 128K

**[Play in your browser](https://jmr-macintosh-128k.berry-panda-0208.chatgpt.site)** · **[Back to the project](../README.md)**

The disk files are in `disks/`, together with the Write & Paint startup disk. They are 400K MFS disks for the original 64K ROM and **128K RAM**. The browser, the RTL simulator and the microSD copy all use these same files. The browser itself starts with 512K RAM. Floppy images in `DISK_512K/` appear in the browser Disks menu only; `scripts/copy_disks.py` does not put them on the FPGA card.

## Start here

1. Open the browser emulator and let the Macintosh boot automatically. Open **Disks** at the top-right of its screen and select a game disk.
2. Open that disk in Finder, then double-click the game. Keep the startup disk mounted; ordinary games use the second drive.
3. To change ordinary game disks, quit the game, select its disk icon in Finder, choose **File → Eject**, then choose another disk from **Disks**. No restart is needed.
4. A name ending in **- Boot** restarts the Macintosh and the game starts. Quit the game, or choose **Disks → Finder**, and it returns to the Write & Paint Finder. Picking another `- Boot` name restarts into that game.
5. Save within the game first, then use **Downloads** to keep your working disk before closing the browser. A **- Boot** game mounts the **Save Games** disk by itself and ejects whatever else was in that drive. Those saved games stay in this browser tab.

For local play, run `./run_browser.sh` from the project folder. It opens `http://127.0.0.1:8088` with the default ROM and disk already selected. Keep the terminal running. Do not open `index.html` directly.

## The disks

**01 — Alice & Amazing**

*Through the Looking Glass* (also known as *Alice*) is Steve Capps's original Apple chess-piece action game. Choose a piece to give Alice its moves, then click legal squares to dodge and capture the opponents. Press Space if the opening screen asks. Hold on the score to reveal the Cheshire Cat menu, including Quit. This is the early Apple chess-like game you remembered; Apple announced it with the Macintosh and sold it separately a few months later, rather than including a conventional chess program with every Mac. [History by original Mac developer Andy Hertzfeld](https://www.folklore.org/Alice.html).

The same original disk includes **Amazing**, Capps's maze program, and his Clock/font extras. Alice launch, piece selection, square movement and Quit were tested with 128K. Amazing launches and its Maze menu responds; completing or navigating a maze has **not** been verified.

**02 — Lode Runner**

A great first choice: collect gold, climb ladders and avoid guards. Open Lode Runner, then **Game → Start Game** (Alt+S in the browser). **Options → Mouse** selects mouse control; Options also offers speed adjustments. The disk includes Revenge and Championship level data, which have not been individually playtested. A level was started in 128K mode; keyboard/mouse options and animated gameplay were exercised. Full level completion was not tested.

**03 — Mouse Stampede**

A fast arcade game similar to Centipede. This disk also starts the game directly when used as a boot disk in the RTL/FPGA version. Choose One Player, then Start. Move the mouse and hold the button to fire. Tested with 128K: player motion, shots, enemies and score increase.

**04 — Daleks & StuntCopter**

**Daleks 0.3:** lure pursuing robots into one another; click the directional arrows surrounding your player. Player and enemy movement were tested.

**StuntCopter 1.0:** click Begin, move the helicopter with the mouse, then click to drop the stuntman toward the moving hay wagon. Drop and life-count changes were tested. Backspace exits a running round.

**05 — Missile & Orion**

**Missile 2.3:** point and click to intercept missiles before they destroy your cities. Firing, explosions and ammunition changes were tested.

**Orion 1.82:** a small space-flight simulator. Use its forward/stop/reverse controls and Help; thrust, speed changes and moving stars were tested.

**ChipWits**

Program a robot with icon logic to eat pie and zap zappers. The original 1984 400K disk, complete with its own System/Finder and every mission pack (Boomtown, ChipWit Caves, Doom Rooms, Greedville, Memory Lanes, Mystery Matrix, Octopus Garden, Peace Paths). Boots on its own or launches from Finder as an ordinary app. Not yet playtested.

**Brickles**

Breakout with spinning and oddball angled bricks — Brickles 7.0, © 1985–88 Ken Winograd, the authentic original on its own bootable 400K disk. Not yet playtested.

**Classics**

Two 1984 hits on one System disk. **Megaroids ][** is the authorized LightSpeed C rebuild of the slick Megamax Asteroids clone. **Strategic Conquest** 1.2 is Peter Merrill's conquer-the-globe wargame, copied app-and-files intact from its copy-protected original (the original's unreadable protection track cannot exist in a raw image; if the app re-checks it at launch it may refuse to run). Not yet playtested.

**Cap'n Magneto**

Al Evans's charming 1986 arcade-adventure: scavenge a planet to repair your ship. All three worlds, the instructions and the speech extras, with disk room left for saved games. Not yet playtested.

**Adventure**

The original cave-crawling text adventure — the 350-point Crowther & Woods Colossal Cave, ported by James Associates of Boulder. Not yet playtested.

## Add another disk

Put a valid raw **400K `.dsk`** image directly in `disks/`. Open **Disks** again: the local server discovers it automatically, without a catalog edit or a Macintosh restart. Its Finder volume name becomes the menu label. Run `python3 scripts/copy_disks.py` again to add that same file to the microSD. Files already on the card are kept, so saves stay. Newly added files are **not automatically certified as 128K compatible**.

The hosted build discovers the same folder when `scripts/prepare_site.py` runs. Publish that new build to update the online copy; a local file cannot appear on an already published remote server by itself. Existing open sessions keep their writable copies and do not silently replace them with a new master.

## FPGA / microSD

With the FPGA stopped, insert the microSD and run:

```bash
python3 scripts/copy_disks.py
```

An empty card is formatted as MBR FAT32. A card that already has files is left alone. With one FAT32 card mounted, that card is used. When several are mounted, the script asks which one. This copies every disk in `disks/` to the card root and keeps files already there, including saves. Safely eject afterward. The native FPGA **Disks** menu discovers these actual files and their Macintosh volume names. Keep the startup disk mounted for ordinary games, and eject in Finder before selecting a replacement. A **- Boot** name restarts the Mac onto that disk; power off and on to return to Write & Paint. Mount **Save Games** in drive 2 before that restart when the game wants a separate save disk. Ordinary Save writes directly to the image on SD, so there is no FPGA Downloads step.

For the same two-drive controller in RTL simulation, run `./run_gui.sh`. It builds its card from `disks/` as well. To boot directly from a particular game image, use `./run_gui.sh --disk disks/Lode Runner.dsk`. See [microSD instructions](MICROSD.md) for supported image/card formats and safe copying.

All supplied disks fit the existing 400K image interface. The owner has run this library from the microSD on the custom FPGA. Browser tests still do not by themselves prove a new disk image.

## Verification and sources

[play-manifest.json](play-manifest.json) records exact disk hashes, source downloads, transformations and test limits. Original game/application forks were preserved; disk names and inherited Finder layout were normalized. Screenshots are in this folder. The disk files are in `disks/`.

**Not in the 128K set:** the tested Sargon III preservation image repeatedly returned to Finder instead of opening the chessboard on 128K. Prince of Persia and other larger-memory games are outside this collection. Mac Tetris 1.2 is 800K HFS, which the 64K ROM cannot mount, so its image stays in `downloads/games/candidates/` rather than `DISK_512K/`. Dark Castle images live in `DISK_512K/` for the browser. No 512K fallback was used to qualify a 128K game.

These archival games retain their original copyrights. This folder does not claim they are all freeware or relicense Apple/System/game media under the emulator's GPL. Missile is GPLv2; Orion retains its original shareware notice and terms.
