# Software library tools

The playable 128K disks are in [games/](../games/README.md). The default boot image and shared catalogue are selected by `library.json` and `mac_software.py`. Use `./run_browser.sh` for fast play or `./run_gui.sh` for actual RTL simulation.

Copy all installed images directly into a mounted FAT32 card root with:

```bash
python3 scripts/copy_disks.py /media/jonathan/YOUR_CARD
```

Existing images containing saves are preserved. No formatting or raw-device writes occur. See [microSD workflow](../docs/MICROSD.md).

`build_games.py` and `build_128k_library.py` are source-image assembly tools, not launchers. They preserve resource forks and verify known input/output hashes. `personalize_finder.py` changes only the recognized Finder resources on copies. Downloaded inputs live in `downloads/`; generated and working media stay outside Git except the curated numbered game images.
