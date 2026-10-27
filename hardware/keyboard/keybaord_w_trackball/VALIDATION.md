# Current trackball release validation

The owner confirmed keyboard and trackball operation, including a wireless Periboard keyboard, Macintosh boot, MacPaint and corrected two-drive operation on the custom A100T D3 / C3 FPGA.

The current [fpga/Macintosh.bit](../../../fpga/Macintosh.bit) adds the five-page native help refinement. Only `rtl/board/mac_disk_menu.sv` differs from the hardware-confirmed TwoSlot circuit. Its actual-raster simulation checks all pages, forward/backward navigation, disabled boundaries, input isolation and startup/fullscreen hiding. Board visual/input check passed 2026-10-23: owner confirmed trackball and keyboard on the five-page help build, including `- Boot` disk selection. [Menu evidence](../../../docs/FPGA_MENUS.md).

Routed setup/hold slack is +0.441/+0.036 ns. Zero DRC errors, unsafe/unknown CDC endpoints or unconstrained internal endpoints; eleven DSP pipeline advisories remain. Utilization: 21,294 LUTs, 16,147 registers, 64.5/135 BRAM tiles. Exact reports, source hashes and image checksums are in [fpga/](../../../fpga/README.md).

The U3 image remains byte-identical to the working report forwarder: SHA256 `e57d16dc9b35c693ed47ec7c10f9657480a8c6d14f7a6598f8772c2a4427d87f`. Programmer tests mock USB and check exact target identity, changed connections, image/source integrity and no-device access for `--check`. Real disconnect/reconnect behavior and arbitrary USB device compatibility are not established by those tests.

Packaging and cleanup do not program hardware or alter the microSD. Superseded reports are retained with their matching archived releases.
