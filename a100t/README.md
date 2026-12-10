# Macintosh on the A100T FPGA

The Artix-7 A100T card and C3 motherboard run the Macintosh circuit with VGA, a keyboard, a trackball and two emulated floppy drives. For 512 KB RAM and automatic disk return, use [Macintosh-512k-4.bit](fpga/Macintosh-512k-4.bit). The last 512K image confirmed on a physical board is [Macintosh-512k-3.bit](fpga/Macintosh-512k-3.bit). The 128 KB configuration uses [Macintosh.bit](fpga/Macintosh.bit).

1. Prepare the [shared microSD](docs/MICROSD.md). The FPGA boots `BOOT.DSK`.
2. On a new motherboard, program the U3 keyboard controller first. Load the A100T bitstream over JTAG. [Cable diagrams and commands](GUIDE.md#initial-setup)
3. Use **Disks** in Finder to mount games. A **- Boot** entry restarts from that disk. Save and close documents before powering off and moving the card.

**Two-disk games.** Choose the game’s **- Boot** entry on the prepared card. The 512K disk-return image restores either ejected disk to its original drive after pending writes finish. RTL simulation verified the returned volume names for Dark Castle, Déjà Vu, Shadowgate and Uninvited. A physical-board playthrough is pending. To leave a game when its menu bar is visible, choose **Disks → Restart with Write & Paint**.

## Files and tools

- [fpga/](fpga/README.md) contains released bitstreams, checksums and timing reports. [archive/](archive/) holds earlier releases.
- [hardware/](hardware/) contains keyboard firmware, programming tools and the separate A200T board project. [board-reference/](board-reference/pcb/README.md) holds PCB designs and manufacturing packages. The released Macintosh bitstreams target the A100T.
- [rtl/](rtl/) implements the circuit. [constraints/](constraints/) defines the FPGA pins and timing. [source/](source/README.md) and [reference/](reference/) preserve upstream sources and simulation references.
- [sim/](sim/README.md) contains the Verilator harness and testbenches. `build.py` builds the simulator. `run_gui.sh` and `GUI.py` launch it. `build/` holds local outputs.
- [scripts/](scripts/README.md) contains build, packaging and card tools. [tests/](tests/) checks the machine and media. [docs/](docs/README.md), [the architecture](system_architecture.md) and [the engineering guide](GUIDE.md) cover implementation, validation and rebuilding.
- The disk, ROM and catalog paths in this directory link to the shared library. Local tool caches, Vivado logs, timing notes and `outputs/` contain development or manufacturing-review artifacts.

Run platform build commands from this directory. The repository-root `run_gui.sh` also starts the circuit simulator.
