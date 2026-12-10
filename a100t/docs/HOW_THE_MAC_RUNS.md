# How the Macintosh runs

We used their RTL. We did not rewrite it. `build.py` was written here. It only tells Verilator which of their files to compile. Vivado puts this same circuit in the Artix-7 bitstream.

```text
ARTIX-7 FPGA          Nexys A7-100T .bit    or    JMR A100T .bit

+------------------------------------------------------------------------+
| top_macintosh                                              WRITTEN HERE |
| clocks and pin wiring                                                   |
|                                                                         |
|  +----------------+  +----------------+  +----------------+             |
|  | VGA scanout    |  | Audio PWM      |  | Keyboard       |             |
|  | WRITTEN HERE   |  | WRITTEN HERE   |  | WRITTEN HERE   |             |
|  +----------------+  +----------------+  +----------------+             |
|  +------------------------------------------+                           |
|  | Joystick glue                 WRITTEN HERE|                          |
|  | I2C master + joystick engine             |                           |
|  | JMR BASIC RTL, USED                      |                           |
|  +------------------------------------------+                           |
|                                                                         |
|  +--------------------------------------------------------------------+ |
|  | mac128_top                                      GLUE, WRITTEN HERE | |
|  |                                                                    | |
|  |  +--------------------------------------------------------------+  | |
|  |  | MiSTer Mac Plus RTL          THEIR FILES, COMPILED IN, NOT   |  | |
|  |  |                              REWRITTEN                       |  | |
|  |  | fx68k ALU and microcode                                      |  | |
|  |  | address, video, VIA, SCC, RTC, UART, mouse, floppy GCR       |  | |
|  |  +--------------------------------------------------------------+  | |
|  |  +--------------------------------------------------------------+  | |
|  |  | MiSTer Mac Plus RTL          THEIR FILES, COPIED AND EDITED  |  | |
|  |  | fx68k wrapper, data controller, IWM, floppy, PS/2 key table  |  | |
|  |  +--------------------------------------------------------------+  | |
|  |  +------------------------------+  +---------------------------+  | |
|  |  | SD SPI master                |  | Track cache, FAT32 map    |  | |
|  |  | JMR BASIC RTL, USED          |  | Disks menu, 128K RAM      |  | |
|  |  |                              |  | WRITTEN HERE              |  | |
|  |  +------------------------------+  +---------------------------+  | |
|  |                                                                    | |
|  |  Apple 64K ROM bytes, stored in block RAM. This is not RTL.       | |
|  +--------------------------------------------------------------------+ |
+------------------------------------------------------------------------+
     |            |              |                |              |
   VGA pins    audio pin    UART or PS/2     joystick I2C    SD card
```

The big inner box is the MiSTer Macintosh. Those Verilog and VHDL files are compiled from `source/MacPlus_MiSTer-…/rtl/`. The 68000 microcode is their file. The edited row is still their circuit. The copies in `rtl/` were changed so a 128K board would build.

The glue is the only Macintosh circuit written here. `mac128_top` connects their chips to RAM, to the ROM bytes, and to the SD path. The track cache, FAT32 map, and Disks menu are that glue. VGA, audio, keyboard, joystick glue, and the two board tops are the shell around it.

The SD SPI master, the joystick engine, and the I2C master are JMR BASIC RTL, used the same way. The pin map comes from that board.

The PC simulator is this diagram run by Verilator, plus a window. The `.bit` is this diagram placed on the Artix-7.

The 25 MHz pin on the custom board is the oscillator. An MMCM multiplies it by 26, which makes a 650 MHz internal clock, then divides by 20 to make the 32.5 MHz core clock and by 13 to make the 50 MHz VGA pixel clock. The Nexys 100 MHz oscillator is multiplied by 6.5 into that same 650 MHz clock and divided the same way, so both boards run the Macintosh at the same speed.

The 68000 is enabled once every four core clocks, so it runs at 8.125 MHz. Those four clocks are the memory schedule: video, CPU, and sound take turns on one RAM. The original Macintosh 128K CPU is 7.8336 MHz. Screen → 512 x 342 holds each VGA pixel for two 50 MHz clocks, which is the 640×480, 800×525 frame at 59.52 Hz. Screen → 1024 x 600 uses every 50 MHz clock: 1024×600 in a 1344×625 frame, about 59.5 Hz. Doubling only the 68000 enable would take the video's memory turns. Doubling the 32.5 MHz core would double the CPU, the video, the sound, and the floppy timing together, and this route has 0.296 ns of setup slack, which does not fit a 65 MHz period.

| Clock | JMR A100T | Nexys A7 |
| --- | ---: | ---: |
| Board oscillator | 25 MHz | 100 MHz |
| Core clock | 32.5 MHz | 32.5 MHz |
| 68000 | 8.125 MHz | 8.125 MHz |
| VGA pixel clock | 50 MHz | 50 MHz |

Both bitstreams use the same part, `xc7a100tcsg324-1`. These counts are from the routed Vivado 2026.1 reports for that image, dated 23 October 2026. Every flip-flop count is flip-flops. Both designs use no latches. Block RAM is 64 RAMB36 tiles plus one RAMB18, which Vivado reports as 64.5 tiles.

| Resource | Available | JMR A100T | Nexys A7 |
| --- | ---: | ---: | ---: |
| Slice LUTs | 63,400 | 21,046 (33.20%) | 19,288 (30.42%) |
| LUT as logic | 63,400 | 18,990 (29.95%) | 17,294 (27.28%) |
| LUT as distributed RAM | 19,000 | 2,056 (10.82%) | 1,994 (10.49%) |
| Flip-flops | 126,800 | 16,200 (12.78%) | 15,410 (12.15%) |
| Slices | 15,850 | 8,090 (51.04%) | 7,552 (47.65%) |
| Block RAM tiles | 135 | 64.5 (47.78%) | 64.5 (47.78%) |
| DSP slices | 240 | 5 (2.08%) | 5 (2.08%) |
| Bonded I/O pins | 210 | 39 (18.57%) | 30 (14.29%) |
| Global clock buffers | 32 | 3 (9.38%) | 3 (9.38%) |
| MMCM | 6 | 1 (16.67%) | 1 (16.67%) |
| F7 muxes | 31,700 | 1,976 (6.23%) | 1,860 (5.87%) |
| F8 muxes | 15,850 | 628 (3.96%) | 602 (3.80%) |

The reports are [JMR utilization](evidence/jmr-utilization-route.rpt) and [Nexys utilization](evidence/nexys-utilization-route.rpt). A later source change needs a new route before these percentages still apply.

## The HTML and JavaScript page

We used their C. We did not rewrite it as JavaScript, and we did not compile the FPGA RTL into the page. `web-emulator/build.sh` was written here. It only tells Emscripten which of their C files to compile. The page that opens in the browser is this box.

```text
BROWSER PAGE          index.html    or    512.html

+------------------------------------------------------------------------+
| index.html, app.js, launch.js                              WRITTEN HERE |
| Disks menu, Downloads, help, display scale, touch keyboard              |
|                                                                         |
|  +--------------------------------------------------------------------+ |
|  | Mini vMac                                       THEIR C, NOT OURS  | |
|  |                                                                    | |
|  |  +--------------------------------------------------------------+  | |
|  |  | Paul C. Pratt C            THEIR FILES, COMPILED IN, NOT     |  | |
|  |  |                            REWRITTEN                         |  | |
|  |  | MINEM68K software 68000                                      |  | |
|  |  | video, VIA, floppy, SCC, RTC, sound, keyboard, mouse         |  | |
|  |  +--------------------------------------------------------------+  | |
|  |  +--------------------------------------------------------------+  | |
|  |  | yksoft1 SDL2 port          THEIR C, COPIED AND EDITED        |  | |
|  |  | OSGLUSD2.c, PROGMAIN.c                                       |  | |
|  |  +--------------------------------------------------------------+  | |
|  |  +------------------------------+  +---------------------------+  | |
|  |  | SDL2                         |  | Emscripten                |  | |
|  |  | THEIR LIBRARY, USED          |  | THEIR COMPILER, USED      |  | |
|  |  |                              |  | mac128.js is generated    |  | |
|  |  +------------------------------+  +---------------------------+  | |
|  |                                                                    | |
|  |  Apple 64K ROM bytes, loaded into Mini vMac. This is not JS.      | |
|  +--------------------------------------------------------------------+ |
+------------------------------------------------------------------------+
     |            |              |                |              |
   mouse       keyboard        canvas          Disks menu     Downloads
```

The big inner box is Mini vMac. `MINEM68K.c` and the chip files are Paul C. Pratt’s C, compiled from `web-emulator/vendor/src/`. Emscripten turns that C into `mac128.wasm`. `mac128.js` is the compiler’s glue. It is not a translation of fx68k.

The edited row is still their port. yksoft1’s SDL2 files were changed for browser disk insertion and the startup hold. The 68000 interpreter was not rewritten.

The glue is the page around that program. `index.html`, `app.js`, and `launch.js` draw the Disks and Downloads menus, the help window, and the scaled screen. The same Apple ROM bytes and the same disk images are loaded into Mini vMac. Chicago and the arrow cursor are Apple artwork, drawn by that page.
