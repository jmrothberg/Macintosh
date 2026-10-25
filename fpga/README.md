# Current custom-board images

- **Macintosh.bit** — Artix A100T D3 / C3: keyboard, trackball, two disk slots, five-page help, and a Screen menu. **512 x 342** is the centered 640×480 picture. **1024 x 600** fills that panel. Screen and Disks both hide when a game removes the menu bar.
- **keyboard-trackball.bit** — Lattice U3 report forwarder. Already-working keyboard/trackball setups do not need this reflashed.

Use the [programming instructions](../hardware/programming/README.md). These are different chip images; do not interchange them. Neither is a Nexys image. On the board, the screen comes out of the VGA jack. On this computer, `./run_gui.sh` shows that same screen in the browser at `http://127.0.0.1:8089/rtl.html` for as long as its terminal stays open.

The two-drive build was confirmed on hardware. The image before this Screen menu, the one confirmed on the board, is [archive/release-20261025T223418.779248Z/Macintosh.bit](../archive/release-20261025T223418.779248Z/Macintosh.bit). Checksums and source manifests are alongside the images. Older versions are in [archive](../archive/README.md).
