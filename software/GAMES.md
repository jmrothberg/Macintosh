# Initial game-pack sources and build notes

The current five-disk collection and play instructions are in **[games/README.md](../games/README.md)**. This page preserves the source/license and gameplay evidence for the initial Missile/Orion pack.

Two small, genuinely 128K-compatible programs are installed from their author's own downloads. Both were run with the project's original 64 KiB ROM and 128 KiB RAM browser configuration. The images use the existing original System and Finder; no larger disk emulation or ROM change is needed.

## Available disks

- **Write & Paint** (`write-paint-missile`): original applications retained byte-for-byte; Finder desktop metadata rebuilt, plus Missile 2.3. About 43 KiB remains free before use. MacPaint's writable workspace and mouse drawing were tested after adding the game.
- **Missile & Orion** (`games-128k`): Missile 2.3 and Orion 1.82, with System/Finder and original desk-accessory data. MacPaint, MacWrite, Font Mover and Sample Memo are omitted from this copy to make room. About 86 KiB remains free.

The physical media files are `disks/library/write-paint-missile.dsk` and `disks/library/games-128k.dsk`. Each is a raw 409600-byte MFS disk, suitable for the browser file picker and the project's shared GUI/microSD software selection. They are separate copies: the original `disks/MacWrite-1.0-MacPaint-1.0.dsk` is unchanged. Finder displays the names **Write & Paint** and **Missile & Orion**. Generated disks have distinct creation dates, rebuilt DeskTop metadata, and matching primary/backup volume records. The unmodified original is no longer a duplicate menu entry.

## Missile 2.3 — point and fire

Robert P. Munafo's 1984 Missile Command-style game. Move the mouse crosshair and click to make an explosion that intercepts descending missiles and protects the cities. The Game menu offers game options. On a joystick-backed FPGA, the stick supplies pointer movement and the mouse button supplies firing once that board input path is accepted.

**Observed test:** booted the games disk in 128K mode, launched Missile 2.3, saw descending missiles and city skyline, clicked to fire, observed the explosion and ammunition decrease from 8 to 7. Tested at the browser's default 8× CPU setting; no change to 1× was needed for this interaction. Long-session gameplay and FPGA gameplay were not tested.

![Missile running in the 128K browser](evidence/missile-game.png)

Author sources: [Missile page and binary](https://www.mrob.com/pub/comp/missile20.html), [GPLv2 source release and 128K compatibility statement](https://www.mrob.com/pub/source/missile.html). The game binary was downloaded directly from the author; its hash is recorded in `game-sources.json`. Missile's source is GPLv2. The combined boot image also contains Apple's original system/applications and is therefore kept local and ignored by Git; it is not a freely redistributable GPL disk image.

## Orion 1.82 — fly among nearby stars

Robert P. Munafo's space-flight simulator, originally written for the 128K Macintosh. The supplied 1.82 release is dated September 3, 1988. Bottom controls provide forward/stop/reverse thrust and view controls. Click **Help** for its integrated instructions; the help can stay visible while controls operate.

**Observed test:** launched in 128K mode, saw labeled stars and planets, clicked forward thrust, observed speed change from 0 to 0.096 AU/sec and the star field move, then opened Help. Tested at the default 8× CPU setting. Orbital navigation, all help pages and long sessions were not tested. This is a space-flight simulation, not a claim of compatibility with unrelated newer Mac games.

![Orion flight controls and original notice](evidence/orion-game.png)

Source: [author's Orion page and binary](https://www.mrob.com/pub/comp/orion.html). The original in-app notice identifies it as **shareware**, permits duplication/distribution for non-commercial use while retaining the notice, and describes a historical four-week evaluation/$7 registration arrangement. Those notices remain intact. This is not relabeled as freeware or GPL, and no payment/contact action was taken.

## Rebuild or provision on another computer

Git contains the catalog, checksums and assembly code, not the ROM or disk images. Supply your original ROM and the documented Write/Paint boot disk locally first. Then:

```bash
python3 software/build_games.py --download
```

This downloads the two pinned MacBinary files from their author if missing, verifies their SHA256 values, and creates the two library disks. Existing differing output images are refused; preserve any user saves before intentionally using `--force`. Normal use does not rebuild or modify library masters.

`software/game-sources.json` records download URLs, source licensing and hashes. `software/catalog-games.json` records image hashes, contents and compatibility evidence. The builder uses only Python's standard library. It parses the original MFS directory sector-by-sector, preserves retained data/resource forks, allocates game forks into free blocks, repacks the directory without crossing sector boundaries, updates the allocation map/file count/free space, and verifies all retained forks byte-for-byte. Running it again reproduced the exact tested image hashes. It is a constrained assembler for these known inputs, not a general filesystem repair tool.

The games' binary payloads and both assembled images remain ignored by Git. Author-page snapshots are retained locally under `downloads/games/`. The separately packaged hosted edition includes the selected ROM and boot images as default runtime assets; these retain their original copyrights and are not relicensed under GPL.

## Acceptance boundaries

Both games have actual 128K browser launch/control evidence. The combined disk additionally passed MacPaint workspace creation and drawing. This does **not** establish completed RTL game playtesting, physical SD operation, joystick performance or all-game compatibility. Dark Castle is excluded because it requires more than 128K. The shared 400K image format keeps these programs on the same software-delivery path as the FPGA project without a new disk geometry implementation.

## Changing disks in the browser

Leave Write & Paint mounted as the startup disk and insert Missile & Orion into the second drive. Quit the running application before ejecting its disk. In Finder, select the games disk icon and choose File → Eject. Reinsert its retained working copy from the browser controls; no restart is needed. The early Finder may refuse removal of the system disk through this command. Host controls do not force-remove a disk that the guest is using.

Verified with the renamed masters: both icons display their correct names; games disk ejection, download and reinsertion succeed while the same browser/CPU instance continues. Download all working disks produces a ZIP with two complete 400K images and valid CRCs. Existing open browser sessions retain their old in-memory disk copies: download any saves, then refresh once to load the corrected library.

![Distinct Finder disk names](evidence/finder-disk-names.png)
