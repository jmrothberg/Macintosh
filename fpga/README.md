# Current custom-board images

- **Macintosh.bit** — Artix A100T D3 / C3: keyboard, trackball, two disk slots and five-page Macintosh-style help.
- **keyboard-trackball.bit** — Lattice U3 report forwarder. Already-working keyboard/trackball setups do not need this reflashed.

Use the [programming instructions](../hardware/programming/README.md). These are different chip images; do not interchange them. Neither is a Nexys image. On the board, the screen comes out of the VGA jack. On this computer, `./run_gui.sh` shows that same screen in the browser at `http://127.0.0.1:8089/rtl.html` for as long as its terminal stays open.

The two-drive build was confirmed on hardware. This release adds the five-page help menu and `- Boot` disk selection, confirmed on hardware 2026-10-23 (trackball, keyboard, boot into a chosen game disk). Checksums and source manifests are alongside the images. Older versions are in [archive](../archive/README.md).
