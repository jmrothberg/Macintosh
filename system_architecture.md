# Macintosh system architecture

The FPGA target is an original **128 KiB Macintosh with a 64 KiB ROM**, on either the Nexys A7-100T or the owner's repaired XC7A100T-1CSG324C D3 plug card and C3 carrier. It runs original 68000 instructions from ROM and disk. Finder and applications are original software, not replacement Python windows.

![Board integration](docs/diagrams/board-integration.svg)

## Two execution paths

The RTL path uses fx68k and the adapted MiSTer/Plus Too peripheral logic. `GUI.py` launches the shared HTML shell with `scripts/serve_rtl.py`; the server displays genuine simulated video and supplies keyboard/mouse events to a persistent Verilator subprocess. The native Disks overlay is inside the RTL raster, before both simulator capture and hardware VGA. The same core is instantiated by `rtl/board/top_macintosh_a100t.sv` and `rtl/board/top_macintosh_nexys.sv` for the two physical targets. GHDL translates the VIA for simulation; Vivado reads its VHDL directly for hardware.

The [fast browser path](web-emulator/README.md) uses Mini vMac's software 68000, compiled to WebAssembly, with an HTML/JavaScript interface. The browser and FPGA can use the same original ROM and raw 400K disk formats. Browser success tests software compatibility and the UI workflow; it does not prove RTL correctness. Optional browser 512K mode does not change FPGA RAM capacity.

## CPU, memory and peripherals

- **fx68k CPU:** original 68000 execution, reset vectors, interrupts and byte-lane accesses.
- **Memory:** 128 KiB RAM shared by guest code, display and sound; original reset ROM overlay and 64 KiB ROM. Separate synchronous RAM/ROM outputs preserve one-cycle memory latency while permitting Xilinx BRAM inference.
- **VIA/SCC/RTC:** original register and interrupt behavior used by ROM/System. External serial/AppleTalk connectivity is outside initial bring-up. The original 128K has no ADB or SCSI.
- **Disk:** original IWM/floppy/GCR logic consumes a small SD-backed track cache. Guests see a floppy, not FAT32. The FPGA does not need a full floppy image in BRAM.
- **Video:** the original 512×342 raster is captured into a 21,888-byte monochrome framebuffer, then scanned at 640×480 VGA. One buffer permits tearing; no claim of exact original monitor timing is made.
- **Audio:** original sound sample feeds a pulse-density output on AUD_PWM with amplifier control AUD_SD. Digital polarity/density tests pass; analogue sound is untested.

The carrier's 25 MHz input feeds an MMCM with a 650 MHz VCO, divided to 32.5 MHz core and 25 MHz pixel clocks. BUFGs distribute the clocks. Reset asserts on external reset or lost lock and releases through per-domain synchronizers, followed by synchronous memory-facing reset. The two clocks are related and constrained; asynchronous peripheral inputs use dedicated synchronizers.

## Memory budget and fit

Main RAM 128 KiB, ROM 64 KiB, VGA capture 21.375 KiB, track cache 8 KiB, sector staging 512 bytes, FAT32 map/validation metadata for two drives, plus CPU microcode and queues. Logical byte totals do not predict BRAM packing exactly. Timestamped per-board manifests and reports under `build/fpga*/runs/` give actual utilization and routed timing for their source hashes. The device provides 135 RAMB36 blocks; implementation has ample headroom for this 128K configuration.

A whole 400K floppy plus RAM and ROM would exceed the conventional block-RAM budget. Streaming sectors from microSD avoids that problem. SD is storage, not a substitute for CPU RAM.

## Keyboard and joystick

USB keyboard → CH9350L host → MachXO2 U3 raw report forwarder → 115200 8N1 UART → FPGA report FIFO/state comparison → acknowledged Mac keyboard protocol → VIA. Alt maps to Command, Windows/Meta to Option. The default BASIC bridge loses releases by converting reports to ASCII, so the same checked programmer is reused with a separately built Mac forwarding image. Restoring BASIC also restores its U3 image. [Setup instructions](docs/KEYBOARD_AND_BOARDS.md).

The existing J8 NULLLAB I2C joystick supplies pointer velocity and button-A left click through the reused BASIC engine. Neutral stops motion; a dead zone reduces drift; stale transactions release state and restart the reader. [Joystick instructions and test limits](docs/JOYSTICK.md). A native PS/2 host exists and is component-tested but is not selected in this board top. PC simulations use the computer mouse.

## Disk, Finder and software transfer

On the board, the SPI master initializes the card; the FAT32 mapper locates root `BOOT.DSK` and maps its 800 sectors, including fragmented files. Cache reads feed GCR data to the guest. Checksum-validated decoded writes commit through SD CMD24 and update the cached sector. The outer FAT32 file stays fixed-size; the Macintosh filesystem inside it manages files and icons. Inserting another disk preserves the live cached track. New saves preempt the read-only FAT mapping walk at an SD transaction boundary; insertion retries after the sector commit. The target drive must be ejected and stopped, but the unrelated motor may keep running.

Finder comes from disk because the original ROM contains startup and Toolbox/OS routines, not the complete desktop application and all System resources. Boot loads System/Finder into RAM; launching MacPaint loads its code from the same disk. Embedding ROM in the FPGA bitstream does not remove the need for the boot disk.

Use `scripts/copy_disks.py` to add installed raw 409600-byte MFS images to an MBR/FAT32 card root, preserving existing saves, then safely eject. Loose PC application files are not imported automatically. Resource forks and System/Finder must already be intact inside the image. [Detailed workflow](docs/MICROSD.md).

The RTL GUI uses a persistent writable FAT32 card file under `disks/working/`. The browser uses private in-memory disks and requires Downloads after saving/quitting. Both support two drive mappings; RTL selection uses the synthesizable menu and actual FAT32 catalogue, with MacPaint cold-reopen and native Finder disk-exchange evidence recorded in the acceptance guides. Power-loss recovery is not implemented. The required shared experience and acceptance order are specified in [FPGA completion contract](docs/FPGA_COMPLETION.md).

## Build and acceptance

`scripts/build_fpga.py --bitstream` targets xc7a100tcsg324-1, stages source/microcode/ROM, synthesizes, routes, checks timing/DRC and writes a local experimental image plus hashes. It never accesses hardware. The packaged images containing ROM are stored in this private repository under `build/bitstreams/`.

Physical bring-up is still pending. Preserve BASIC recovery, use temporary JTAG and dedicated test media first, and validate video, real keyboard packets, joystick click/hold, SD reads/writes and audio before persistent flash. RTL MacPaint save and final-core cold reopen pass with an exact drawing pixel match; the saved image also opens in the browser. See [application evidence](docs/RTL_MACPAINT_ACCEPTANCE.md). Native game insertion, Finder eject and reinsertion pass on a disposable repaired card; see [disk-exchange evidence](docs/RTL_DISK_EXCHANGE_ACCEPTANCE.md). See [readiness](docs/FPGA_READINESS.md), [issues](docs/ISSUES.md) and [code origins](docs/CODE_ORIGINS.md).

## Target storage and interface

```mermaid
flowchart LR
  Library[400K Macintosh disk images] --> Browser[HTML / JavaScript / Mini vMac WASM]
  Library --> Copy[Normal file-copy script]
  Copy --> Card[FAT32 microSD]
  Card --> Catalogue[RTL directory discovery and two drive mappings]
  Catalogue --> Cache[SD sector and track cache]
  Catalogue --> Menu[Actual disk labels in native Disks menu]
  Menu -->|Insert into empty drive| Catalogue
  Cache --> Mac[68000 / ROM / RAM / Macintosh peripherals]
  Mac --> Video[Native Mac display plus shared RTL Disks menu]
  Mac --> Save[Guest Save]
  Save -->|Priority over new disk mapping| Cache
  Cache --> Card
```

The same RTL storage and menu logic must run in the PC simulator before the two board builds. The Nexys target uses its 100 MHz oscillator, on-board USB-to-PS/2 keyboard bridge and VGA/microSD ports. The custom target uses its 25 MHz carrier clock and CH9350L/U3 UART keyboard bridge. Both use the joystick as initial mouse input. The browser Downloads menu exports in-memory images; the FPGA persists saves directly to SD and therefore does not need that menu.
