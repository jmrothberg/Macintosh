# Validation

The owner confirms physical keyboard/trackball operation, including a wireless Periboard keyboard, Macintosh boot and MacPaint. The original packaged Artix image failed external-slot mounting and recovery; see [two-drive corrections](../../../docs/TWO_DRIVE_FIX.md) for the corrected build and its separate acceptance scope. On 2026-10-23 the owner reported that the corrected build works on the custom FPGA. This agent has not opened a programmer or flashed hardware.

- U3 passthrough: all 256 UART byte values, idle, break and partial-frame waveform preservation.
- Combined decoder: keyboard make/break interleaved with relative-mouse reports, signed X/Y and wheel, button hold/release, embedded header bytes, status frames, partial-frame timeout and recovery, absolute-report rejection and reset.
- End-to-end input: serial reports pass through the actual U3 module and decoder into the project's upstream `ps2_mouse` module. Checks verify signed quadrature direction and held/released Macintosh button output. This is circuit simulation, not USB enumeration.
- Original keyboard suite against the combined decoder: chords, modifier ordering, both Shift keys, duplicate reports, held keys, FIFO backpressure, rollover, UART framing, timeouts and overflow release recovery.
- Programmer wrapper: distinct image selection, no device access for `--check`, rejection of changed candidate sources and corrupted recovery images. Four tests pass.
- Project Python/unit tests: 29 pass, including native menu component checks.
- Original-file hash verification: 20 files unchanged, including working BASIC sources/bitstream/programmer and both existing packaged Macintosh Artix images. Recovery files match the originals.

The U3 bitstream builds and packs successfully. Its SHA256 is `e57d16dc9b35c693ed47ec7c10f9657480a8c6d14f7a6598f8772c2a4427d87f`, identical to the earlier Macintosh raw-report forwarding image. This is an asynchronous passthrough, so the U3 timing report has no clocked interior paths; nextpnr reports 1.21 ns pin-to-pin routing. Main-FPGA UART synchronization is in the new decoder.

Reproduce the digital and U3 tests with `./build.sh`, then:

```bash
python3 -m unittest discover -s . -p test_program_keyboard.py -v
python3 program_keyboard.py --firmware trackball --check
python3 program_keyboard.py --firmware recovery --check
```

Logs, U3 manifest and generated files are under `build/`. The Artix build has its own timestamped run, source/ROM manifest and implementation reports. Physical testing must verify the intended keyboard/trackball combination, input while dragging, releases and disconnect/reconnect behavior. Existing software-emulator acceptance is not a test of this hardware input path.

## Complete custom-board Artix image

`build/Macintosh-JMR-A100T-D3-Trackball.bit` is built and source/ROM-verified. SHA256: `6a6509491a4060d5e5f6e14a2c2281f571acce80d9d95d57211a8e6ed605ed0d`.

Routed setup/hold slack: +0.243/+0.026 ns. Zero DRC errors, zero unsafe/unknown CDC endpoints and zero unconstrained internal endpoints. Eleven DSP pipeline advisories remain. Utilization: 20,703 LUTs, 15,955 registers and 64.5/135 block RAM tiles. Asynchronous/constant board I/O exceptions retain the existing board constraints and require physical acceptance. These reports establish implementation checks, not operation of a real trackball or a physical board.

`build/artix-manifest.json` records exact source/ROM hashes. `build/artix-*.rpt` contains the full routed reports; [validation.json](validation.json) records the summary and checksums. The two prior packaged board images remain unchanged.

## Native help menu update

The Menus variant changes only `rtl/board/mac_disk_menu.sv` relative to the hardware-confirmed TwoSlot source manifest. Its five-page instructions/credits window is a custom overlay styled after the browser version; it does not use the guest Macintosh Window Manager. `python3 tests/test_native_menu.py` verifies all five pages, forward/backward round trips and boundaries, exact text widths, single-page disk-list navigation hiding and the existing native input/rendering checks. Actual raster screenshots and behavior are documented in [FPGA menus](../../../docs/FPGA_MENUS.md). The owner's TwoSlot hardware confirmation does not constitute a hardware test of this new menu layout.

Current packaged images and reports are in [fpga/](../../../fpga/README.md). Superseded images and their original reports are in [archive/](../../../archive/README.md).
