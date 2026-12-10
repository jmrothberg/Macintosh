# Software library tools

The playable 128K disks are in `disks/`. [The play guide](../docs/play-guide.md) describes them. A file there is the game’s name, plus `BOOT` when the game must start the Mac. `library.json` and `mac_software.py` select the default startup disk and the shared catalogue. The browser, `./run_gui.sh` and the microSD copy all use that folder. Images in `disks/512K/` are on the browser menu and are copied to the FPGA card by `scripts/copy_disks.py`.

Copy those images onto a mounted FAT32 card with:

```bash
python3 scripts/copy_disks.py
```

Existing images containing saves are preserved. No formatting or raw-device writes occur. See [microSD workflow](../docs/MICROSD.md).

`build_games.py` and `build_128k_library.py` are source-image assembly tools, not launchers. They preserve resource forks and verify known input/output hashes. `personalize_finder.py` changes only the recognized Finder resources on copies. Downloaded inputs live in `disks/downloads/`. The shared disks live in `disks/`. The simulator's writable card is `disks/write-paint-missile.card.img`, in that same folder.
