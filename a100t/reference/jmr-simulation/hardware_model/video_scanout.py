"""Phase-2 VGA scanout: VRAM + font ROM → pixel stream with VGA timing.

Nexys A7-100T has a **12-bit VGA** connector (RGB444), not HDMI/TMDS.
This module produces classic VGA 640×480@60 (25.175 MHz) / 1024×768@60
(65 MHz) progressive timing with parallel RGB888; the FPGA top quantizes
to RGB444 for the resistor-ladder DAC. Constitution VIDEO: dual-port VRAM;
subsystem independent of BASIC timing. Same counters a SystemVerilog
scanout will have (h_count, v_count, frame_count).
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass

from functional_model import memory_map as mm
from functional_model.font_rom import FONT_GLYPH_ROWS, glyph_rows
from functional_model.memory import Memory

# Phosphor green RGB888 (matches gui_jmr palette intent).
RGB_ON = (0x33, 0xFF, 0x33)
RGB_OFF = (0x05, 0x0B, 0x05)
RGB_BORDER = (0x02, 0x05, 0x02)

# Display cell 10×20 (same 1:2 aspect as prior 8×16 VGA scale). 64×16 → 640×320
# field, full width, 80 px letterbox top/bottom on 640×480. Font ROM stays 8×8;
# scanout nearest-neighbor maps into the cell (matches rtl/phys/vga_scanout.sv).
CELL_W = 10
CELL_H = 20
FONT_W = 8
FONT_H = FONT_GLYPH_ROWS  # 8
TEXT_PIXEL_W = mm.TEXT_COLUMNS * CELL_W  # 640
TEXT_PIXEL_H = mm.TEXT_ROWS * CELL_H  # 320


def _font_xy(px: int, py: int) -> tuple[int, int]:
    """Map display-cell pixel → logical 8×8 font / semigraphics coordinate."""
    return (px * FONT_W) // CELL_W, (py * FONT_H) // CELL_H


@dataclass(frozen=True)
class VideoTiming:
    """Standard progressive mode table entry."""

    name: str
    h_visible: int
    h_front: int
    h_sync: int
    h_back: int
    v_visible: int
    v_front: int
    v_sync: int
    v_back: int
    pixel_clock_hz: int
    hsync_active_high: bool = False
    vsync_active_high: bool = False

    @property
    def h_total(self) -> int:
        return self.h_visible + self.h_front + self.h_sync + self.h_back

    @property
    def v_total(self) -> int:
        return self.v_visible + self.v_front + self.v_sync + self.v_back


# Mode 0 — default for Nexys A7 TMDS at 25.175 MHz.
MODE_640x480_60 = VideoTiming(
    name="640x480@60",
    h_visible=640,
    h_front=16,
    h_sync=96,
    h_back=48,
    v_visible=480,
    v_front=10,
    v_sync=2,
    v_back=33,
    pixel_clock_hz=25_175_000,
)

# Mode 1 — selectable higher res (65 MHz pixel clock).
MODE_1024x768_60 = VideoTiming(
    name="1024x768@60",
    h_visible=1024,
    h_front=24,
    h_sync=136,
    h_back=160,
    v_visible=768,
    v_front=3,
    v_sync=6,
    v_back=29,
    pixel_clock_hz=65_000_000,
)

MODES = (MODE_640x480_60, MODE_1024x768_60)


def rgb888_to_rgb444(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """Quantize 8-bit channels to 4-bit (Nexys A7 resistor-ladder VGA)."""
    r, g, b = rgb
    return ((r >> 4) & 0xF, (g >> 4) & 0xF, (b >> 4) & 0xF)


def pack_rgb444(rgb4: tuple[int, int, int]) -> int:
    """Pack one RGB444 pixel into 12 bits in a 16-bit word (0RGB)."""
    r, g, b = rgb4
    return ((r & 0xF) << 8) | ((g & 0xF) << 4) | (b & 0xF)


class VideoScanout:
    """Pixel-clock state machine: tick() advances one pixel; frame() bulk-renders."""

    def __init__(self, memory: Memory, mode: int = 0, video=None) -> None:
        self.memory = memory
        # NEW Phase-1: optional VideoEngine for color plane + palette lookup
        self.video = video
        self.set_mode(mode)
        self.h_count = 0
        self.v_count = 0
        self.frame_count = 0
        self._publish()

    def set_mode(self, mode: int) -> None:
        mode = 0 if mode not in (0, 1) else mode
        self.mode_index = mode
        self.timing = MODES[mode]
        # Centre the text field: 640×320 → origin (0, 80) on 640×480.
        self.origin_x = (self.timing.h_visible - TEXT_PIXEL_W) // 2
        self.origin_y = (self.timing.v_visible - TEXT_PIXEL_H) // 2
        self.memory.write(mm.IO_VIDEO_MODE, mode)

    def tick(self) -> tuple[bool, bool, bool, tuple[int, int, int]]:
        """One pixel clock. Returns (hsync, vsync, de, rgb)."""
        t = self.timing
        h = self.h_count
        v = self.v_count

        h_sync_start = t.h_visible + t.h_front
        h_sync_end = h_sync_start + t.h_sync
        v_sync_start = t.v_visible + t.v_front
        v_sync_end = v_sync_start + t.v_sync

        hsync = h_sync_start <= h < h_sync_end
        vsync = v_sync_start <= v < v_sync_end
        if not t.hsync_active_high:
            hsync = not hsync
        if not t.vsync_active_high:
            vsync = not vsync

        de = h < t.h_visible and v < t.v_visible
        rgb = self._pixel_at(h, v) if de else RGB_OFF

        # Advance counters.
        self.h_count += 1
        if self.h_count >= t.h_total:
            self.h_count = 0
            self.v_count += 1
            if self.v_count >= t.v_total:
                self.v_count = 0
                self.frame_count = (self.frame_count + 1) & 0xFFFF
        self._publish(de=de)
        return hsync, vsync, de, rgb

    def frame(self) -> list[list[tuple[int, int, int]]]:
        """Render the visible framebuffer (h_visible × v_visible) in bulk."""
        rows: list[list[tuple[int, int, int]]] = []
        for y in range(self.timing.v_visible):
            row = [self._pixel_at(x, y) for x in range(self.timing.h_visible)]
            rows.append(row)
        self.frame_count = (self.frame_count + 1) & 0xFFFF
        self._publish(de=False)
        return rows

    def frame_rgb444(self) -> list[list[tuple[int, int, int]]]:
        """Visible frame quantized to RGB444 (what the VGA DAC sees)."""
        return [[rgb888_to_rgb444(px) for px in row] for row in self.frame()]

    def frame_crc(self) -> int:
        """CRC-32 of little-endian RGB444 words for the visible frame.

        Stable exam checksum for Verilator / cocotb against vectors/scanout_checksums.json.
        """
        fb = self.frame()
        buf = bytearray()
        for row in fb:
            for rgb in row:
                word = pack_rgb444(rgb888_to_rgb444(rgb))
                buf.append(word & 0xFF)
                buf.append((word >> 8) & 0xFF)
        return zlib.crc32(buf) & 0xFFFFFFFF

    def _pixel_at(self, x: int, y: int) -> tuple[int, int, int]:
        """Map a visible-area coordinate onto VRAM / font / semigraphics."""
        if (
            x < self.origin_x
            or y < self.origin_y
            or x >= self.origin_x + TEXT_PIXEL_W
            or y >= self.origin_y + TEXT_PIXEL_H
        ):
            return RGB_BORDER

        lx = x - self.origin_x
        ly = y - self.origin_y
        cell_col = lx // CELL_W
        cell_row = ly // CELL_H
        px = lx % CELL_W
        py = ly % CELL_H
        cell = self.memory.read(mm.vram_address(cell_row, cell_col))

        # Cursor blink from frame counter (not wall clock).
        cursor = self.memory.read(mm.IO_CURSOR_LO) | (
            self.memory.read(mm.IO_CURSOR_HI) << 8
        )
        cursor %= mm.VRAM_SIZE
        at_cursor = cell_row * mm.TEXT_COLUMNS + cell_col == cursor
        blink_on = (self.frame_count & 0x20) != 0  # ~2 Hz at 60 fps

        if cell & mm.SEMIGRAPHICS_FLAG:
            lit = self._semigraphics_lit(cell, px, py)
            if lit and self.video is not None:
                # Semigraphics lit block → color plane at 128×48 coordinate
                fx, fy = _font_xy(px, py)
                gx = cell_col * 2 + (0 if fx < FONT_W // 2 else 1)
                if fy < 3:
                    gy = cell_row * 3 + 0
                elif fy < 5:
                    gy = cell_row * 3 + 1
                else:
                    gy = cell_row * 3 + 2
                return self.video.palette_rgb888(self.video.get_color(gx, gy))
            if not lit and self.video is not None:
                return self.video.palette_rgb888(self.video.bg)
        else:
            lit = self._font_lit(cell & 0x7F, px, py)
            if self.video is not None:
                if at_cursor and blink_on:
                    lit = not lit
                return self.video.palette_rgb888(
                    self.video.fg if lit else self.video.bg
                )

        if at_cursor and blink_on:
            lit = not lit
        return RGB_ON if lit else RGB_OFF

    def _font_lit(self, code: int, px: int, py: int) -> bool:
        fx, fy = _font_xy(px, py)
        rows = glyph_rows(self.memory, code)
        if fy >= FONT_GLYPH_ROWS:
            return False
        return bool(rows[fy] & (0x80 >> fx))

    @staticmethod
    def _semigraphics_lit(cell: int, px: int, py: int) -> bool:
        """2×3 blocks; map display px/py into logical 8×8 TRS-80 layout."""
        fx, fy = _font_xy(px, py)
        block_x = 0 if fx < FONT_W // 2 else 1
        if fy < 3:
            block_y = 0
        elif fy < 5:
            block_y = 1
        else:
            block_y = 2
        block_num = block_y * 2 + block_x
        return bool(cell & mm.SEMIGRAPHICS_FLAG and (cell & (1 << block_num)))

    def _publish(self, de: bool = False) -> None:
        t = self.timing
        hblank = self.h_count >= t.h_visible
        vblank = self.v_count >= t.v_visible
        status = 0
        if vblank:
            status |= mm.VIDEO_STATUS_VBLANK
        if hblank:
            status |= mm.VIDEO_STATUS_HBLANK
        if de:
            status |= mm.VIDEO_STATUS_DE
        self.memory.write(mm.IO_VIDEO_STATUS, status)
        self.memory.write(mm.IO_VIDEO_MODE, self.mode_index)
        self.memory.write(mm.IO_VIDEO_SCANLINE_LO, self.v_count & 0xFF)
        self.memory.write(mm.IO_VIDEO_SCANLINE_HI, (self.v_count >> 8) & 0xFF)
        self.memory.write(mm.IO_VIDEO_FRAME_LO, self.frame_count & 0xFF)
        self.memory.write(mm.IO_VIDEO_FRAME_HI, (self.frame_count >> 8) & 0xFF)


def downsample_text(
    framebuffer: list[list[tuple[int, int, int]]],
    origin_x: int,
    origin_y: int,
) -> list[str]:
    """Recover 64×16 ASCII lines from a rendered frame (for equivalence tests).

    Semigraphics cells become '#' when any block is lit, else ' '.  Text cells
    are recovered by matching the font ROM bit pattern (caller must compare
    against VideoEngine separately for exact glyphs).
    """
    # Equivalence helper used by tests — returns per-cell "lit" mask as #/space
    # for graphics and leaves text recovery to the caller via cell sampling.
    lines: list[str] = []
    for row in range(mm.TEXT_ROWS):
        chars: list[str] = []
        for col in range(mm.TEXT_COLUMNS):
            # Sample centre of cell; lit → '#', dark → ' '.
            cx = origin_x + col * CELL_W + CELL_W // 2
            cy = origin_y + row * CELL_H + CELL_H // 2
            r, g, b = framebuffer[cy][cx]
            chars.append("#" if (r, g, b) == RGB_ON else " ")
        lines.append("".join(chars))
    return lines


def cell_pixels_match_vram(
    scanout: VideoScanout,
    framebuffer: list[list[tuple[int, int, int]]],
) -> bool:
    """True when every display-cell pixel matches VRAM+font/semigraphics decode."""
    ox, oy = scanout.origin_x, scanout.origin_y
    for row in range(mm.TEXT_ROWS):
        for col in range(mm.TEXT_COLUMNS):
            for py in range(CELL_H):
                for px in range(CELL_W):
                    x = ox + col * CELL_W + px
                    y = oy + row * CELL_H + py
                    expected = scanout._pixel_at(x, y)
                    if framebuffer[y][x] != expected:
                        return False
    return True
