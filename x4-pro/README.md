# Macintosh on the Xteink X4 Pro

The reader emulates a Macintosh with **512 KB RAM and a 64 KB ROM** and runs on battery or USB-C. It boots Write & Paint into Finder. The ROM filename includes “128K” because it identifies the original Macintosh model. Games for the 512K machine are in the [shared disk library](../disks/README.md).

**Display performance.** On the tested X4 Pro (UC8279 revision 0x02), the fixed waveform works for Finder and MacPaint at roughly 6–7 FPS during steady pointer movement. We measured 6 FPS over four seconds. Larger updates can take longer. Faster settings left shadows or made the moving arrow hard to see.

- **Launch a program.** Tap **Disks**, select a disk, then open the application in Finder. A **- Boot** entry starts the Mac from its own disk. For Fokker, select **Fokker Triplane - Boot**, then double-tap **Fokker Triplane Simulator** in Finder. The reader leaves drive 2 empty for startup.
- **Play a two-disk game.** Select the game’s **- Boot** entry. The reader supplies disk 2 and brings disk 1 back when needed, including after a death in Dark Castle. If a prompt persists, open **Disks**, leave **Boot: Auto**, and tap the requested disk to continue the current game.
- **Use the reader.** Finder’s **Screen** menu selects native or full-screen display. Tap **Disks → Keyboard** to type on the screen and **Done** to dismiss it. Tap **Light: Off** in the same menu to turn on the frontlight, then **Light: On** to turn it off. **Disks → Bluetooth** searches for a Bluetooth LE keyboard or mouse. Tap **Next device** to choose it and **Pair** to connect. For a paired device, wake it and leave the pairing menu closed. The reader retries about every 20 seconds. [Controls and pairing](GUIDE.md#pair-a-bluetooth-le-keyboard-and-mouse)
- **Leave a stuck game.** Hold **Previous Page** for 1½ seconds to restart in Finder. A short press opens or pages through **Disks**. Restarting loses unsaved game progress.
- **Save and power down.** Save and close your document in the Mac app. Hold **Power** for about 1½ seconds until **Macintosh is asleep** appears. Press **Power** to return to Finder.

## Copy disks over USB-C

From the repository root, run `python3 x4-pro/copy_disks.py` for the file picker or add `--library` to copy missing catalog disks. Save and close your document before connecting. The reader and A100T share the same 400 KB images and saves on an MBR-partitioned FAT32 card. [USB setup and card layout](GUIDE.md#copy-disks-over-usb-c)

## Firmware and files

- `platformio.ini` and `partitions.csv` define the ESP32-S3 build and flash layout. [Build instructions and installation notes](GUIDE.md#build)
- `core.py` builds the shared Mini vMac core with its 512K configuration. `pack_library.py` packs and verifies the built-in disks. `copy_disks.py` sends additional disks to microSD.
- [src/](src/) contains the emulator integration, display, disk menu, microSD storage, clock, Bluetooth input and LZMA decoder. [validation/](validation/) contains screen captures and refresh measurements.
- The [game boot tests](tests/test_fokker.py) check the Fokker cockpit, the four paired games, and recovery to Finder using the reader core on a computer. Local builds use `.deps/` for the pinned reader SDK and `.pio/` for generated media and firmware.
