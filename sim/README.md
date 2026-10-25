# sim

The PC half of the FPGA circuit. `build.py` compiles `rtl/` together with these files. You do not run them one by one.

- `main.cpp` is the program that steps the circuit, draws frames, and talks to the SD-card model.
- `sd_card.h` is that fake SD card. It is not part of the chip.
- `test_*.cpp` and `*_test.sv` are the checks for audio, VGA, mouse, floppy, FAT32, the track cache, and the keyboard. Each one is compiled only when its test is requested.

`./run_gui.sh` uses this folder. The browser page at `http://127.0.0.1:8089/rtl.html` shows the frames `main.cpp` captures, which is the circuit’s screen on this computer. The fast play page uses Mini vMac in `web-emulator/` and does not use this folder.
