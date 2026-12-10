# Macintosh in the desktop browser

Run `./run_browser.sh` from this directory or the repository root. The launcher starts a local server, opens the browser and supplies the shared ROM and startup disk. The default Macintosh has 512 KB RAM. Append `?ram=128` to the local URL to use 128 KB. [Hosted version](https://jmr-macintosh-128k.berry-panda-0208.chatgpt.site/)

Open **Disks** to pick a game or load a floppy image. To keep a document, save and close it inside the Macintosh, then use **Downloads** to export its disk before closing or refreshing the tab. Reload that disk to resume.

- `run_browser.sh` and `Start Macintosh.desktop` launch the local browser edition.
- [web-emulator/](web-emulator/README.md) contains the server, HTML and input code, interface artwork, Mini vMac sources and WebAssembly builds, browser tests and validation screenshots.
- `prepare_site.py` packages the local ROM, game disks and browser app for static hosting. `verify_browser_release.py` checks the package.
- [hosting/](hosting/) contains the hosted-site configuration and, when present, a local deployment checkout.
- The [shared disk library](../disks/README.md) supplies the same games used by the hardware. To watch the FPGA circuit simulation on the desktop, run `../run_gui.sh` instead. [A100T guide](../a100t/README.md)
