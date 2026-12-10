# JMR’s Macintosh

Run a classic Macintosh on the **Artix-7 A100T FPGA** or the **Xteink X4 Pro e-ink reader**. Both machines can boot Write & Paint and use the same microSD for games and saved documents. A browser version runs on a desktop computer.

| Platform | Macintosh configuration | Start here |
| --- | --- | --- |
| [A100T FPGA](a100t/README.md) | 128 KB or 512 KB RAM, VGA, keyboard and trackball | Use the 512K bitstream for the full game library. |
| [Xteink X4 Pro](x4-pro/README.md) | 512 KB RAM, 64 KB ROM, e-ink, touch and Bluetooth input | Boot into Finder. The working e-ink mode gives roughly 6–7 FPS during steady pointer movement. Copy games over USB-C. |
| [Desktop browser](desktop/README.md) | Mini vMac, 512 KB RAM by default | Run `./run_browser.sh` or [play online](https://jmr-macintosh-128k.berry-panda-0208.chatgpt.site/). |

## Shared disks and saves

[disks/](disks/README.md) is the top-level library for all three platforms. The two hardware builds share an **MBR-partitioned FAT32 microSD** with raw 400 KB Macintosh disk images at its root. Write & Paint is `BOOT.DSK`. Save and close your document, then shut down before moving the card. Browser users export their working disk from **Downloads**.

Select a two-disk game’s **- Boot** entry to load both volumes. The X4 Pro handles Dark Castle’s return to disk 1 after a death. For automatic reinsertion on the A100T, use the [512K disk-return image](a100t/fpga/README.md).

With the card in the X4 Pro, run `python3 x4-pro/copy_disks.py --library` to add missing games and keep existing saves. With the card in a computer, use the [A100T card preparation guide](a100t/docs/MICROSD.md).

[roms/](roms/) holds the shared ROM. [software/](software/README.md) and [mac_software.py](mac_software.py) define and prepare the game catalog. For the FPGA circuit simulator, run `./run_gui.sh`. Each platform guide lists its source, tools and build outputs. [Third-party notices](THIRD_PARTY.md)
