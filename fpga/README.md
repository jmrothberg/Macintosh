# Current custom-board images

- **Macintosh.bit** — the working 128K machine. Artix A100T D3 / C3: keyboard, trackball, two disk slots, five-page help, and a Screen menu. **512 x 342** is the centered 640×480 picture. **1024 x 600** fills that panel. A copy is saved at [archive/previous-working/Macintosh-128k.bit](../archive/previous-working/Macintosh-128k.bit).
- **Macintosh-512k-2.bit** — the working 512K machine. Use this file for 512K. Screen and Disks appear only on the Finder menu, so an application's own last menu stays visible. Choosing **- Boot** clears both drives, starts that disk, and mounts the next card file in the other drive. `scripts/copy_disks.py` writes that next file with a `Y` and the same seven letters as the `Z` boot file. A boot disk with no partner, such as Fokker, leaves the other drive empty.
- **Macintosh-512k.bit** — an earlier 512K machine. It boots, but it does not insert the second disk of a two-disk game, and Screen and Disks cover an application's last menu. Kept so that image can be loaded again. The same file is saved as [archive/previous-working/Macintosh-512k-no-two-disk.bit](../archive/previous-working/Macintosh-512k-no-two-disk.bit). The memory map for both 512K images is in the [main README](../README.md#512k-architecture).
- **keyboard-trackball.bit** — Lattice U3 report forwarder. Already-working keyboard/trackball setups do not need this reflashed.

Use the [programming instructions](../hardware/programming/README.md). These are different chip images; do not interchange them. Neither is a Nexys image. On the board, the screen comes out of the VGA jack. On this computer, `./run_gui.sh` shows that same screen in the browser at `http://127.0.0.1:8089/rtl.html` for as long as its terminal stays open.

The two-drive build was confirmed on hardware. The image before this Screen menu, the one confirmed on the board, is [archive/previous-working/Macintosh.bit](../archive/previous-working/Macintosh.bit).
