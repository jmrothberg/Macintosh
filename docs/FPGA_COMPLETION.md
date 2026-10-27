# FPGA completion contract

## Product

The default machine is a Macintosh 128K with the original 64 KiB ROM. Original System, Finder and applications execute on a 68000. The browser is the fast place to try software and interaction ideas; the RTL simulator is the acceptance environment for the circuit that will be synthesized.

The two hardware targets are the Digilent Nexys A7-100T and the JMR repaired A100T D3 plug card on the C3 carrier. Both use xc7a100tcsg324-1, but require distinct pin constraints, clock input and keyboard interfaces. A bitstream for one must never be loaded on the other.

## Required experience

- Boot automatically through the original Happy Mac and Welcome to Macintosh screens. Browser presentation holds each genuine frame for four seconds so it can be read.
- Show only the Macintosh screen, with the original monochrome pattern, proportions, rounded corners and cursor. Extra menus appear only when the guest menu bar is visible.
- Select a disk without restarting. Keep the boot disk available while using a second drive for software. Respect guest eject and outstanding writes before changing media.
- Populate Disks from disk-image files actually present on storage, rather than a hardcoded list of games. Rediscover added images on refresh/remount; never remove a mounted image while it is being written.
- On FPGA, ordinary Macintosh Save changes the mounted image on microSD. No separate download is required. The FPGA menu needs disk selection, rescan and safe-eject/status; browser-only Downloads and Load disk file do not belong in the FPGA menu.
- A computer copies complete disk-image files onto a normally mounted FAT32 microSD card. Loose applications are not equivalent to Mac disk images: resource forks and the internal Macintosh filesystem must remain intact.
- Preserve existing disk images containing saves when adding software. Never silently replace them from the source library.

## Current implementation

The HTML/JavaScript interface runs Mini vMac compiled to WebAssembly. It supports two drives, live software insertion, guest eject, working disk downloads, and automatic local game discovery. Its disk copies are in browser memory until downloaded. It is a software emulator, not a faster execution of the RTL.

The Verilator simulator runs the actual fx68k/peripheral RTL and serves its raster in the shared browser shell. Its synthesizable Disks menu reads real FAT32 image labels and controls two separately mapped drives. Sector writes persist in the simulated card file; hardware uses the same controller on microSD. Storage and menu component tests pass. MacPaint final-core cold reopen passes with an exact drawing pixel match, and both routed board builds have produced distinct bitstreams. Native game insertion, Finder eject and reinsertion also pass on a disposable repaired card; [acceptance evidence](RTL_DISK_EXCHANGE_ACCEPTANCE.md) records that scope. The owner confirmed physical-board boot, MacPaint, keyboard/trackball, five-page help, `- Boot` disks and disk-list paging on 2026-10-23. The dated acceptance records above remain scoped to the tests they describe. The optional Tk window is a diagnostic frontend.

## Implementation and acceptance order

1. Complete and test the storage contract: enumerate supported images, validate geometry and cluster chains, maintain separate mounted-drive mappings, serialize SD transactions, and reject replacement while dirty/busy. Guest eject must remain ejected until an explicit insertion.
2. Exercise that same controller in Verilator against a FAT32 card image. Add and remove real files between safe remounts; confirm the displayed catalogue follows the directory. Test fragmented files, full media, write errors, duplicate names and reset during I/O.
3. Implement the shared synthesizable menu/input path and display it in the RTL GUI. The GUI must show what hardware will show; a Python-only menu does not establish FPGA feature parity. Match browser interaction and presentation, with the intentional FPGA storage differences above.
4. Perform full RTL MacPaint draw/save/quit/cold-boot/reopen and game selection/eject/reinsert. Compare disk contents and unchanged neighboring sectors. Independently open the saved image in the browser. Repeat using the FAT32 image path.
5. Build distinct Nexys and JMR bitstreams from this accepted source. Require routed setup/hold timing, DRC, constrained clocks, matching source hashes and separate manifests. Generated bits contain the original ROM and remain local.
6. Test each physical board using temporary JTAG and dedicated test media: startup, keyboard modifiers/releases, joystick movement/click, SD discovery, application loading, save and power-cycle/reopen. Only physical evidence can establish board operation.

## Storage boundaries

Keep 400 KiB MFS images initially because both existing emulators already support them. The microSD card itself is not limited to floppy size. Each image is an ordinary file containing a complete Macintosh disk; its icons come from Finder reading that internal filesystem. Larger images can be added only after the guest driver and both backends support them.

The outer FAT32 volume is owned by either the computer or FPGA, never both concurrently. Copy new images with the FPGA stopped/card safely removed, then remount or rescan. A menu rescan cannot make physically removing an active SD card safe. Normal in-image saves do not require creating or resizing FAT32 files.

## Release evidence

Completion requires two board-specific bit files, hashes and build reports, passing RTL application/storage/menu tests, and an explicit list of physical tests still pending. A successful browser test or Vivado build alone must not be described as a working hardware release.
