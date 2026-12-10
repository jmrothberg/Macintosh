# Macintosh 512K on Xteink X4 Pro

This target builds the repository's Mini vMac 512K core with the 64 KiB ROM and the complete 512K browser disk catalog embedded in the firmware. The packer shares identical sectors across disks, compresses them in groups and checks every reconstructed disk against the personalized browser image.

## Build

From this directory with PlatformIO Core installed:

    git clone https://github.com/hellominecraft913-dev/Ink-boy .deps/Ink-boy
    git -C .deps/Ink-boy checkout f3b550eebc7ed350ee137c7d8a9800b4b9ba7d13
    git -C .deps/Ink-boy apply ../../patches/x4-quiet-refresh.patch
    pio run -e x4-pro

The application image is `.pio/build/x4-pro/firmware.bin`. It includes the user's media and is intended for personal use. See [the emulator notices](../desktop/web-emulator/THIRD_PARTY.md). Back up and verify the individual reader's flash and inspect its partition table and boot configuration before selecting an installation offset. This target uses the partition layout read from the development reader.

## Programs and games

Tap **Disks** at the top right. The two page buttons also open and page through the picker. Tap a disk name to use it. Ordinary disks appear in the second drive in Finder. Double-tap the disk icon and then the application. Eject a mounted floppy in Finder before replacing it.

A name ending in **- Boot** restarts the Mac from that disk. Its partner disk or Save Games is mounted when the catalog calls for one. **Finder** in the picker returns to Write & Paint. **Boot: Auto** is the default each time you open Disks. Leave it there to insert an ordinary disk or launch a new **- Boot** game. Tap it to switch to **Boot: Force** only when you want to restart from the next disk you choose. The disk needs a bootable System, and restarting discards unsaved work.

Hold **Previous Page** for 1½ seconds to leave a stuck game or disk prompt and restart the emulated Mac in Write & Paint Finder. This discards unsaved progress. In the Bluetooth pairing panel, Previous Page selects a device. Close that panel with a long press on **Next Page** first.

For a paired game, select its **- Boot** entry. The reader keeps both volumes available throughout the game and restores ejected disks to their own drives. If a prompt persists, tap a page button, leave **Boot: Auto**, and select the requested disk. Either member of the active pair can be reinserted this way, including its **- Boot** entry. To deliberately restart the same game, switch **Boot: Force** first.

Tap **Disks → Light: Off** to turn the frontlight on at medium brightness. Tap **Light: On** to turn it off. The light starts off when the reader boots.

## Type on the screen

Place the insertion point in your Mac app, then tap **Disks → Keyboard**. The keys send keystrokes to the active app. Tap **Shift** before a capital or a shifted symbol, or **Cmd** before a shortcut shown in the app’s menus. Modifiers apply to the next key. **123** opens numbers, punctuation and arrows, **ABC** returns to letters, and **Done** closes the keyboard.

## Copy disks over USB-C

Save and close your current Mac document before connecting. Opening the USB serial port can restart the reader. Leave the microSD inserted, wake the reader, and connect a USB-C data cable. From the repository root, run the following command to choose one or more disk images in a file picker.

```bash
python3 x4-pro/copy_disks.py
```

You can also give filenames directly, for example `python3 x4-pro/copy_disks.py "disks/Brickles.dsk"`. The helper requires Python 3 and pyserial (install with `python3 -m pip install pyserial` in a virtual environment if needed). The picker also uses Tk. Use `--port` to select the reader when multiple Espressif USB devices are connected.

For a card shared with the **A100T**, use an MBR-partitioned FAT32 microSD. The USB copier accepts raw **409,600-byte MFS** floppy images and writes them to the root using the A100T filenames. Write & Paint uses `BOOT.DSK`. Games and the Save Games disk use the same short names as the FPGA card preparation tool. Finder saves documents inside these images. Both machines open the same writable files.

To add the complete library, run `python3 x4-pro/copy_disks.py --library`. This adds missing disks in FPGA menu order and preserves existing copies and saves. Use `--list` to inspect the card format and root filenames. A single-file upload verifies the SHA-256 checksum on the card and refuses to overwrite a different saved copy. The A100T supports up to 64 root images. Its working 512K bitstream expects a paired startup disk and its second disk in adjacent directory entries.

The X4 Pro keeps its built-in disk menu and shows additional root images by their Macintosh volume names. On upgrade, it moves previous catalog imports from `/MacDisks/` when the shared destination is free. If both copies exist, the previous import stays available separately. To switch machines, save and close the document, shut down the device, then move the card. [FPGA microSD guide](../a100t/docs/MICROSD.md)

## Saving and turning off the reader

Insert a FAT32 or exFAT microSD card before starting the reader. In MacWrite or MacPaint, choose **File → Save**, name the document, and close it. Finder shows the document on the Mac disk you selected. The reader uses the same disk filenames at the root of the card as the FPGA installation. Write & Paint is `BOOT.DSK`. The reader opens existing images in place and creates an image from its embedded copy only when that file is missing. On later boots it opens that same copy. Without a usable card at startup, the embedded disks are read-only.

After saving and closing the document, hold the physical **Power** button for about 1½ seconds. Wait for **Macintosh is asleep** before removing the card. Press **Power** to wake the reader. The USB console command `sd-status` reports card readiness and the number of successful disk writes this session.

Mounted disk images are cached in external RAM when space permits. Guest writes are synchronized to microSD before the Mac receives a successful write response. The Macintosh uses Eastern time from the reader’s hardware clock. The USB command `clock-set <Unix epoch seconds>` synchronizes the hardware clock to UTC, and `clock` displays local time.

## Display and controls

Hold the reader in landscape. Finder’s **Screen** menu switches between **512 x 342** (centered, native pixels) and **Full screen** (fills the 800 × 480 panel). The choice is saved and defaults to full screen. Touch maps to the active display size. The Enterprise ship at the left opens the guest menu; drag to **About the Finder** and release to see the personalized JMR About box. The USB serial console accepts one command per line:

- `status` reports the detected display controller and variant, requested preset, uptime and completed display calls.
- `mouse 180 130 1` presses the mouse at guest coordinates. Send more positions with 1 to drag and 0 to release.
- `key 37 1` and `key 37 0` press and release a Macintosh key by hexadecimal scancode (37 is Command).
- `frame` returns the current guest framebuffer as binary PBM.
- UC8279 revisions 0x02 and 0x68 start with a factory refresh and then use the pinned Ink-boy driver’s fast-window preset (40% differential waveform, PLL 0x0F, 20 MHz SPI). Mouse motion, drawing and menu changes all use the same waveform. The driver updates the changed rectangle and skips identical frames. Revision 0x02 performs no timed or mouse-release full-screen cleanup. The USB command `stock` selects factory whole-frame drive until restart. Ink-boy validated its preset on revision 0x68. Actual speed and contrast depend on the panel and the changed area.
- `status` includes the driver's completed waveform count, bytes in the most recent plane transfer, waveform time and transfer time. Times are in microseconds. These measurements are available on demand. The X4 Pro omits per-refresh USB messages so an unread console cannot block drawing.

The display runs on its own task. Changed guest frames coalesce while the panel is busy. Measure completed refreshes during a continuous MacPaint stroke and inspect the physical screen for contrast and ghosting. The USB framebuffer shows what the guest drew, independent of what the panel displayed.


## Pair a Bluetooth LE keyboard and mouse

Put one peripheral into Bluetooth pairing mode. Tap **Disks → Bluetooth** to search, **Next device** to highlight its name, then **Pair**. **Scan again** starts another search and **Close** returns to the Mac. You can also use the physical buttons. Hold the reader’s **Next Page** button for about 1.2 seconds to open Bluetooth and scan. Tap **Next Page** to highlight the device by name. Tap **Previous Page** to pair. If a six-digit code appears, type it on the keyboard and press Return. Hold **Next Page** to close. Open the panel again to scan for the second device. Previously bonded peripherals reconnect while the panel is closed.

This build supports BLE HID boot keyboards and mice, and HID report-mode keyboards and relative pointers. A keyboard with an integrated trackpad can expose both inputs through a single Bluetooth connection. One keyboard and one mouse can connect simultaneously. The Mac Command key maps to the keyboard’s Windows/Command key. A dongle-only or Bluetooth Classic accessory cannot pair directly to the ESP32-S3. USB diagnostics accept `bt`, `bt-next`, `bt-select` and `bt-status`. The latter reports movement and primary-button press counts.

To fit Bluetooth alongside the entire catalog, this build compresses each disk block with LZMA. The embedded decoder comes from [7-Zip’s public-domain C decoder](https://github.com/ip7z/7zip/tree/d3296e39e1f1f92c7b41c0c3848e65640428d42d/C). The packer verifies every reconstructed disk.
