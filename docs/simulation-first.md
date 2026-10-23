# Simulation and acceptance workflow

The browser emulator is the fast place to try Macintosh programs and interface ideas. The Verilator simulator executes the hardware circuit intended for the board. Both use the original 128K ROM and 400K MFS images, but they are independent implementations.

Develop and exercise the storage/menu behavior in RTL before releasing board bitstreams. The default circuit GUI shares the browser shell while rendering actual RTL pixels, including the native Disks menu. Physical inputs replace host input only at the board adapters.

1. Run component tests for SD reads/writes, FAT32 discovery, two-drive isolation, keyboard, joystick, video and native menus.
2. Run the whole circuit through original startup, Finder, live disk selection and application use.
3. Save a drawing, quit, cold-boot the same card, and reopen it. Compare saved images independently in Mini vMac.
4. Route both board targets and check source hashes, timing and DRC before producing their distinct bitstreams.
5. Use temporary JTAG and dedicated media for physical acceptance; preserve BASIC recovery firmware.

No automated test is described as weeks of interactive use. No software-emulator test establishes RTL or physical-board acceptance. Current results and remaining gates are in [FPGA readiness](FPGA_READINESS.md) and [completion contract](FPGA_COMPLETION.md).

The reused BASIC simulator patterns and source attribution are recorded in [code origins](CODE_ORIGINS.md). The BASIC and drone projects are not modified by this project.
