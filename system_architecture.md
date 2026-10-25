# Macintosh system architecture

The FPGA target is an original **128 KiB Macintosh with a 64 KiB ROM**, on the owner's repaired XC7A100T-1CSG324C D3 plug card and C3 carrier with keyboard and trackball. It runs original 68000 instructions from ROM and disk. Finder and applications are original software, not replacement Python windows.

![Board integration](docs/diagrams/board-integration.svg)

## Two execution paths

The RTL path uses fx68k and the adapted MiSTer/Plus Too peripheral logic. `GUI.py` launches the shared HTML shell with `scripts/serve_rtl.py`; the server displays genuine simulated video and supplies keyboard/mouse events to a persistent Verilator subprocess. The native Disks overlay is inside the RTL raster, before both simulator capture and hardware VGA. The current custom-board core is instantiated by `hardware/keyboard/keybaord_w_trackball/top_macintosh_a100t.sv`. Alternate board wrappers remain development sources; their older releases are archived. GHDL translates the VIA for simulation; Vivado reads its VHDL directly for hardware.

The [fast browser path](web-emulator/README.md) uses Mini vMac's software 68000, compiled to WebAssembly, with an HTML/JavaScript interface. The browser and FPGA can use the same original ROM and raw 400K disk formats. Browser success tests software compatibility and the UI workflow; it does not prove RTL correctness. The browser defaults to 512K RAM. That does not change FPGA RAM capacity.

## CPU, memory and peripherals

- **fx68k CPU:** original 68000 execution, reset vectors, interrupts and byte-lane accesses.
- **Memory:** 128 KiB RAM shared by guest code, display and sound; original reset ROM overlay and 64 KiB ROM. Separate synchronous RAM/ROM outputs preserve one-cycle memory latency while permitting Xilinx BRAM inference.
- **VIA/SCC/RTC:** original register and interrupt behavior used by ROM/System. External serial/AppleTalk connectivity is outside initial bring-up. The original 128K has no ADB or SCSI.
- **Disk:** original IWM/floppy/GCR logic consumes a small SD-backed track cache. Guests see a floppy, not FAT32. The FPGA does not need a full floppy image in BRAM.
- **Video:** the original 512×342 raster is captured into a 21,888-byte monochrome framebuffer. Screen → 512 x 342 scans it centered in 640×480. Screen → 1024 x 600 draws each column as two pixels and shares the 342 rows across 600 lines. One buffer permits tearing; no claim of exact original monitor timing is made.
- **Audio:** original sound sample feeds a pulse-density output on AUD_PWM with amplifier control AUD_SD. Digital polarity/density tests pass; analogue sound is untested.

The carrier's 25 MHz input feeds an MMCM with a 650 MHz VCO, divided to 32.5 MHz core and 50 MHz pixel clocks. The 640×480 picture advances every other pixel clock. BUFGs distribute the clocks. Reset asserts on external reset or lost lock and releases through per-domain synchronizers, followed by synchronous memory-facing reset. The two clocks are related and constrained; asynchronous peripheral inputs use dedicated synchronizers.

## Memory budget and fit

Main RAM 128 KiB, ROM 64 KiB, VGA capture 21.375 KiB, track cache 8 KiB, sector staging 512 bytes, FAT32 map/validation metadata for two drives, plus CPU microcode and queues. Logical byte totals do not predict BRAM packing exactly. The current source manifest and routed reports in `fpga/` give actual utilization and timing for the released image. The device provides 135 RAMB36 blocks; implementation has ample headroom for this 128K configuration.

A whole 400K floppy plus RAM and ROM would exceed the conventional block-RAM budget. Streaming sectors from microSD avoids that problem. SD is storage, not a substitute for CPU RAM.

## Keyboard and trackball

USB keyboard and trackball → CH9350L host → MachXO2 U3 raw report forwarder → 115200 8N1 UART → `mac_keyboard_trackball.sv`. The decoder supplies acknowledged Macintosh key events and relative pointer/button input. Alt maps to Command and Windows/Meta to Option. The current Artix wrapper selects this input path; PC simulation uses the computer keyboard/mouse. [Setup instructions](docs/KEYBOARD_AND_BOARDS.md).

The owner confirmed this path with the trackball and a wireless Periboard keyboard. Current programming images are in `fpga/`; BASIC ASCII firmware and earlier joystick images are in `archive/`.

## Disk, Finder and software transfer

On the board, the SPI master initializes the card; the FAT32 mapper locates root `BOOT.DSK` and maps its 800 sectors, including fragmented files. Cache reads feed GCR data to the guest. Checksum-validated decoded writes commit through SD CMD24 and update the cached sector. The outer FAT32 file stays fixed-size; the Macintosh filesystem inside it manages files and icons. Inserting another disk preserves the live cached track. New saves preempt the read-only FAT mapping walk at an SD transaction boundary; insertion retries after the sector commit. The target drive must be ejected and stopped, but the unrelated motor may keep running.

Finder comes from disk because the original ROM contains startup and Toolbox/OS routines, not the complete desktop application and all System resources. Boot loads System/Finder into RAM; launching MacPaint loads its code from the same disk. Embedding ROM in the FPGA bitstream does not remove the need for the boot disk.

Use `scripts/copy_disks.py` to add installed raw 409600-byte MFS images to an MBR/FAT32 card root, preserving existing saves, then safely eject. Loose PC application files are not imported automatically. Resource forks and System/Finder must already be intact inside the image. [Detailed workflow](docs/MICROSD.md).

The RTL GUI uses a persistent writable FAT32 card file, `disks/write-paint-missile.card.img`. The browser uses private in-memory disks and requires Downloads after saving/quitting. Both support two drive mappings; RTL selection uses the synthesizable menu and actual FAT32 catalogue, with MacPaint cold-reopen and native Finder disk-exchange evidence recorded in the acceptance guides. Power-loss recovery is not implemented. The required shared experience and acceptance order are specified in [FPGA completion contract](docs/FPGA_COMPLETION.md).

## Serial printer interface

The shared SCC has two asynchronous transmit holding registers, UART serializers and buffer-empty interrupts. Both virtual serial ports advertise ready and consume output, allowing original synchronous print writes to finish. This is a virtual sink, not a connected ImageWriter: it does not produce paper, PDFs or files on SD. Mouse DCD interrupts remain separate. The source change is under full-application acceptance before release; see [printing validation](docs/PRINTING.md).

## Build and acceptance

`hardware/keyboard/keybaord_w_trackball/build_fpga.py --bitstream` builds the current custom-board circuit for xc7a100tcsg324-1. Packaging validates source/ROM/image hashes and publishes `fpga/`, preserving the previous release in `archive/`. No build or package command accesses hardware.

The owner confirmed boot, MacPaint, keyboard/trackball and the two-drive correction on the custom FPGA. The latest menu-only refinement passes native raster tests and routed implementation checks; its appearance awaits a board check. See [current readiness](docs/FPGA_READINESS.md), [menu evidence](docs/FPGA_MENUS.md) and [code origins](docs/CODE_ORIGINS.md).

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

The same storage and native menu logic runs in the PC circuit simulator and custom-board FPGA. The browser Downloads menu exports in-memory images; the FPGA persists saves directly to SD and does not need that menu. Nexys remains a separate development target with different clock, input and pin assignments; its archived images are not current custom-board releases.
