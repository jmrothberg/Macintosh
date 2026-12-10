# Game library sources and assembly

The current collection, controls and compatibility evidence are in [the play guide](../docs/play-guide.md). The disk files, including Write & Paint, are in `disks/`, named for the game. The browser, the simulator and `scripts/copy_disks.py` all use that folder. `scripts/copy_disks.py` also copies `disks/512K/`.

## Source records

`game-sources.json` records the Missile and Orion download URLs, licenses and hashes. `catalog-games.json` records the two base images produced by `build_games.py`; `build_128k_library.py` assembles the shared game disks from verified inputs. Source media and author-page records are retained under `disks/downloads/games/`.

- [Missile](https://www.mrob.com/pub/comp/missile20.html): Robert P. Munafo's mouse-controlled missile-defense game. Its [source release](https://www.mrob.com/pub/source/missile.html) is GPLv2. Actual 128K browser testing covers launch, falling missiles, firing and ammunition change.
- [Orion](https://www.mrob.com/pub/comp/orion.html): Robert P. Munafo's space-flight simulator. Its original shareware notice remains intact; it is not relabeled as GPL or freeware. Actual 128K browser testing covers launch, thrust, changing speed and the moving star field.

![Missile in the 128K browser](evidence/missile-game.png)
![Orion in the 128K browser](evidence/orion-game.png)

The shared `disks/*.dsk` files are tracked in Git. `disks/games-128k.dsk` is the build input for the Missile & Orion disk, not a separate disk the programs mount. Combined disk images retain the copyrights of their System, Finder and application contents; the project's source license does not relicense those programs. The hosted edition includes separately packaged default runtime assets. See [third-party notices](../THIRD_PARTY.md).

## Rebuild

Supply the original ROM and documented Write/Paint source disk locally, then run:

```bash
python3 software/build_games.py --download
python3 software/build_128k_library.py
```

The builders verify known input/output hashes, preserve data and resource forks, update MFS allocation and directory metadata, and check retained forks byte-for-byte. They are constrained assemblers for known inputs, not general filesystem repair tools. Existing differing outputs are refused; preserve saves before intentionally replacing an output. Normal play does not rebuild library masters.

The base outputs are `disks/Write & Paint.dsk` and `disks/games-128k.dsk`. Both are raw 409600-byte MFS images with distinct Macintosh volume names. `games-128k.dsk` is the Missile & Orion build input and is not shown in the menu. The shared game images are written into `disks/` under the game’s name. The shared catalogue chooses the default startup image and discovers disks placed directly in that folder.

## Use and test scope

Keep Write & Paint in the startup drive. Insert a game through Disks, quit its application before ejecting, and use Finder File → Eject before replacing its volume. Browser working copies must be downloaded to preserve saves; FPGA saves persist directly inside the SD image.

**Quarry** (`software/quarry/`, disk `disks/512K/Quarry.dsk`) is the original 512K first-person block game. It is not part of the 128K library build and it is not a startup disk. `make -C software/quarry disk` cross-compiles it and writes that disk. `python3 scripts/copy_disks.py` copies `disks/512K/` onto the card with the other images. Open Quarry from the System that is already running. The mouse looks; arrows or W A S D walk; Space jumps; the button breaks; Return places; 1–8 select the hotbar; C opens crafting. Fists break dirt, wood, and surface cobble, not stone. A stick and cobble craft the pick, which breaks stone. File → Save and File → Load keep the world on the floppy.

**Quarry on the FPGA.** It runs on `fpga/Macintosh-512k-3.bit` but is too slow to play (2026-11-14). Speeding it up is still to do. Earlier builds crashed there with system error ID 2. GCC's store merging joined two byte stores into one word store at an odd address. The real 68000 rejects that, while the browser's Mini vMac does not check for odd addresses at all. The Makefile now builds with `-fno-store-merging`, and with `-Werror=frame-larger-than=2048` because an application gets about 8 KB of stack. A game that works in the browser can still hit ID 2 on the board. See [software/quarry/README.md](quarry/README.md).

The browser's launch/control evidence is game-specific. [RTL disk-exchange acceptance](../docs/RTL_DISK_EXCHANGE_ACCEPTANCE.md) verifies native insertion, Finder eject and reinsertion; it is not full RTL game playtesting. Physical joystick, SD, display and audio acceptance remain pending. Dark Castle is in `disks/512K/` for the browser. Prince of Persia is outside this collection.
