#!/usr/bin/env python3
"""Graphical host front end for the JMR BASIC Computer.

Two windows, standard library only (Tkinter):

1. THE SCREEN -- a TRS-80 style green phosphor display.  It draws Video RAM
   directly: text cells as green characters, semigraphics cells as the six
   2x3 blocks, so no terminal font is needed and the picture is exact.
   The keyboard feeds the UART, exactly like `run_jmr.py`.

2. THE ARCHITECTURE MONITOR -- the architecture diagram, live.  Every block
   (Console, Tokenizer, PCU, Dispatch, Microcode, the Engines, the Memory
   regions) lights up as it works, and the registers are shown in real time.

Like run_jmr.py this program is the *host*, not the computer.  It never
modifies the functional model; activity is observed by wrapping the model's
methods from the outside (see Monitor).

    python3 gui_jmr.py
 
    python3 gui_jmr.py --script tests/programs/starfield.bas --run
    python3 gui_jmr.py --phase2                    # HDMI scanout + USB HID
    python3 gui_jmr.py --sd-image other.img        # alternate persistent card

Host EDITOR: F11 or type EDITOR at READY → LOAD "EDITOR" / RUN on the machine
(storage/EDITOR.bas). Standalone host tool: python3 editor.py (optional).
"""

from __future__ import annotations

import atexit
import argparse
import re
import sys
import time
from collections import deque
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from runtime.gui_help import shortcut_text, KEY_DETAILS

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Default microSD image: survives SAVE.DAT across GUI restarts.
DEFAULT_SD_IMAGE = Path(__file__).resolve().parent / "card.img"

from functional_model import Machine  # noqa: E402
from functional_model import memory_map as mm  # noqa: E402
from functional_model.errors import numeric_to_code  # noqa: E402
from functional_model.microcode import MicroOp, token_name  # noqa: E402
from functional_model.sequencer import Status  # noqa: E402
from functional_model.tokenizer import detokenize  # noqa: E402

# -- how much BASIC runs between two frames (responsiveness, never results) --
SLICE = 300
TICKS_PER_FRAME = 4
FRAME_MS = 16
# UART tethers: Nexys BOARD vs Tang MCU USB-C. Do not mix the two.
TETHER_RUNTIMES = ("BOARD", "TANG-BOARD")

# Monitor heat fades over this many machine cycles (not wall-clock seconds).
FADE_CYCLES = 50_000
# Optional slow-motion: wall ms wait so ~SLOWMO_CYCLES_PER_SEC of machine work = 1 s.
SLOWMO_CYCLES_PER_SEC = 100_000  # 100 kHz equivalent when slow-mo is on
# NEW: F8 = slow mode. Run ONE whole BASIC statement, hold the core, and
# replay that statement on the monitor (S1→S3 once, then each µop as S4,
# S5 on END) — lights match the FPGA PCU / µSEQ path, both runtimes.
STORY_UOP_MS = 100       # dwell per narrated µop with no data hops
# NEW: fly dots for every µop that has a real datapath (was 2 — hid GFX_SET
# after the two EVALs of SET x,y and lied about what the FPGA did).
STORY_MAX_DATA_UOPS = 48

# -- TRS-80 phosphor palette -------------------------------------------------
PHOSPHOR = "#33ff33"
PHOSPHOR_HI = "#7dff7d"
SCREEN_BG = "#050b05"
BEZEL = "#20201c"
BEZEL_EDGE = "#3a3a33"

CELL_W = 13
CELL_H = 26
MARGIN = 26

# -- architecture monitor palette ---------------------------------------------
ARCH_BG = "#0d0f0d"
BLOCK_IDLE = "#161a16"
BLOCK_ACTIVE = "#2f9e44"
BLOCK_OUTLINE = "#2c332c"
BLOCK_SELECT = "#ffd07a"  # NEW: click-to-inspect highlight
TITLE_FG = "#8fd08f"
VALUE_FG = "#e6ffe6"
ACCENT_FG = "#ffd07a"
WIRE_IDLE = "#333a33"
FADE_SECONDS = 0.35  # legacy; heat now uses FADE_CYCLES

# Architecture Monitor: zoom LOD threshold (canvas units after scale)
LOD_MIN_W = 130
# Data-packet travel (stretched further when F8 slow-mo is on)
PACKET_MS = 450
# NEW: one hop visible at a time so the MICRO→eng→ARB→mem story is readable
PACKET_MAX_FLIGHT = 1


def _blend(active: str, idle: str, t: float) -> str:
    """t=1 -> active colour, t=0 -> idle colour."""
    # Clamp: after cycles.reset() stamps can be in the "future", which made
    # t>>1 and %02x emit 3-digit channels (Tcl: invalid color name "#5b18695").
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else float(t)
    a = [int(active[i : i + 2], 16) for i in (1, 3, 5)]
    b = [int(idle[i : i + 2], 16) for i in (1, 3, 5)]
    rgb = []
    for i in range(3):
        v = int(round(b[i] + (a[i] - b[i]) * t))
        rgb.append(0 if v < 0 else 255 if v > 255 else v)
    return "#%02x%02x%02x" % tuple(rgb)


# Appendix B codes in plain words. `?ST ERROR` on the glass tells you nothing
# unless you already know the manual; the monitor is where that gets explained.
_ERROR_MEANING = {
    "NF": "NEXT without FOR",
    "SN": "syntax error",
    "RG": "RETURN without GOSUB",
    "OD": "out of DATA",
    "FC": "illegal function call (argument out of range)",
    "OV": "overflow — outside the 16-bit signed range",
    "OM": "out of memory",
    "UL": "undefined line number",
    "BS": "bad subscript (out of range)",
    "DD": "redimensioned array",
    "/0": "division by zero",
    "ID": "illegal direct statement",
    "TM": "type mismatch — string where a number belongs, or vice versa",
    "OS": "out of string space (full even after compaction)",
    "LS": "string too long (over 255 characters)",
    "ST": "string formula too complex — temp descriptor pool overflow",
    "CN": "can't continue",
    "NR": "no RESUME — program ended while error-trapping",
    "RW": "RESUME without error",
    "UE": "unprintable error (ERROR n with an invalid code)",
    "MO": "missing operand",
    "FD": "bad file data",
    "L3": "Level III / disk BASIC only",
    "FF": "file not found",
    "BN": "bad file number",
    "AO": "file already open",
}


def _error_meaning(code: str) -> str:
    return _ERROR_MEANING.get((code or "").upper(), "unknown code")


def _cap(live, cap: int, unit: str = "") -> str:
    """`live/cap (n%)` — how close this program is to the wall.

    Ported from the JS monitor. The fill bars already encode the ratio, but a
    3-px bar cannot be read as a number: "2431 bytes" does not say whether
    PROGRAM is comfortable or nearly full, and "2431/24576 (9%)" does.
    """
    try:
        n = int(live)
    except (TypeError, ValueError):
        return f"—/{cap}{unit}"
    if not cap:
        return f"{n}{unit}"
    return f"{n}/{cap}{unit} ({n * 100 // cap}%)"


# ============================================================================
# Monitor: non-invasive instrumentation of the running machine
# ============================================================================


class Monitor:
    """Watches the machine by wrapping its methods; the model is unchanged."""

    def __init__(self, machine: Machine) -> None:
        self.machine = machine
        # Activity stamps are machine cycle counts, not wall-clock time.
        self.activity: dict[str, int] = {}
        self.last_dispatch = "-"
        self.last_micro_op = "-"
        self.last_micro_pc = 0  # NEW: address of last µop (arrow survives whole-stmt steps)
        # NEW: ring of recent µops — packet animator picks engine stories from it
        # (sampling last_micro_op once per frame only ever saw NEXT_STATEMENT)
        self.recent_uops: list[str] = []
        self.last_tokens = "-"
        self.last_command = ""
        self.statements = 0
        self.statement_cycles_start = 0
        self.last_statement_cycles = 0
        # entry address -> routine name, straight from the dispatch table
        self.routine_names = {
            addr: token_name(tok) for tok, addr in machine.dispatch.items()
        }
        self._attach(machine)

    def touch(self, *keys: str) -> None:
        now = self.machine.cycles.total
        for key in keys:
            self.activity[key] = now
            # NEW: memory traffic always crosses the arbiter (Constitution)
            if key.startswith("M_"):
                self.activity["ARBITER"] = now

    def heat(self, key: str, now_cycles: int | None = None) -> float:
        """1.0 = active this instant, 0.0 = idle (by machine cycles)."""
        if now_cycles is None:
            now_cycles = self.machine.cycles.total
        stamped = self.activity.get(key)
        if stamped is None:
            return 0.0
        # cycles.reset() can put stamps ahead of now; treat that as idle.
        age = now_cycles - stamped
        if age < 0:
            return 0.0
        return max(0.0, min(1.0, 1.0 - age / FADE_CYCLES))

    def clear_activity(self) -> None:
        """Drop heat stamps (call after boot/cycles.reset so colours stay valid)."""
        self.activity.clear()
        self.statement_cycles_start = self.machine.cycles.total
        self.last_statement_cycles = 0

    # -- wiring --------------------------------------------------------------

    def _hook(self, obj, method: str, *keys: str) -> None:
        if not hasattr(obj, method):
            return
        original = getattr(obj, method)

        def wrapper(*args, **kwargs):
            self.touch(*keys)
            return original(*args, **kwargs)

        setattr(obj, method, wrapper)

    def _attach(self, m: Machine) -> None:
        # input path
        self._hook(m.uart, "receive", "UART")
        self._hook(m.keyboard, "push", "KBD")
        self._hook(m.console, "_interpret", "CONSOLE")

        # tokenizer: also capture the token bytes it produces
        original_tokenize = m.tokenizer.tokenize

        def tokenize(text):
            result = original_tokenize(text)
            self.touch("TOKENIZER")
            shown = result.token_bytes[:12].hex(" ").upper()
            if len(result.token_bytes) > 12:
                shown += " .."
            self.last_tokens = shown or "-"
            return result

        m.tokenizer.tokenize = tokenize

        # command detector: remember the line being executed
        original_execute_line = m.execute_line

        def execute_line(text):
            self.last_command = text
            self.touch("CONSOLE")
            # NEW: DIR/HELP/REMOVE/VERSION skip the µop pipeline — still light the monitor
            u = text.strip().upper()
            if (
                u == "DIR"
                or u == "HELP"
                or u.startswith("HELP ")
                or u == "VERSION"
                or u.startswith("REMOVE")
            ):
                self.touch(
                    "CONSOLE", "PRINT", "VIDEO", "M_VRAM", "ARBITER",
                    "STORE", "SD", "PHY_SD",
                )
            return original_execute_line(text)

        m.execute_line = execute_line

        # PCU fetch, decode and dispatch
        self._hook(m.pcu, "step", "PCU", "S1")
        original_decode = m.pcu._decode

        def decode():
            opcode = m.stream.peek()
            entry = original_decode()
            self.touch("DISPATCH", "S2", "S3")
            self.last_dispatch = f"{token_name(opcode)} \u2192 {entry:#06x}"
            return entry

        m.pcu._decode = decode

        # micro sequencer: wrap every handler in its handler table
        sequencer = m.pcu.sequencer
        for op, handler in list(sequencer.handlers.items()):
            sequencer.handlers[op] = self._wrap_micro_op(op, handler)

        # engines
        for name in ("evaluate", "evaluate_integer"):
            self._hook(m.expression, name, "EXPR")
        for name in ("write_at", "address_of", "read"):
            self._hook(m.variables, name, "VAR", "M_VARS")
        for name in (
            "goto_line", "gosub", "do_return", "for_begin",
            "next_iteration", "skip_past_matching_next", "read_data",
            "restore", "enter_line",
        ):
            self._hook(m.flow, name, "FLOW", "M_STACKS")
        for name in ("put_text", "print_number", "print_string",
                     "print_line", "newline", "next_zone"):
            self._hook(m.printer, name, "PRINT")
        for name in ("put_char", "write_cell", "set_point", "scroll", "clear"):
            self._hook(m.video, name, "VIDEO", "M_VRAM")
        # NEW: GFX tile = SET/RESET only (GFX_* µops / µSEQ path). POINT is an
        # expression builtin in RTL — lighting GFX on point() made PYTHON full
        # speed disagree with FPGA-SIM TRACE (EVAL→Expression).
        for name in ("set", "reset"):
            self._hook(m.graphics, name, "GFX")
        for name in ("save_image", "load_image", "open_seq", "close_seq",
                     "readline_seq", "read_field_seq", "write_seq", "write_nl_seq",
                     "catalog", "delete"):
            if hasattr(m.storage, name):
                # NEW: DIR/REMOVE → Storage + µSD tiles (PHY_SD = card path)
                self._hook(m.storage, name, "STORE", "SD", "PHY_SD")
        for name in ("store", "load", "collect", "store_with_retry"):
            if hasattr(m.strings, name):
                self._hook(m.strings, name, "STR", "M_STR")
        for name in ("dimension", "element_address"):
            if hasattr(m.arrays, name):
                self._hook(m.arrays, name, "ARR")
        for name in ("add", "sub", "mul", "div", "sqrt", "sin", "cos"):
            if hasattr(m.expression, "floats") and hasattr(m.expression.floats, name):
                self._hook(m.expression.floats, name, "FLOAT")
        self._hook(m.program, "store", "M_PROG")

    def _wrap_micro_op(self, op: str, handler):
        def wrapper(instruction):
            self.touch("MICRO", "S4")
            self.last_micro_op = op
            # NEW: feed the recent-µop ring (see __init__)
            self.recent_uops.append(op)
            if len(self.recent_uops) > 16:
                del self.recent_uops[:-16]
            # NEW: sequencer already advanced µPC to next; arrow needs the op's address
            self.last_micro_pc = self.machine.registers.micro_pc - 1
            if op in ("END_STMT", "NEXT_STATEMENT", "HALT"):
                total = self.machine.cycles.total
                self.last_statement_cycles = total - self.statement_cycles_start
                self.statement_cycles_start = total
                self.statements += 1
                self.touch("S5")
            return handler(instruction)

        return wrapper

    # -- readouts used by the architecture view --------------------------------

    def current_routine(self) -> str:
        return self.routine_names.get(self.machine.registers.statement_entry, "-")


# ============================================================================
# Window 1: the green phosphor screen
# ============================================================================


# Phase-2 scanout display scale (text field 512x128 -> on-screen pixels).
SCAN_SCALE = 2


class ScanoutScreen:
    """Phase-2 display: paints the VideoScanout text field from the real rasteriser.

    Full 640x480 timing still runs in board.frame(); the GUI shows the centred
    512x128 active area (font ROM + semigraphics), not a Mac font.
    """

    def __init__(self, parent: tk.Misc, board) -> None:
        self.board = board
        self.scanout = board.scanout
        self._tw = 64 * 8
        self._th = 16 * 8
        self._ox = self.scanout.origin_x
        self._oy = self.scanout.origin_y
        width = self._tw * SCAN_SCALE + 2 * MARGIN
        height = self._th * SCAN_SCALE + 2 * MARGIN
        self.canvas = tk.Canvas(
            parent,
            width=width,
            height=height,
            bg=BEZEL,
            highlightthickness=0,
            takefocus=1,
        )
        self.canvas.pack(padx=8, pady=(8, 0))
        self.canvas.create_rectangle(
            2, 2, width - 2, height - 2, outline=BEZEL_EDGE, width=2
        )
        self._base = tk.PhotoImage(width=self._tw, height=self._th)
        self._photo = self._base.zoom(SCAN_SCALE, SCAN_SCALE)
        self._image_id = self.canvas.create_image(
            MARGIN, MARGIN, anchor="nw", image=self._photo
        )

    def update(self, blink_on: bool) -> None:
        fb = self.board.frame()
        ox, oy = self._ox, self._oy
        for y in range(self._th):
            row = fb[oy + y]
            line = " ".join(
                "#%02x%02x%02x" % row[ox + x] for x in range(self._tw)
            )
            self._base.put("{%s}" % line, to=(0, y))
        self._photo = self._base.zoom(SCAN_SCALE, SCAN_SCALE)
        self.canvas.itemconfigure(self._image_id, image=self._photo)


class PhosphorScreen:
    """Draws Video RAM on a canvas: 64x16 text, 128x48 semigraphics."""

    # NEW: default palette RGB444 → #rrggbb (matches video_engine / color_plane.sv)
    _DEF_PAL = (
        0x000, 0x3F3, 0xF00, 0x0F0, 0x00F, 0xFF0, 0xF0F, 0x0FF,
        0xFFF, 0xF80, 0x8F0, 0x08F, 0xF08, 0x888, 0xC00, 0x0C0,
    )

    def __init__(self, parent: tk.Misc, machine: Machine) -> None:
        self.machine = machine
        width = mm.TEXT_COLUMNS * CELL_W + 2 * MARGIN
        height = mm.TEXT_ROWS * CELL_H + 2 * MARGIN
        self.canvas = tk.Canvas(
            parent, width=width, height=height, bg=BEZEL,
            highlightthickness=0, takefocus=1,
        )
        self.canvas.pack(padx=8, pady=(8, 0))
        # bezel and the screen glass
        self.canvas.create_rectangle(
            2, 2, width - 2, height - 2, outline=BEZEL_EDGE, width=2
        )
        self.background_item = self.canvas.create_rectangle(
            MARGIN - 8, MARGIN - 8, width - MARGIN + 8, height - MARGIN + 8,
            fill=SCREEN_BG, outline="#0a120a", width=3,
        )

        self.font = self._pick_font(parent)
        # one text item per cell, created once and updated in place
        self.text_items: list[int] = []
        for row in range(mm.TEXT_ROWS):
            for col in range(mm.TEXT_COLUMNS):
                item = self.canvas.create_text(
                    MARGIN + col * CELL_W + CELL_W / 2,
                    MARGIN + row * CELL_H + CELL_H / 2,
                    text=" ", fill=PHOSPHOR, font=self.font,
                )
                self.text_items.append(item)
        self.gfx_items: dict[int, list[int]] = {}  # cell index -> rectangles
        self.previous: list[int | None] = [None] * mm.VRAM_SIZE
        # NEW: per-cell color signature so SET color-only updates redraw
        self._prev_ckey: list[int | None] = [None] * mm.VRAM_SIZE
        # NEW: optional FPGA-SIM color plane overlay (None → use machine.video)
        self._sim_color: bytes | None = None
        # NEW: text ink from COLOR fg (semigraphics still use the plane)
        self._text_fg_fill = PHOSPHOR
        self.cursor_item = self.canvas.create_rectangle(
            0, 0, 0, 0, fill=PHOSPHOR, outline="", state="hidden"
        )

    @staticmethod
    def _pick_font(root: tk.Misc) -> tkfont.Font:
        families = set(tkfont.families(root))
        for family in ("Menlo", "Monaco", "Courier New", "Courier"):
            if family in families:
                break
        font = tkfont.Font(root=root, family=family, size=CELL_H, weight="bold")
        size = CELL_H
        while size > 6 and (
            font.measure("M") > CELL_W - 1 or font.metrics("linespace") > CELL_H
        ):
            size -= 1
            font.configure(size=size)
        return font

    @staticmethod
    def _rgb444_hex(rgb444: int) -> str:
        r4 = (rgb444 >> 8) & 0xF
        g4 = (rgb444 >> 4) & 0xF
        b4 = rgb444 & 0xF
        return f"#{r4 * 17:02x}{g4 * 17:02x}{b4 * 17:02x}"

    def _pixel_fill(self, gx: int, gy: int) -> str:
        """NEW: palette color for one semigraphics pixel (PYTHON or SIM overlay)."""
        if self._sim_color is not None and len(self._sim_color) >= mm.COLOR_PLANE_BYTES:
            pix = gy * mm.GRAPHICS_WIDTH + gx
            b = self._sim_color[pix >> 1]
            idx = (b >> 4) & 0xF if (pix & 1) else b & 0xF
            return self._rgb444_hex(self._DEF_PAL[idx])
        if getattr(self, "_sg_use_fg", False):
            # T25-SIM / no plane: do not use idle PYTHON get_color (pal0 black)
            return self._text_fg_fill
        try:
            r, g, b = self.machine.video.palette_rgb888(
                self.machine.video.get_color(gx, gy)
            )
            return f"#{r:02x}{g:02x}{b:02x}"
        except Exception:
            return PHOSPHOR

    def _cell_color_key(self, index: int) -> int:
        """Pack 6 nibble indices for change detection."""
        row, col = divmod(index, mm.TEXT_COLUMNS)
        key = 0
        for bit in range(6):
            gx = col * 2 + (bit % 2)
            gy = row * 3 + (bit // 2)
            if self._sim_color is not None and len(self._sim_color) >= mm.COLOR_PLANE_BYTES:
                pix = gy * mm.GRAPHICS_WIDTH + gx
                b = self._sim_color[pix >> 1]
                idx = (b >> 4) & 0xF if (pix & 1) else b & 0xF
            else:
                try:
                    idx = self.machine.video.get_color(gx, gy) & 0xF
                except Exception:
                    idx = 1
            key = (key << 4) | idx
        return key

    def _text_fill_from_fg(self, fg: int) -> str:
        """NEW: map COLOR FG index 0..15 → glass fill (default palette)."""
        return self._rgb444_hex(self._DEF_PAL[fg & 0xF])

    def _set_background(self, color: int | None) -> None:
        # Text and unlit semigraphics are transparent over this rectangle.
        # Update even when no VRAM bytes change (e.g. COLOR fg,bg).
        fill = SCREEN_BG if color is None else self._text_fill_from_fg(color)
        self.canvas.itemconfigure(self.background_item, fill=fill)

    def update(self, blink_on: bool) -> None:
        self._set_background(self.machine.video.bg)
        self._sim_color = None  # PYTHON path uses machine.video
        self._sg_use_fg = False
        # NEW: text uses FG register (RTL vga_scanout); was stuck phosphor green
        try:
            self._text_fg_fill = self._text_fill_from_fg(self.machine.video.fg)
        except Exception:
            self._text_fg_fill = PHOSPHOR
        vram = self.machine.memory.read_block(mm.VRAM_BASE, mm.VRAM_SIZE)
        for index, cell in enumerate(vram):
            ckey = self._cell_color_key(index) if (cell & mm.SEMIGRAPHICS_FLAG) else 0
            # Include FG in the skip key so COLOR without VRAM change still redraws
            if not (cell & mm.SEMIGRAPHICS_FLAG):
                ckey = self.machine.video.fg & 0xF
            if self.previous[index] == cell and self._prev_ckey[index] == ckey:
                continue
            self.previous[index] = cell
            self._prev_ckey[index] = ckey
            self._draw_cell(index, cell)
        self._draw_cursor(blink_on)

    def update_from_text(
        self,
        text: str,
        blink_on: bool,
        cursor: int | None = None,
        color_plane: bytes | None = None,
        color_fg: int | None = None,
        color_bg: int | None = None,
    ) -> None:
        """Paint a backend screen_text() dump (16 lines × 64 chars) onto the glass."""
        self._set_background(color_bg)
        # NEW: FPGA-SIM COLOR? plane so SET colors paint (not all-green)
        self._sim_color = color_plane
        self._sg_use_fg = color_plane is None
        # NEW: text ink from RTL color_fg (INK?); default phosphor if unknown
        if color_fg is None:
            self._text_fg_fill = PHOSPHOR
        else:
            self._text_fg_fill = self._text_fill_from_fg(int(color_fg))
        rows = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        for row in range(mm.TEXT_ROWS):
            line = rows[row] if row < len(rows) else ""
            for col in range(mm.TEXT_COLUMNS):
                ch = line[col] if col < len(line) else " "
                # NEW: keep TRS-80 semigraphics (bit7) from SIM SCREEN dump;
                # ASCII-only path blanked SET(x,y) fills to black.
                o = ord(ch) & 0xFF
                if (o & 0x80) or (0x20 <= o <= 0x7E):
                    cell = o
                else:
                    cell = 0x20
                index = row * mm.TEXT_COLUMNS + col
                if cell & mm.SEMIGRAPHICS_FLAG:
                    ckey = self._cell_color_key(index)
                else:
                    ckey = (int(color_fg) & 0xF) if color_fg is not None else -1
                if self.previous[index] == cell and self._prev_ckey[index] == ckey:
                    continue
                self.previous[index] = cell
                self._prev_ckey[index] = ckey
                self._draw_cell(index, cell)
        # NEW: blink block at RTL cursor (Model I style), same as FM path
        if cursor is None:
            self.canvas.itemconfigure(self.cursor_item, state="hidden")
            return
        if not blink_on:
            self.canvas.itemconfigure(self.cursor_item, state="hidden")
            return
        offset = int(cursor) % (mm.TEXT_ROWS * mm.TEXT_COLUMNS)
        row, col = divmod(offset, mm.TEXT_COLUMNS)
        x0 = MARGIN + col * CELL_W
        y0 = MARGIN + row * CELL_H
        self.canvas.coords(
            self.cursor_item, x0 + 1, y0 + 3, x0 + CELL_W - 1, y0 + CELL_H - 3
        )
        self.canvas.itemconfigure(self.cursor_item, state="normal")
        self.canvas.tag_raise(self.cursor_item)

    def _draw_cell(self, index: int, cell: int) -> None:
        for item in self.gfx_items.pop(index, ()):
            self.canvas.delete(item)
        if cell & mm.SEMIGRAPHICS_FLAG:
            self.canvas.itemconfigure(self.text_items[index], text="")
            self._draw_blocks(index, cell & mm.SEMIGRAPHICS_BLOCK_MASK)
        elif 0x20 <= cell <= 0x7E:
            self.canvas.itemconfigure(
                self.text_items[index], text=chr(cell), fill=self._text_fg_fill
            )
        else:
            self.canvas.itemconfigure(
                self.text_items[index], text=" ", fill=self._text_fg_fill
            )
    def _draw_blocks(self, index: int, blocks: int) -> None:
        row, col = divmod(index, mm.TEXT_COLUMNS)
        x0 = MARGIN + col * CELL_W
        y0 = MARGIN + row * CELL_H
        bw = CELL_W / 2
        bh = CELL_H / 3
        items = []
        for bit in range(6):
            if blocks & (1 << bit):
                bx, by = bit % 2, bit // 2
                fill = self._pixel_fill(col * 2 + bx, row * 3 + by)
                items.append(
                    self.canvas.create_rectangle(
                        x0 + bx * bw, y0 + by * bh,
                        x0 + (bx + 1) * bw, y0 + (by + 1) * bh,
                        fill=fill, outline="",
                    )
                )
        if items:
            self.gfx_items[index] = items

    def _draw_cursor(self, blink_on: bool) -> None:
        # the TRS-80 block cursor blinks whenever the machine wants keys
        # (READY / INPUT). Hidden while RUNNING so games are not covered by a
        # block; EDITOR.BAS draws its own '_' caret in VRAM instead.
        show = blink_on and self.machine.pcu.status is not Status.RUNNING
        if not show:
            self.canvas.itemconfigure(self.cursor_item, state="hidden")
            return
        offset = self.machine.video.cursor
        row, col = divmod(offset, mm.TEXT_COLUMNS)
        x0 = MARGIN + col * CELL_W
        y0 = MARGIN + row * CELL_H
        self.canvas.coords(self.cursor_item, x0 + 1, y0 + 3, x0 + CELL_W - 1, y0 + CELL_H - 3)
        self.canvas.itemconfigure(self.cursor_item, state="normal")
        self.canvas.tag_raise(self.cursor_item)


# ============================================================================
# Window 2: the architecture monitor
# ============================================================================


# ============================================================================
# PacketAnimator: animated data dots on Architecture Monitor buses
# ============================================================================

# NEW: ground-truth µop datapath — functional_model/sequencer.py (_op_*
# handlers) is the reference, so dots show REAL transfers in the REAL direction.
# Step kinds:
#   latch  — engine latch/register only: strobe the engine, no memory traffic
#   tokens — reads the BASIC token stream (PROGRAM RAM → arbiter → reader)
#   read   — memory region → ARBITER → engine   (data flows IN)
#   write  — engine → ARBITER → memory region   (data flows OUT)
_UOP_DATAPATH: dict[str, list[tuple[str, str, str | None, str]]] = {
    # token-stream control reads (the µ-sequencer itself is the reader)
    "MATCH": [("tokens", "MICRO", None, "token")],
    "SKIP_TOKEN": [("tokens", "MICRO", None, "token")],
    "SKIP_TO_EOL": [("tokens", "MICRO", None, "scan")],
    "TEST_TOKEN": [("tokens", "MICRO", None, "peek")],
    "TEST_VAR_NAME": [("tokens", "MICRO", None, "peek")],
    "TEST_STMT_END": [("tokens", "MICRO", None, "peek")],
    "ACCEPT_THEN": [("tokens", "MICRO", None, "token")],
    "READ_LINE_NUMBER": [("tokens", "MICRO", None, "line#")],
    "SKIP_THEN_TO_ELSE": [("tokens", "MICRO", None, "scan")],
    "SKIP_ELSE_CLAUSE": [("tokens", "MICRO", None, "scan")],
    # variables / arrays
    "READ_VAR_NAME": [("tokens", "VAR", None, "name"),
                      ("read", "VAR", "M_VARS", "lookup")],
    "READ_ARRAY_NAME": [("tokens", "ARR", None, "name")],
    "STORE_VAR": [("write", "VAR", "M_VARS", "value")],
    "ZERO_VARS": [("write", "VAR", "M_VARS", "clear")],
    "CLEAR_MEMORY": [("write", "VAR", "M_VARS", "clear")],
    "CLEAR_NAME": [("latch", "VAR", None, "")],   # name latch only — no memory
    "STORE_NAME": [("latch", "VAR", None, "")],
    "DIM_INIT": [("latch", "ARR", None, "")],
    "DIM_BOUND": [("latch", "ARR", None, "")],
    "DIM_ARRAY": [("write", "ARR", "M_ARR", "dim")],
    # expression evaluation: reads tokens; operand fetches are inside EXPR
    # (var/float/string/array) — do not invent a forced M_VARS hop every EVAL
    "EVAL": [("tokens", "EXPR", None, "expr")],
    # flow control and its stacks (push = write, pop = read)
    "GOTO_ACC": [("read", "FLOW", "M_PROG", "find line")],
    "GOSUB_ACC": [("write", "FLOW", "M_STACKS", "push ret"),
                  ("read", "FLOW", "M_PROG", "find line")],
    "ON_BRANCH": [("write", "FLOW", "M_STACKS", "targets")],
    "DO_RETURN": [("read", "FLOW", "M_STACKS", "pop ret")],
    "FOR_BEGIN": [("write", "FLOW", "M_STACKS", "push frame")],
    "NEXT_ITERATION": [("read", "FLOW", "M_STACKS", "frame"),
                       ("write", "FLOW", "M_VARS", "I=I+STEP")],
    "SKIP_TO_NEXT": [("tokens", "FLOW", None, "scan")],
    "READ_DATA": [("tokens", "FLOW", None, "DATA")],
    "RESTORE_ACC": [("latch", "FLOW", None, "")],
    # PRINT USING latches format state (PRINT prefix would fake a VRAM write)
    "PRINT_USING_SETUP": [("tokens", "PRINT", None, "format")],
    "CLEAR_USING": [("latch", "PRINT", None, "")],
    # INPUT_PROMPT prints "? " — a screen write, not a keyboard read
    "INPUT_PROMPT": [("write", "PRINT", "M_VRAM", "? prompt")],
    "FILE_STASH_MODE": [("latch", "STORE", None, "")],
    # PEEK/POKE hit I/O regs / VRAM / work RAM by address — arbiter decodes
    "POKE": [("write", "EXPR", "M_IO", "byte")],
    "PEEK": [("read", "EXPR", "M_IO", "byte")],
}

_PACKET_ENGINES = {
    "EXPR", "VAR", "FLOW", "PRINT", "GFX", "STR", "ARR", "FLOAT",
    "STORE", "KBD", "VIDEO",
}


def _uop_packet_hops(uop: str) -> list[tuple[str, str, str, str]]:
    """µop name → (src, dst, label, stage) hops, accurate to the FM sequencer.

    µops with no entry and no family below are control-only: no dots at all
    (the caption says so) instead of inventing memory traffic.
    """
    name = (uop or "").strip()
    if not name or name == "-":
        return []
    if name in ("END_STMT", "NEXT_STATEMENT", "HALT"):
        return [("S4", "S5", name[:10], "S5")]
    steps = _UOP_DATAPATH.get(name)
    if steps is None:
        # µop families (same ground truth, name-prefixed)
        if name.startswith("FILE") or name in ("SAVE", "LOAD"):
            if "PRINT" in name or "WRITE" in name or "CLOSE" in name or name == "SAVE":
                return [("MICRO", "STORE", name[:12], "S4"),
                        ("STORE", "ARBITER", "req", "S4"),
                        ("ARBITER", "SD", "FAT wr", "S4")]
            return [("MICRO", "STORE", name[:12], "S4"),
                    ("SD", "ARBITER", "FAT rd", "S4"),
                    ("ARBITER", "STORE", "data", "S4")]
        if name.startswith("PRINT") or name == "CLS":
            # µop writes VRAM via print/video engines; VGA scanout is continuous PHY
            return [("MICRO", "PRINT", name[:12], "S4"),
                    ("PRINT", "ARBITER", "req", "S4"),
                    ("ARBITER", "M_VRAM", "char", "S4")]
        if name.startswith("INPUT"):
            return [("PHY_PS2", "KBD", "keys", "S4"),
                    ("KBD", "ARBITER", "req", "S4"),
                    ("ARBITER", "M_WORK", "line buf", "S4")]
        if name.startswith("GFX"):
            # RTL µSEQ RMW on VRAM (no separate graphics engine, no EXPR)
            return [("MICRO", "GFX", name[:12], "S4"),
                    ("GFX", "ARBITER", "req", "S4"),
                    ("ARBITER", "M_VRAM", "pixel", "S4")]
        return []  # control-only (JUMP, BRANCH_IF, LOAD_ACC, …): no data moves
    hops: list[tuple[str, str, str, str]] = []
    strobed = False
    for kind, eng, region, label in steps:
        if eng in _PACKET_ENGINES and not strobed:
            hops.append(("MICRO", eng, name[:12], "S4"))
            strobed = True
        if kind == "latch":
            continue
        if kind == "tokens":
            lab = label or "token"
            hops.append(("M_PROG", "ARBITER", lab, "S4"))
            hops.append(("ARBITER", eng, lab, "S4"))
        elif kind == "read":
            hops.append((region, "ARBITER", label or "rd", "S4"))
            hops.append(("ARBITER", eng, label or "rd", "S4"))
        elif kind == "write":
            hops.append((eng, "ARBITER", label or "wr", "S4"))
            hops.append(("ARBITER", region, label or "wr", "S4"))
    return hops


def _pick_story_uop(cands, last_shown: str | None) -> str | None:
    """NEW: newest µop from a recent-µop ring that has an engine story.

    Sampling one µop per frame almost always caught the statement-final
    NEXT_STATEMENT/END_STMT, so the only dot ever seen was EXECUTE→COMPLETE.
    """
    best = None
    for name in reversed(list(cands or [])):
        name = str(name)
        if not name or name == "-" or name == last_shown:
            continue
        if best is None:
            best = name  # newest non-repeat as fallback
        if len(_uop_packet_hops(name)) >= 2:
            return name  # engine story (MICRO→eng→ARB→mem) — show this one
    return best


def _polyline_point(pts: list[tuple[float, float]], t: float):
    """Point at normalized distance t∈[0,1] along a polyline."""
    if not pts:
        return (0.0, 0.0)
    if len(pts) == 1 or t <= 0:
        return pts[0]
    if t >= 1:
        return pts[-1]
    seglen = []
    total = 0.0
    for i in range(len(pts) - 1):
        dx = pts[i + 1][0] - pts[i][0]
        dy = pts[i + 1][1] - pts[i][1]
        d = (dx * dx + dy * dy) ** 0.5
        seglen.append(d)
        total += d
    if total <= 1e-9:
        return pts[0]
    dist = t * total
    acc = 0.0
    for i, d in enumerate(seglen):
        if acc + d >= dist - 1e-9:
            u = 0.0 if d < 1e-9 else (dist - acc) / d
            x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * u
            y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * u
            return (x, y)
        acc += d
    return pts[-1]


class PacketAnimator:
    """NEW: one-hop-at-a-time dots along the MICRO→eng→ARB→mem corridor."""

    def __init__(self, canvas: tk.Canvas) -> None:
        self.canvas = canvas
        self.queue: list[tuple[str, str, str, str]] = []
        self.flight: list[dict] = []
        self._last_uop: str | None = None
        self.caption: str = ""
        self.story_hops: list[tuple[str, str, str, str]] = []
        # NEW: newest µop waiting its turn (stories are no longer preempted)
        self.pending_uop: str | None = None
        self.story_uop: str = ""

    def clear(self) -> None:
        for p in self.flight:
            self._delete_packet(p)
        self.flight.clear()
        self.queue.clear()
        self._last_uop = None
        self.caption = ""
        self.story_hops = []
        self.pending_uop = None
        self.story_uop = ""
        try:
            self.canvas.delete("packet_trail")
        except tk.TclError:
            pass

    def _delete_packet(self, p: dict) -> None:
        for item in (p.get("dot"), p.get("lab"), p.get("trail")):
            if item is not None:
                try:
                    self.canvas.delete(item)
                except tk.TclError:
                    pass

    def observe_uop(self, uop: str | None) -> None:
        """NEW: non-preemptive — current story finishes; newest µop plays next.

        Clearing mid-flight on every µop change meant no story ever completed
        (µops change every frame at full speed) — dots looked random.
        """
        if not uop or uop == "-" or uop == self._last_uop:
            return
        self._last_uop = uop
        if self.flight or self.queue:
            self.pending_uop = uop  # keep only the newest
            return
        self._start_story(uop)

    def _start_story(self, uop: str) -> None:
        hops = _uop_packet_hops(uop)
        if not hops:
            return
        self.story_hops = list(hops)
        self.story_uop = uop
        self.queue.extend(hops)
        self.caption = self._story_caption(uop, hops)

    @staticmethod
    def _story_caption(uop: str, hops: list[tuple[str, str, str, str]]) -> str:
        if not hops:
            return ""
        # DATA STORE_VAR:  MICRO ──▶ VAR  ·  VAR ──▶ ARB ──▶ M_VARS
        # NEW: hops are separate bus transactions — start a new segment when a
        # hop's source is not the previous destination (reads vs writes).
        out: list[str] = []
        prev_dst: str | None = None
        for src, dst, _label, _st in hops:
            s = {"ARBITER": "ARB"}.get(src, src)
            d = {"ARBITER": "ARB"}.get(dst, dst)
            if src != prev_dst:
                if out:
                    out.append("  ·  ")
                out.append(s)
            out.append(" ──▶ ")
            out.append(d)
            prev_dst = dst
        return f"DATA {uop}:  " + "".join(out)

    @staticmethod
    def _hop_duration(pts: list[tuple[float, float]], duration_ms: float) -> float:
        """NEW: seconds for one hop, proportional to polyline length."""
        plen = 0.0
        for i in range(len(pts) - 1):
            dx = pts[i + 1][0] - pts[i][0]
            dy = pts[i + 1][1] - pts[i][1]
            plen += (dx * dx + dy * dy) ** 0.5
        base = max(0.12, duration_ms / 1000.0)
        # 260 px ≈ nominal hop; clamp so hops stay between snappy and slow
        return max(0.25, min(base * 1.6, base * (plen / 260.0)))

    def tick(
        self,
        waypoints_of,
        *,
        duration_ms: float = PACKET_MS,
        stage_heat: dict[str, float] | None = None,
    ) -> None:
        """Advance one hop along a polyline; waypoints_of(src,dst)->[(x,y),...]."""
        now = time.monotonic()
        while self.queue and len(self.flight) < PACKET_MAX_FLIGHT:
            src, dst, label, stage = self.queue.pop(0)
            try:
                pts = waypoints_of(src, dst)
            except Exception:
                continue
            if not pts or len(pts) < 2:
                continue
            flat = []
            for x, y in pts:
                flat.extend([x, y])
            trail = self.canvas.create_line(
                *flat, fill=ACCENT_FG, width=3, arrow=tk.LAST,
                tags=("packet", "packet_trail"),
            )
            p0 = pts[0]
            dot = self.canvas.create_oval(
                p0[0] - 6, p0[1] - 6, p0[0] + 6, p0[1] + 6,
                fill=PHOSPHOR_HI, outline=ACCENT_FG, width=2, tags=("packet",),
            )
            lab = self.canvas.create_text(
                p0[0] + 12, p0[1] - 12, text=f"{src}→{dst}", fill=ACCENT_FG,
                font=("Menlo", 9, "bold"), anchor="w", tags=("packet",),
            )
            self.flight.append({
                "dot": dot, "lab": lab, "trail": trail, "pts": pts,
                # NEW: duration scales with path length — a 32 px hop at the
                # same duration as a 300 px hop looked like a frozen dot
                "t0": now, "dur": self._hop_duration(pts, duration_ms),
                "stage": stage, "label": label, "src": src, "dst": dst,
            })
            if stage_heat is not None:
                if stage:
                    stage_heat[stage] = now
                # NEW: light the source block as its dot departs (sync)
                stage_heat[src] = now
            # Live hop caption while moving — always name the µop this dot serves
            src_s = {"ARBITER": "ARB"}.get(src, src)
            dst_s = {"ARBITER": "ARB"}.get(dst, dst)
            self.caption = f"DATA {self.story_uop}:  {src_s} ──{label}──▶ {dst_s}"

        done: list[dict] = []
        for p in self.flight:
            elapsed = now - p["t0"]
            t = elapsed / p["dur"] if p["dur"] > 0 else 1.0
            if t >= 1.0:
                done.append(p)
                continue
            # Ease in-out along polyline
            u = t * t * (3 - 2 * t)
            x, y = _polyline_point(p["pts"], u)
            self.canvas.coords(p["dot"], x - 6, y - 6, x + 6, y + 6)
            self.canvas.coords(p["lab"], x + 12, y - 12)
        for p in done:
            self._delete_packet(p)
            self.flight.remove(p)
            # NEW: light the destination block as the dot lands (sync)
            if stage_heat is not None:
                stage_heat[p["dst"]] = now
        if not self.flight and not self.queue:
            if self.pending_uop:
                # NEW: story finished — play the newest µop that arrived meanwhile
                nxt = self.pending_uop
                self.pending_uop = None
                self._start_story(nxt)
            elif self.story_hops:
                # Story finished — keep full path caption readable
                self.caption = self._story_caption(self.story_uop, self.story_hops)


class ArchitectureView:
    """The architecture diagram with live state and activity lighting."""

    WIDTH = 1120
    # NEW: +100 vs 880 — room for taller MEMORY SYSTEM rows (9×~11px) + matching core
    HEIGHT = 980

    ENGINES = [
        ("EXPR", "Expression"), ("VAR", "Variable"), ("FLOW", "Flow Ctl"),
        ("PRINT", "Print"), ("GFX", "µSEQ/EXPR"), ("STR", "String"),
        ("ARR", "Array"), ("FLOAT", "Float"), ("STORE", "Storage"),
        ("KBD", "Kbd FIFO"), ("VIDEO", "Video"),
    ]
    STAGES = [
        ("S1", "1 FETCH"), ("S2", "2 DECODE"), ("S3", "3 LOAD \u00b5CODE"),
        ("S4", "4 EXECUTE"), ("S5", "5 COMPLETE"),
    ]

    # NEW: short hardwired-role blurbs for engine/stage click panels
    ENGINE_BLURBS = {
        "EXPR": (
            "Expression Engine — hardwired evaluator for BASIC expressions.\n"
            "Strobed by µop EVAL. Parses the token stream in place; never compiles."
        ),
        "VAR": (
            "Variable Engine — scalar slots in VARIABLES F000-FFFF.\n"
            "Strobed by READ_VAR_NAME / STORE_VAR / CLEAR_NAME."
        ),
        "FLOW": (
            "Flow Control — GOTO/GOSUB/FOR/NEXT/IF/ON/RETURN/DATA.\n"
            "Strobed by GOTO_ACC, GOSUB_ACC, FOR_BEGIN, NEXT_ITERATION, …"
        ),
        "PRINT": (
            "Print Engine — ACC → characters → VRAM (and PRINT USING).\n"
            "Strobed by PRINT_VALUE / PRINT_NL / PRINT_TAB / PRINT_USING_*."
        ),
        "GFX": (
            "Graphics / SET·RESET — semigraphics cells via µSEQ/EXPR path.\n"
            "Strobed by GFX_SET / GFX_RESET. POINT is Expression (EVAL), not this tile."
        ),
        "STR": (
            "String Engine — STRING SPACE 8000-9FFF descriptors + chars.\n"
            "Strobed when expressions/assignments touch string values."
        ),
        "ARR": (
            "Array Engine — ARRAY RAM C000-EFFF descriptors + elements.\n"
            "Strobed by DIM_ARRAY / READ_ARRAY_NAME."
        ),
        "FLOAT": (
            "Float Engine — binary32 arithmetic + transcendentals.\n"
            "Strobed from Expression Engine ops (ADD/MUL/SIN/…)."
        ),
        "STORE": (
            "Storage Engine — microSD / FAT32 LOAD·SAVE·OPEN·PRINT#.\n"
            "Strobed by FILE_* µops and host SAVE/LOAD."
        ),
        "KBD": (
            "Keyboard FIFO — PS/2 (or host KEY) → FIFO for INPUT / INKEY$.\n"
            "Hardware path; not a software keyboard driver."
        ),
        "VIDEO": (
            "Video Engine — 64×16 VRAM + scroll/cursor/CLS.\n"
            "Strobed by PRINT_* / CLS; scanout reads VRAM every frame."
        ),
    }
    STAGE_BLURBS = {
        "S1": "1 FETCH — PCU advances the token pointer; next BASIC token.",
        "S2": "2 DECODE — look up that token in the DISPATCH TABLE.",
        "S3": "3 LOAD µCODE — jump µPC to the keyword's fixed ROM routine.",
        "S4": "4 EXECUTE — run µops; each µop strobes a hardwired engine.",
        "S5": "5 COMPLETE — END_STMT / NEXT_STATEMENT / HALT; next statement.",
    }
    MEMORY_BLURBS = {
        "M_ROM": (
            "SYSTEM ROM 0000-1FFF — dispatch table + microcode image.\n"
            "Not a general-purpose program; one fixed routine per BASIC keyword."
        ),
        "M_PROG": (
            "PROGRAM 2000-7FFF — tokenized BASIC lines (never compiled to\n"
            "machine code). Record: [line#lo][line#hi][len][tokens…][00]."
        ),
        "M_STR": "STRING SPACE 8000-9FFF — string characters (grows down).",
        "M_STACKS": "STACKS A000-AFFF — expression / FOR / GOSUB frames.",
        "M_VRAM": "VIDEO B000-B3FF — 64×16 text / semigraphics cells.",
        "M_IO": "I/O REGS B400-B7FF — UART, keyboard, cursor, SD, USB, …",
        "M_WORK": "WORK RAM B800-BFFF — INPUT line, direct buffer, sysvars.",
        "M_ARR": "ARRAY RAM C000-EFFF — DIM descriptors + element storage.",
        "M_VARS": "VARIABLES F000-FFFF — scalar name/kind/value slots.",
        "ARBITER": (
            "MEMORY ARBITER — single 64K CPU port (Constitution).\n"
            "Engines never touch RAM directly; every load/store goes through here.\n"
            "Second port: VGA scanout reads VRAM every frame."
        ),
    }
    MEMORY_BASES = {
        # NEW: inspector peeks — VRAM full 1024 B; others 256 B (cheap; window is big)
        "M_ROM": (mm.SYSTEM_ROM_BASE, 256),
        "M_PROG": (mm.PROGRAM_BASE, 256),
        "M_STR": (mm.STRING_BASE, 256),
        "M_STACKS": (mm.STACK_BASE, 256),
        "M_VRAM": (mm.VRAM_BASE, mm.VRAM_SIZE),
        "M_IO": (mm.IO_BASE, 256),
        "M_WORK": (mm.WORK_RAM_BASE, 256),
        "M_ARR": (mm.ARRAY_BASE, 256),
        "M_VARS": (mm.VARIABLE_BASE, 256),
    }

    def __init__(self, window: tk.Toplevel, machine: Machine, monitor: Monitor) -> None:
        self.machine = machine
        self.monitor = monitor
        self.window = window
        self.canvas = tk.Canvas(
            window, width=self.WIDTH, height=self.HEIGHT,
            bg=ARCH_BG, highlightthickness=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.title_font = tkfont.Font(family="Helvetica", size=10, weight="bold")
        self.value_font = tkfont.Font(family="Menlo", size=10)
        self.small_font = tkfont.Font(family="Menlo", size=9)
        self.blocks: dict[str, tuple[int, int]] = {}  # key -> (rect, value text)
        # NEW: click hit-test + live inspector
        self.block_rects: dict[str, tuple[int, int, int, int]] = {}
        self.inspect_key: str | None = None
        self._inspector: tk.Toplevel | None = None
        self._inspector_text: tk.Text | None = None
        self._inspect_body = ""
        self._runtime = "PYTHON"
        self._remote_uop: str | None = None
        self._remote_screen: str | None = None
        self._remote_stats: dict | None = None
        # NEW: wall-clock activity stamps (same map that lights the boxes)
        self._remote_activity: dict[str, float] | None = None
        # NEW: SimBackend host Machine (tokenized program) — GUI FM stays idle
        self._remote_host = None
        # NEW: last µop we force-heated the PCU→…→engine path for (teach strip)
        self._path_uop: str | None = None
        self.wires: list[tuple[int, str]] = []  # (line item, activity key)
        self.bars: dict[str, tuple[int, int, int, int, int]] = {}
        # NEW: zoom/pan + animated packets + register flash (Visual6502 / RISC-V style)
        self._zoom = 1.0
        self._zoom_min = 0.45
        self._zoom_max = 3.5
        self._space_pan = False
        self._prev_reg_vals: dict[str, str] = {}
        self._reg_flash_until: dict[str, float] = {}
        self._packet_stage_heat: dict[str, float] = {}
        self.packets = PacketAnimator(self.canvas)
        self._packet_scale = 1.0  # hop-duration multiplier (story uses 1.0)
        self.packets_enabled = False  # NEW: App sets True in F8 slow-mo / F7 step
        # NEW: App.loop sets "RUN" | "F7" | "F8" — PCU box / badge share this
        self.pace_mode = "RUN"
        # NEW: one-shot F7 pulse from App — a press must animate even when the
        # µop NAME repeats (INVADERS parks in EVAL,EVAL,… — the name dedup in
        # observe_uop/_path_uop made F7 look completely dead in FPGA-SIM)
        self.step_flash = False
        # NEW: F8 statement story — (µop, µPC) list of the statement being
        # narrated; story_now is the µop currently on stage (MICRO arrow + dots)
        self._story_pairs: list[tuple[str, int]] = []
        self.story_now: tuple[str, int] | None = None
        self._story_dwell_until = 0.0
        self._story_data_left = 0
        # NEW: F8 teaching — chase S1→S2→S3→S4 before each new statement's µops
        self._pipe_i = -1
        self._pipe_t0 = 0.0
        self._pipe_entry = None  # statement_entry / keyword that started the chase
        self._build()
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        # NEW: wheel zoom (macOS delta / Linux Button-4/5)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-4>", self._on_wheel)
        self.canvas.bind("<Button-5>", self._on_wheel)
        # NEW: middle/right drag = pan; Space+Left also pans
        self.canvas.bind("<ButtonPress-2>", self._pan_mark)
        self.canvas.bind("<B2-Motion>", self._pan_drag)
        self.canvas.bind("<ButtonPress-3>", self._pan_mark)
        self.canvas.bind("<B3-Motion>", self._pan_drag)
        self.canvas.bind("<Shift-ButtonPress-1>", self._pan_mark)
        self.canvas.bind("<Shift-B1-Motion>", self._pan_drag)
        # Home only — do not bind h/H. Those letters belong to BASIC (HELLO, THEN).
        # Hover must not steal focus or typing H rebuilds the whole monitor.
        window.bind("<Home>", lambda _e: self._reset_view())

    # -- static layout ---------------------------------------------------------

    def _block(self, key: str, x0: int, y0: int, x1: int, y1: int,
               title: str, accent: bool = False) -> None:
        rect = self.canvas.create_rectangle(
            x0, y0, x1, y1, fill=BLOCK_IDLE, outline=BLOCK_OUTLINE, width=1
        )
        self.canvas.create_text(
            (x0 + x1) / 2, y0 + 11, text=title, font=self.title_font,
            fill=ACCENT_FG if accent else TITLE_FG,
        )
        value = self.canvas.create_text(
            (x0 + x1) / 2, (y0 + y1) / 2 + 8, text="", font=self.value_font,
            fill=VALUE_FG, justify="center",
        )
        self.blocks[key] = (rect, value)
        self.block_rects[key] = (x0, y0, x1, y1)

    def _wire(self, key: str, *coords: float) -> None:
        # NEW: accepts a polyline (x0,y0,x1,y1,...) so wires can route in
        # clean L-shapes instead of diagonals across other blocks
        line = self.canvas.create_line(
            *coords, fill=WIRE_IDLE, width=2, arrow=tk.LAST
        )
        self.wires.append((line, key))

    def _bar(self, key: str, x0: int, y0: int, width: int) -> None:
        back = self.canvas.create_rectangle(
            x0, y0, x0 + width, y0 + 7, fill="#101410", outline=BLOCK_OUTLINE,
            tags=("bar",),
        )
        fill = self.canvas.create_rectangle(
            x0, y0, x0, y0 + 7, fill=BLOCK_ACTIVE, outline="", tags=("bar",),
        )
        self.bars[key] = (back, fill, x0, y0, width)

    def _set_bar(self, key: str, fraction: float) -> None:
        # NEW: read live back coords so bars stay correct after zoom/pan
        back, fill, _x0, _y0, _width = self.bars[key]
        try:
            x0, y0, x1, y1 = self.canvas.coords(back)
        except Exception:
            return
        fraction = max(0.0, min(1.0, fraction))
        self.canvas.coords(fill, x0, y0, x0 + (x1 - x0) * fraction, y1)

    # -- zoom / pan (Visual6502-style die navigation) -------------------------

    def _on_wheel(self, event) -> None:
        """NEW: zoom about cursor. Home resets."""
        if getattr(event, "num", None) == 5 or getattr(event, "delta", 0) < 0:
            factor = 0.9
        else:
            factor = 1.1
        new_zoom = max(self._zoom_min, min(self._zoom_max, self._zoom * factor))
        k = new_zoom / self._zoom if self._zoom else 1.0
        if abs(k - 1.0) < 1e-6:
            return
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        self.canvas.scale("all", x, y, k, k)
        self._zoom = new_zoom

    def _pan_mark(self, event) -> None:
        self.canvas.scan_mark(event.x, event.y)

    def _pan_drag(self, event) -> None:
        self.canvas.scan_dragto(event.x, event.y, gain=1)

    def _reset_view(self) -> None:
        """NEW: Home — rebuild layout at zoom 1 (clears scale/pan)."""
        self.packets.clear()
        self.canvas.delete("all")
        self.blocks.clear()
        self.block_rects.clear()
        self.wires.clear()
        self.bars.clear()
        self._zoom = 1.0
        # Recreate embedded SD text widget if needed
        if hasattr(self, "sd_list") and self.sd_list.winfo_exists():
            try:
                self.sd_list.destroy()
            except tk.TclError:
                pass
        self._sd_window = None
        self._build()
        if self.inspect_key and self.inspect_key in self.blocks:
            self._select_block(self.inspect_key)

    def _block_center(self, key: str):
        """Center of a block in current (zoomed/panned) canvas coords."""
        if key not in self.blocks:
            return None
        rect, _ = self.blocks[key]
        try:
            x0, y0, x1, y1 = self.canvas.coords(rect)
        except Exception:
            return None
        return ((x0 + x1) / 2.0, (y0 + y1) / 2.0)

    def _block_edge(self, key: str, side: str):
        """NEW: midpoint of a block edge — packet corridor attachment points."""
        if key not in self.blocks:
            return None
        rect, _ = self.blocks[key]
        try:
            x0, y0, x1, y1 = self.canvas.coords(rect)
        except Exception:
            return None
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        if side == "top":
            return (cx, y0)
        if side == "bottom":
            return (cx, y1)
        if side == "left":
            return (x0, cy)
        if side == "right":
            return (x1, cy)
        return (cx, cy)

    def _packet_waypoints(self, src: str, dst: str):
        """NEW: polyline along the visible MICRO→eng→ARB→mem bus (not diagonals).

        Reads flow memory→ARBITER→engine: same bus, reversed — so unknown
        (src, dst) pairs try the known (dst, src) path backwards first.
        """
        pts = self._waypoints_dir(src, dst)
        if pts:
            return pts
        rev = self._waypoints_dir(dst, src)
        if rev:
            return list(reversed(rev))
        # DISPATCH → MICRO, VIDEO → SCREEN, etc.: edge-aware fallback
        a = self._block_edge(src, "right") or self._block_center(src)
        b = self._block_edge(dst, "left") or self._block_center(dst)
        if a and b:
            return [a, b]
        return []

    def _waypoints_dir(self, src: str, dst: str):
        """The directed bus paths; returns [] when no rule matches (src, dst)."""
        eng_set = {k for k, _ in self.ENGINES}
        # MICRO → engine: drop from MICRO bottom to engine top
        if src == "MICRO" and dst in eng_set:
            a = self._block_edge("MICRO", "bottom")
            b = self._block_edge(dst, "top")
            return [p for p in (a, b) if p]
        # engine (or the µ-sequencer fetching tokens) → ARBITER: horizontal bus
        if (src in eng_set or src == "MICRO") and dst == "ARBITER":
            a = self._block_edge(src, "right")
            b = self._block_edge("ARBITER", "left")
            if a and b:
                # L via shared bus height (arbiter mid) so it does not cut diagonally
                mid = (a[0], b[1])
                return [a, mid, b]
            return [p for p in (a, b) if p]
        # ARBITER → memory / SD: horizontal then vertical to the row
        if src == "ARBITER" and (dst.startswith("M_") or dst == "SD"):
            a = self._block_edge("ARBITER", "right")
            b = self._block_edge(dst, "left")
            if a and b:
                mid = (b[0], a[1])  # out of arbiter, then down/up to row
                return [a, mid, b]
            return [p for p in (a, b) if p]
        # engine → PHY pad (and reversed: PS/2 keys INTO the Kbd FIFO)
        # NEW: L-route (down/up then across) — never a diagonal across the die
        if src in eng_set and dst.startswith("PHY_"):
            a = self._block_edge(src, "bottom")
            b = self._block_edge(dst, "top")
            if a and b:
                return [a, (a[0], b[1]), b]
            return [p for p in (a, b) if p]
        if src.startswith("PHY_") and dst in eng_set:
            a = self._block_edge(src, "top")
            b = self._block_edge(dst, "bottom")
            if a and b:
                return [a, (b[0], a[1]), b]
            return [p for p in (a, b) if p]
        # NEW: Storage engine → microSD catalog (right column) — under-die jog
        if src == "STORE" and dst == "SD":
            a = self._block_edge("STORE", "bottom")
            b = self._block_edge("SD", "bottom")
            if a and b:
                y_jog = max(a[1], b[1]) + 20.0
                return [a, (a[0], y_jog), (b[0], y_jog), b]
            return [p for p in (a, b) if p]
        # NEW: Tokenizer → PCU (ASCII line becomes the program image)
        if src == "TOKENIZER" and dst == "PCU":
            a = self._block_edge("TOKENIZER", "right")
            b = self._block_edge("PCU", "left")
            if a and b:
                return [a, (a[0] + 12.0, a[1]), (a[0] + 12.0, b[1]), b]
            return [p for p in (a, b) if p]
        # Instruction-flow strip
        if src.startswith("S") and dst.startswith("S") and src in self.blocks:
            a = self._block_center(src)
            b = self._block_center(dst)
            return [p for p in (a, b) if p]
        return []

    def _block_width(self, key: str) -> float:
        if key not in self.blocks:
            return 0.0
        rect, _ = self.blocks[key]
        try:
            x0, _y0, x1, _y1 = self.canvas.coords(rect)
            return abs(x1 - x0)
        except Exception:
            return 0.0

    def _lod(self, key: str) -> bool:
        """True when zoomed in enough for in-block detail (all boxes, not just wide ones)."""
        # NEW: width≥130 alone left engine tiles (72px) forever without LOD even
        # at 2× zoom; zoom gate alone is enough (1.0× already has wide PCU).
        return self._zoom >= 1.35

    def _start_pipeline_chase(self, entry_key) -> None:
        """NEW: light FETCH→DECODE→LOAD µCODE once per statement (FPGA PCU).

        EXECUTE is not part of this chase — it lights only while a µop runs.
        """
        if not self.packets_enabled:
            return
        if entry_key is None or entry_key == self._pipe_entry:
            return
        self._pipe_entry = entry_key
        self._pipe_i = 0
        self._pipe_t0 = time.monotonic()
        # Clear stale simultaneous S* heat from full-speed stamps
        for sk in ("S1", "S2", "S3", "S4", "S5"):
            self._packet_stage_heat.pop(sk, None)

    def _tick_pipeline_chase(self) -> None:
        """Advance FETCH→DECODE→LOAD; then µops own EXECUTE."""
        if self._pipe_i < 0:
            return
        stages = ("S1", "S2", "S3")  # NEW: no S4 here — EXECUTE = active µop only
        now = time.monotonic()
        sk = stages[self._pipe_i]
        self._packet_stage_heat[sk] = now
        # Hardware doing that stage (F8 story turns live heat off)
        hw = {"S1": "PCU", "S2": "DISPATCH", "S3": "MICRO"}.get(sk)
        if hw:
            self._packet_stage_heat[hw] = now
        if now - self._pipe_t0 < 0.18:
            return
        self._pipe_i += 1
        self._pipe_t0 = now
        if self._pipe_i >= len(stages):
            self._pipe_i = -1  # LOAD done — µop walk lights EXECUTE

    # -- F8 statement story ------------------------------------------------------

    def story_active(self) -> bool:
        """NEW: True while a statement replay is still playing (bounded)."""
        return bool(
            self._story_pairs or self.story_now or self._pipe_i >= 0
            or self.packets.flight or self.packets.queue
        )

    def _story_uop_upc(self) -> tuple[str, int] | None:
        """NEW: µop under the glass right now — None during FETCH/DECODE/LOAD.

        The core is parked at the END of the statement during F8 replay, so
        live µPC would read one statement ahead; story_now is the truth.
        """
        if self._pipe_i >= 0:
            return None  # still S1–S3 — no µop executing yet
        if self.story_now:
            return self.story_now
        if self._story_pairs:
            return self._story_pairs[0]
        return None

    def begin_story(self, pairs: list[tuple[str, int]]) -> None:
        """NEW: F8 — replay ONE statement: S1→S3 once, then each µop as S4, S5.

        Holds the core until story_active() is False (both runtimes)."""
        self.packets.clear()
        self._story_pairs = list(pairs)[:120]
        self.story_now = None
        self._story_dwell_until = 0.0
        self._story_data_left = STORY_MAX_DATA_UOPS
        self._pipe_entry = ("story", time.monotonic())  # unique → always chase
        self._pipe_i = 0
        self._pipe_t0 = time.monotonic()
        for sk in ("S1", "S2", "S3", "S4", "S5"):
            self._packet_stage_heat.pop(sk, None)

    def cancel_story(self) -> None:
        """NEW: F6 / F7 / F8-off — stop the narration immediately."""
        self._story_pairs = []
        self.story_now = None
        self._story_dwell_until = 0.0
        self._pipe_i = -1
        self._pipe_entry = None
        self.packets.clear()

    def _stamp_uop_heat(self, name: str, now: float | None = None) -> None:
        """NEW: light tiles this µop strobes (F7 HOLD + F8 µop beat, both runtimes).

        Matches FPGA: EXECUTE only while a µop is active; END_* → COMPLETE.
        Prior engine glow is cleared so only the active strobe path stays lit.
        """
        if not name or name in ("-", "(waiting for µop)"):
            return
        t = time.monotonic() if now is None else now
        # Clear previous µop's engine/mem glow (FPGA: one strobe path at a time)
        for key in (
            "EXPR", "VAR", "FLOW", "PRINT", "GFX", "STR", "ARR", "FLOAT",
            "STORE", "KBD", "VIDEO", "ARBITER",
            "M_PROG", "M_VARS", "M_STACKS", "M_VRAM", "M_STR", "M_ARR",
            "M_ROM", "M_IO", "M_WORK", "PHY_VGA", "PHY_PS2", "PHY_SD", "SD",
            "S4", "S5",
        ):
            self._packet_stage_heat.pop(key, None)
        if name in ("END_STMT", "NEXT_STATEMENT", "HALT"):
            self._packet_stage_heat["S5"] = t
            self._packet_stage_heat["MICRO"] = t
            return
        self._packet_stage_heat["MICRO"] = t
        self._packet_stage_heat["S4"] = t  # EXECUTE — this µop only
        from runtime.sim_backend import _uop_arch_keys
        for key in _uop_arch_keys(name):
            self._packet_stage_heat[key] = t

    def _tick_story(self) -> None:
        """NEW: one narration beat — next µop goes on stage when the previous
        µop's dots have landed (or its dwell elapsed)."""
        now = time.monotonic()
        if self._pipe_i >= 0:
            return  # S1→S4 chase still running
        if self.packets.flight or self.packets.queue:
            return  # current µop's dots still flying
        if now < self._story_dwell_until:
            return
        if not self._story_pairs:
            if self.story_now:
                self._packet_stage_heat["S5"] = now  # statement COMPLETE
                self.story_now = None
            return
        name, upc = self._story_pairs.pop(0)
        self.story_now = (name, upc)
        # NEW: heat engines for THIS µop even when packet slots are exhausted
        # (SET: two EVALs used the dots; GFX_SET must still light µSEQ/EXPR)
        self._stamp_uop_heat(name, now)
        if self._story_data_left > 0 and _uop_packet_hops(name):
            self._story_data_left -= 1
            self.packets._start_story(name)  # bypass observe dedup on repeats
        else:
            self._story_dwell_until = now + STORY_UOP_MS / 1000.0

    def _sync_sd_window(self) -> None:
        """NEW: keep embedded microSD Text sized/placed with the SD block after zoom."""
        if "SD" not in self.blocks or not hasattr(self, "_sd_window"):
            return
        rect, _ = self.blocks["SD"]
        try:
            x0, y0, x1, y1 = self.canvas.coords(rect)
        except Exception:
            return
        # Hide when zoomed far out — unreadably small
        if self._zoom < 0.7:
            self.canvas.itemconfigure(self._sd_window, state="hidden")
            return
        self.canvas.itemconfigure(self._sd_window, state="normal")
        # Inset inside the SD block below the title row
        pad = max(4.0, 6.0 * self._zoom)
        title_h = max(14.0, 18.0 * self._zoom)
        wx = x0 + pad
        wy = y0 + title_h
        ww = max(20.0, (x1 - x0) - 2 * pad)
        wh = max(12.0, (y1 - y0) - title_h - pad)
        self.canvas.coords(self._sd_window, wx, wy)
        self.canvas.itemconfigure(self._sd_window, width=int(ww), height=int(wh))

    def _build(self) -> None:
        c = self.canvas
        c.create_text(
            self.WIDTH / 2, 22, text="JMR BASIC PROCESSOR \u2014 LIVE",
            font=tkfont.Font(family="Helvetica", size=15, weight="bold"),
            fill=PHOSPHOR, tags=("chrome",),
        )
        c.create_text(
            self.WIDTH / 2, 40,
            # NEW: this IS a CPU — a BASIC-native one (no assembly ISA)
            text="BASIC-native CPU — wheel zoom · shift-drag pan · Home reset · F7 µop-step",
            font=self.small_font, fill=TITLE_FG, tags=("chrome",),
        )

        # NEW: die outline around CORE + MEMORY (package floorplan feel)
        # NEW: bottom 655 (+100) — matches taller MEMORY rows + core
        c.create_rectangle(
            210, 55, 910, 655, outline="#5a8f5a", width=3,
            dash=(6, 4), tags=("die",),
        )
        c.create_text(
            225, 55, text="JMR BASIC DIE · XC7A100T",
            font=self.small_font, fill="#5a8f5a", tags=("die",), anchor="w",
        )

        # column 1: input path
        self._block("UART", 25, 70, 185, 130, "UART (HOST LINK)")
        self._block("CONSOLE", 25, 165, 185, 250, "CONSOLE / LINE EDITOR")
        self._block("TOKENIZER", 25, 285, 185, 370, "TOKENIZER")
        self._wire("UART", 105, 130, 105, 165)
        self._wire("CONSOLE", 105, 250, 105, 285)
        # NEW: Tokenizer → PCU (tokens feed the program image), L-shaped
        self._wire("TOKENIZER", 185, 327, 210, 327, 210, 137, 240, 137)

        # column 2: the processor core (3 engine rows — Kbd FIFO + Video)
        # NEW: box bottom 648 (+100) so engines fill the taller die
        c.create_rectangle(220, 60, 650, 648, outline="#3b6e3b", width=2)
        c.create_text(
            435, 74, text="BASIC PROCESSOR CORE", font=self.title_font,
            fill=PHOSPHOR,
        )
        self._block("PCU", 240, 90, 430, 185, "PROGRAM CONTROL UNIT")
        self._block("DISPATCH", 450, 90, 640, 185, "DISPATCH TABLE")
        # NEW: caption spells out "hardwired per BASIC keyword" (not a hidden CPU)
        self._block("MICRO", 240, 205, 640, 280, "MICROCODE — one routine per BASIC keyword")
        self._wire("DISPATCH", 430, 137, 450, 137)
        self._wire("MICRO", 545, 185, 545, 205)

        c.create_text(
            440, 300, text="EXECUTION ENGINES", font=self.title_font,
            fill=TITLE_FG,
        )
        # NEW: bh 92 fills core to ~648 (was 64 → empty band after +100 height)
        grid_x, grid_y, bw, bh, gap = 240, 312, 72, 92, 10
        for i, (key, label) in enumerate(self.ENGINES):
            rowi, coli = divmod(i, 5)
            x0 = grid_x + coli * (bw + gap)
            y0 = grid_y + rowi * (bh + gap)
            self._block(key, x0, y0, x0 + bw, y0 + bh, label)
        self._wire("MICRO2", 440, 280, 440, 312)

        # NEW: MEMORY ARBITER — Constitution single 64K port (engines never touch RAM)
        # Short title "ARB" — box is only 56 px wide; "MEM\nARBITER" spilled.
        self._block("ARBITER", 652, 200, 708, 320, "ARB")
        self.canvas.itemconfigure(self.blocks["ARBITER"][1], font=self.small_font)
        self._wire("MEM", 640, 260, 652, 260)

        # column 3: memory system — all 9 regions from docs/MEMORY_MAP.md
        # NEW: frame bottom 648 (+100); each row +11px so caption clears the bar
        c.create_rectangle(715, 60, 910, 648, outline="#3b6e3b", width=2)
        c.create_text(812, 74, text="MEMORY SYSTEM", font=self.title_font, fill=PHOSPHOR)
        # NEW: pitch/height 59 (was 48); bar at +45 (was +34) — text no longer clipped
        _mem_pitch, _mem_h, _mem_bar = 59, 59, 45
        memory_rows = [
            (key, label, 88 + i * _mem_pitch)
            for i, (key, label) in enumerate((
                ("M_ROM", "SYSTEM ROM 0000-1FFF"),
                ("M_PROG", "PROGRAM 2000-7FFF"),
                ("M_STR", "STRING SPACE 8000-9FFF"),
                ("M_STACKS", "STACKS A000-AFFF"),
                ("M_VRAM", "VIDEO B000-B3FF"),
                ("M_IO", "I/O REGS B400-B7FF"),
                ("M_WORK", "WORK RAM B800-BFFF"),
                ("M_ARR", "ARRAY RAM C000-EFFF"),
                ("M_VARS", "VARIABLES F000-FFFF"),
            ))
        ]
        for key, label, y0 in memory_rows:
            self._block(key, 722, y0, 900, y0 + _mem_h, label)
            self._bar(key, 732, y0 + _mem_bar, 158)
        self._wire("ARB_MEM", 708, 260, 722, 260)

        # column 4: video out, registers, variables, microSD catalog
        self._block("SCREEN", 920, 90, 1100, 175, "VIDEO OUT  64\u00d716", accent=True)
        self._block("REGS", 920, 190, 1100, 300, "REGISTERS", accent=True)
        self._block("WATCH", 920, 315, 1100, 420, "VARIABLES", accent=True)
        # SD / FAT32: lights up on SAVE/LOAD/OPEN; lists what is on the card.
        # NEW: bottom 630 aligns with taller die (was 530)
        self._block("SD", 920, 435, 1100, 630, "microSD / FAT32", accent=True)
        self.canvas.itemconfigure(self.blocks["SD"][1], font=self.small_font)
        self.sd_list = tk.Text(
            self.canvas, bg=BLOCK_IDLE, fg=VALUE_FG, bd=0, highlightthickness=0,
            font=self.small_font, wrap="none", cursor="arrow",
        )
        self.sd_list.configure(state="disabled")
        # NEW: keep window id so update() can reposition after zoom/pan
        # NEW: taller list to fill the extended SD box (was height 73)
        self._sd_window = self.canvas.create_window(
            925, 452, window=self.sd_list, anchor="nw", width=170, height=165
        )
        self._sd_list_text = ""
        self._wire("VIDEO", 900, 310, 920, 132)
        # NEW: Storage → PHY µSD (board pins) + Storage → SD catalog, both L-shaped
        self._wire("STORE", 516, 448, 516, 656, 717, 656, 717, 672)
        self._wire("SD", 516, 448, 516, 656, 1010, 656, 1010, 630)

        # BOARD CONNECTORS — real Nexys plugs (not abstract “pads”)
        c.create_text(
            25, 658, text="BOARD CONNECTORS — what plugs into the Nexys",
            font=self.title_font, fill=PHOSPHOR, anchor="w",
        )
        # NEW: taller boxes + plain-English titles (values set each frame)
        phy = [
            ("PHY_PS2", "Keyboard", 100),
            ("PHY_VGA", "VGA monitor", 260),
            ("PHY_UART", "PC console", 440),
            ("PHY_SD", "microSD card", 640),
            ("PHY_LED", "8-digit strip", 800),
            ("PHY_GPIO", "GPIO 8+4", 980),
        ]
        for key, label, x0 in phy:
            w = 110 if key == "PHY_GPIO" else 145
            self._block(key, x0, 672, x0 + w, 728, label)
            c.create_rectangle(
                x0 + 60, 652, x0 + 95, 672, fill="#3b6e3b", outline="#5a8f5a",
                tags=("pad",),
            )

        # bottom strip: instruction flow (+100 vs previous y)
        c.create_text(
            120, 740, text="INSTRUCTION FLOW", font=self.title_font, fill=PHOSPHOR,
            anchor="w",
        )
        x = 120
        for key, label in self.STAGES:
            self._block(key, x, 755, x + 150, 805, label)
            if key != "S5":
                self._wire("S_" + key, x + 150, 780, x + 180, 780)
            x += 180
        self.status_text = c.create_text(
            120, 830, text="", font=self.value_font, fill=VALUE_FG, anchor="w"
        )
        self.command_text = c.create_text(
            120, 852, text="", font=self.value_font, fill=ACCENT_FG, anchor="w"
        )
        self.sd_hint_text = c.create_text(
            120, 880, text="", font=self.small_font, fill=TITLE_FG, anchor="w"
        )
        # NEW: click-to-inspect affordance
        c.create_text(
            120, 902,
            text="click any box for live detail  ·  zoom in to see registers / µops / hex inside blocks",
            font=self.small_font, fill=TITLE_FG, anchor="w",
        )
        # NEW: teaching strip — BASIC line · keyword · µop · → engine
        self.teach_text = c.create_text(
            120, 920, text="", font=self.value_font, fill=PHOSPHOR, anchor="w",
        )
        # NEW: DATA caption — names the flying packet path (where the dot is going)
        self.data_caption = c.create_text(
            120, 944, text="", font=self.value_font, fill=ACCENT_FG, anchor="w",
        )
        # NEW: SYNTHESIS = bitstream honesty badge (FPGA-SIM only)
        self.synth_badge = c.create_text(
            self.WIDTH - 20, 22, text="", font=self.small_font,
            fill="#33AAFF", anchor="e",
        )

    # -- per-frame update --------------------------------------------------------

    def _set(self, key: str, text: str) -> None:
        self.canvas.itemconfigure(self.blocks[key][1], text=text)

    def _fpga_sim_live(self) -> bool:
        """NEW: FPGA-SIM has RTL STATUS/TRACE; BOARD is coarse flags only."""
        return self._runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and self._remote_stats is not None

    def _board_coarse(self) -> bool:
        """NEW: BOARD tether snapshot (running/waiting/halt/trap + log path)."""
        rs = self._remote_stats
        return (
            self._runtime in TETHER_RUNTIMES
            and rs is not None
            and bool(rs.get("board_coarse"))
        )

    @staticmethod
    def _format_digits_strip(digits: int) -> str:
        """NEW: match board 8-digit layout — left µPC, right err/state."""
        d = int(digits) & 0xFFFFFFFF
        return f"{(d >> 16) & 0xFFFF:04X}.{(d & 0xFFFF):04X}"

    def _gpio_lamp_text(self, m, remote_stats: dict | None) -> str:
        """8 OUT + 4 IN lamps for PHY_GPIO (PEEK 46304 / 46305)."""
        out_b = 0
        in_n = 0
        rs = remote_stats or {}
        if "gpio_out" in rs or "gpio_in" in rs:
            out_b = int(rs.get("gpio_out") or 0) & 0xFF
            in_n = int(rs.get("gpio_in") or 0) & 0x0F
        else:
            out_b = int(getattr(m.memory, "gpio_out", 0) or 0) & 0xFF
            in_n = int(getattr(m.memory, "gpio_in", 0) or 0) & 0x0F
        o = "".join("*" if (out_b & (1 << i)) else "-" for i in range(8))
        i = "".join("*" if (in_n & (1 << j)) else "-" for j in range(4))
        return f"O {o}\nI {i}"

    def _digits_value(self, m, remote_stats: dict | None) -> int:
        """NEW: STATUS digits= from FPGA-SIM/BOARD, or FM-equivalent for PYTHON."""
        if remote_stats is not None and "digits" in remote_stats:
            return int(remote_stats.get("digits") or 0)
        # Mirror rtl/debug/digit_status_encode.sv for the Architecture Monitor
        upc = int(getattr(m.registers, "micro_pc", 0) or 0) & 0xFFFF
        err = int(getattr(m.registers, "error_code", 0) or 0) & 0xFFFF
        name = getattr(m.pcu.status, "name", "") or ""
        if err:
            right = err
        elif name in ("ERROR", "TRAP"):
            right = 0x0004
        elif name == "WAITING_INPUT":
            right = 0x0002
        elif name == "RUNNING":
            right = 0x0001
        elif name == "HALTED":
            right = 0x0003
        else:
            right = 0x0000
        return (upc << 16) | right

    def _prog_machine(self):
        """NEW: program image for inspectors — SimBackend host on FPGA-SIM."""
        if self._fpga_sim_live() and self._remote_host is not None:
            return self._remote_host
        return self.machine

    def _remote_heat(self, key: str) -> float:
        """NEW: same wall-clock fade the diagram boxes use (FPGA-SIM TRACE)."""
        act = self._remote_activity
        if not act:
            return 0.0
        stamped = act.get(key)
        if stamped is None:
            return 0.0
        return max(0.0, min(1.0, 1.0 - (time.monotonic() - stamped) / 0.8))

    def _uops_for_arch_key(self, key: str) -> list[str]:
        """NEW: µops from the TRACE ring that light this box (engine/mem/phy)."""
        from runtime.sim_backend import _uop_arch_keys

        rs = self._remote_stats or {}
        ring = list(rs.get("uop_ring") or [])
        # Include the single last µop even if ring was drained empty this frame
        last = self._remote_uop or rs.get("last_uop")
        if last and last not in ring and last != "-":
            ring = ring + [str(last)]
        return [u for u in ring if key in _uop_arch_keys(u)]

    def _routine_for_upc(self, upc: int) -> tuple[int, str]:
        """Largest dispatch entry ≤ µPC (same ROM image FM + RTL share)."""
        best = 0
        name = "-"
        for tok, addr in self.machine.dispatch.items():
            if addr <= upc and addr >= best:
                best = addr
                name = token_name(tok)
        if best and best in self.monitor.routine_names:
            name = self.monitor.routine_names[best]
        return best, name

    def _context_snapshot(self) -> dict:
        """NEW: one live context block for every inspector (PYTHON or FPGA-SIM)."""
        mon = self.monitor
        if self._fpga_sim_live():
            rs = self._remote_stats or {}
            upc = int(rs.get("last_upc") or rs.get("upc") or 0)
            entry, keyword = self._routine_for_upc(upc) if upc else (0, "-")
            line_addr = int(rs.get("line_addr") or 0)
            tptr = int(rs.get("tptr") or 0)
            src, tokens = self._line_view_at(line_addr)
            acc = self._format_remote_acc(
                int(rs.get("acc_kind") or 0), int(rs.get("acc") or 0),
            )
            return {
                "runtime": "FPGA-SIM",
                "status": self._pcu_status_label(rs),
                "upc": upc,
                "entry": entry,
                "keyword": keyword,
                "line_addr": line_addr,
                "tptr": tptr,
                "src": src,
                "tokens": tokens,
                "uop": self._remote_uop or rs.get("last_uop") or "-",
                "acc": acc,
                "host_line": rs.get("last_host_line") or "",
                "ring": list(rs.get("uop_ring") or []),
                "watch": list(rs.get("watch") or []),
                "lines": int(rs.get("lines") or 0),
                "program_bytes": int(rs.get("program_bytes") or 0),
                "scalars": int(rs.get("scalars") or 0),
                "cmd": mon.last_command,
            }
        # PYTHON — live FM
        m = self.machine
        r = m.registers
        src, tokens = self._current_line_view()
        acc_v = r.accumulator
        if acc_v.is_string:
            if acc_v.has_string_descriptor:
                acc = f"S@{acc_v.string_pointer:#06x}/{acc_v.string_length}"
            else:
                acc = repr(acc_v.text)
        else:
            acc = str(acc_v.integer if acc_v.is_integer else acc_v.single)
        return {
            "runtime": "PYTHON",
            "status": m.pcu.status.name,
            "upc": r.micro_pc,
            "entry": r.statement_entry,
            "keyword": mon.current_routine(),
            "line_addr": r.line_address,
            "tptr": r.token_pointer,
            "src": src,
            "tokens": tokens,
            "uop": mon.last_micro_op,
            "acc": acc,
            "host_line": mon.last_command or m.console.buffer,
            "ring": [],
            "watch": [f"{n} = {v}" for n, v in m.variables.items()[:24]],
            "lines": len(list(m.program.lines())),
            "program_bytes": m.program.bytes_used,
            "scalars": len(m.variables.items()),
            "cmd": mon.last_command,
            "cond": r.condition,
            "tmp": r.temporary,
            "name0": r.name0,
            "name1": r.name1,
            "dispatch": mon.last_dispatch,
        }

    def _format_context_block(self, cx: dict) -> str:
        """Shared 'what is the core doing right now' block for inspectors."""
        return (
            f"runtime:  {cx['runtime']}   status: {cx['status']}\n"
            f"BASIC:    {cx['src']}\n"
            f"keyword:  {cx['keyword']}   entry {cx['entry']:#06x}   "
            f"µPC {cx['upc']:#06x}\n"
            f"µop:      {cx['uop']}\n"
            f"ACC:      {cx['acc']}\n"
        )

    def _heat_of(self, key: str) -> float:
        """Heat for inspectors — TRACE wall-clock on FPGA-SIM, FM cycles on PYTHON."""
        if self._fpga_sim_live():
            return self._remote_heat(key)
        return self.monitor.heat(key, self.machine.cycles.total)

    def _format_remote_acc(self, kind: int, data: int) -> str:
        """Decode STATUS acc_kind/acc for REGS box + inspector."""
        ch = chr(kind) if 32 <= kind < 127 else "?"
        if kind == ord("I"):
            word = data & 0xFFFF
            value = word - 0x10000 if word & 0x8000 else word
            return f"I {value}"
        if kind == ord("F"):
            try:
                from functional_model.values import Value

                return f"F {Value.of_single_bits(data & 0xFFFFFFFF).single}"
            except Exception:
                return f"F @{data:#010x}"
        if kind in (ord("S"), ord("L")):
            return f"{ch} @{data:#010x}"
        return f"{ch} @{data:#010x}"

    def _decorate_pcu_status(self, base: str) -> str:
        """NEW: append pace so F7/F8 never look like free-running RUNNING.

        Same labels on PYTHON and FPGA-SIM: RUNNING · F7 HOLD / · F8 SLOW.
        """
        pace = getattr(self, "pace_mode", "RUN")
        if pace == "F7":
            return f"{base} · F7 HOLD"
        if pace == "F8":
            return f"{base} · F8 SLOW"
        return base

    def _pcu_status_label(self, rs: dict) -> str:
        if rs.get("trap"):
            base = "TRAP"
        elif rs.get("waiting"):
            base = "WAITING"
        elif rs.get("halted"):
            base = "HALTED"
        elif rs.get("running"):
            base = "RUNNING"
        else:
            base = "IDLE"
        return self._decorate_pcu_status(base)

    def _pcu_status_from_fm(self, status) -> str:
        """NEW: FM Status → same short labels as FPGA-SIM STATUS."""
        name = getattr(status, "name", str(status))
        if name == "WAITING_INPUT":
            base = "WAITING"
        elif name == "ERROR":
            base = "ERROR"
        else:
            base = name  # RUNNING / HALTED / IDLE
        return self._decorate_pcu_status(base)

    def _line_view_at(self, line_addr: int) -> tuple[str, str]:
        """Detokenize BASIC line from host program image at RTL line_addr."""
        m = self._prog_machine()
        try:
            if not line_addr:
                return "(idle)", "-"
            if line_addr >= mm.PROGRAM_BASE and line_addr < mm.PROGRAM_TOP:
                rec = m.program.record_at(line_addr)
                raw = bytes(m.memory.read_block(rec.tokens_address, rec.length))
                return f"{rec.number} {detokenize(raw)}", raw.hex(" ").upper()
            # Direct statement buffer
            base = mm.DIRECT_STATEMENT_BUFFER
            length = m.memory.read(base + 2)
            if length == 0:
                return "(direct / idle)", "-"
            raw = bytes(m.memory.read_block(base + mm.LINE_HEADER_SIZE, length))
            return f"(direct) {detokenize(raw)}", raw.hex(" ").upper()
        except Exception as exc:
            return f"(error: {exc})", "-"

    def _line_view_by_number(self, number: int) -> tuple[str, str]:
        """Detokenize a BASIC line by its line number.

        `?UL ERROR IN 120` names the line, not its address, and by the time the
        error is on the glass the PCU registers have moved on.
        """
        m = self._prog_machine()
        try:
            rec = m.program.find(int(number))
            if rec is None:
                return f"(line {number} not in the program)", "-"
            raw = bytes(m.memory.read_block(rec.tokens_address, rec.length))
            return f"{rec.number} {detokenize(raw)}", raw.hex(" ").upper()
        except Exception as exc:
            return f"(error: {exc})", "-"

    def _engine_for_uop(self, uop: str) -> str:
        """First engine box lit by this µop (for teach strip arrow)."""
        if not uop or uop in ("-", "(waiting for µop)"):
            return "-"
        if uop.startswith("PRINT") or uop == "CLS":
            return "Print"
        if uop.startswith("INPUT"):
            return "Kbd"
        if uop.startswith("FILE") or uop in ("SAVE", "LOAD"):
            return "Storage"
        if uop.startswith("GFX"):
            return "µSEQ/EXPR"
        if uop == "EVAL":
            return "Expression"
        if uop in ("READ_VAR_NAME", "STORE_VAR", "CLEAR_NAME", "ZERO_VARS"):
            return "Variable"
        if uop in ("READ_ARRAY_NAME", "DIM_ARRAY", "DIM_INIT", "DIM_BOUND"):
            return "Array"
        if uop in ("GOTO_ACC", "GOSUB_ACC", "ON_BRANCH", "DO_RETURN", "FOR_BEGIN",
                   "NEXT_ITERATION", "READ_DATA", "RESTORE_ACC"):
            return "Flow"
        if uop in ("POKE", "PEEK"):
            return "Expression"
        return "Micro"

    def _teach_strip(self, rs: dict | None, remote_uop: str | None) -> str:
        """Always-visible: BASIC line · keyword · µop · → engine."""
        if not rs:
            return ""
        line_addr = int(rs.get("line_addr") or 0)
        upc = int(rs.get("last_upc") or rs.get("upc") or 0)
        # NEW: during the F8 story, the strip names the narrated µop
        snar = self._story_uop_upc()
        if snar:
            remote_uop = snar[0]
            upc = int(snar[1]) or upc
        elif rs.get("waiting"):
            # NEW: INPUT wait — stalled µop is INPUT_LINE @ live µPC (the last
            # RETIRED µop is the previous statement's END_STMT: one behind)
            remote_uop = "INPUT_LINE"
            upc = int(rs.get("upc") or upc)
        src, _ = self._line_view_at(line_addr)
        _entry, keyword = self._routine_for_upc(upc) if upc else (0, "-")
        uop = remote_uop or rs.get("last_uop") or "-"
        eng = self._engine_for_uop(str(uop))
        return f"BASIC {src}  ·  keyword {keyword}  ·  µop {uop}  ·  → {eng}"

    def update(self, *, runtime: str = "PYTHON", remote_screen: str | None = None,
               remote_activity: dict[str, float] | None = None,
               remote_uop: str | None = None,
               remote_stats: dict | None = None,
               remote_host=None, kbd_last_t: float = 0.0) -> None:
        m, mon = self.machine, self.monitor
        now = m.cycles.total
        # NEW: stash remote snapshot early so box captions + helpers see it
        self._runtime = runtime
        self._remote_uop = remote_uop
        self._remote_screen = remote_screen
        self._remote_stats = remote_stats
        self._remote_activity = remote_activity
        self._remote_host = remote_host
        # NEW V1.7.6: Keyboard-block heat — newest evidence wins between the
        # GUI's own keystrokes and the board's K-line stamp; monotonic so a
        # stale feeder can never regress live heat.
        try:
            board_kbd = float((remote_stats or {}).get("kbd_last_t") or 0.0)
        except (TypeError, ValueError):
            board_kbd = 0.0
        self._kbd_stamp = max(
            getattr(self, "_kbd_stamp", 0.0), float(kbd_last_t or 0.0), board_kbd
        )
        # NEW: F7 press pulse — clear the name dedups so this press re-flies
        # the dots and re-stamps the PCU→DISPATCH→MICRO→engine heat even when
        # the stepped µop has the same NAME as the previous one (EVAL loops).
        if self.step_flash and not (self._story_pairs or self.story_now):
            self.step_flash = False
            self._path_uop = None
            self.packets._last_uop = None

        # activity lighting (machine-cycle heat, not wall-clock)
        # BOARD: no µop stream — keep the die dark (don't reuse stale FM heat).
        # NEW: SIM sends wall-clock µop activity stamps (remote_activity) — the
        # FM machine is idle there, so mon.heat() left the core dark.
        if runtime in TETHER_RUNTIMES:

            def heat_of(key: str) -> float:
                # NEW V1.7.2: V-line lights PCU/MICRO while silicon runs — still
                # no TRACE, so engines stay dark (same honesty as JS BOARD).
                # V1.7.6: Keyboard blinks on real keystrokes — deliberately
                # BEFORE the board_coarse gate (GUI-side keys are evidence even
                # on an old bitstream; K-lines add board-keyboard evidence).
                if key == "PHY_PS2":
                    if not self._kbd_stamp:
                        return 0.0
                    return max(
                        0.0,
                        min(1.0, 1.0 - (time.monotonic() - self._kbd_stamp) / 0.8),
                    )
                rs = remote_stats or {}
                if rs.get("board_coarse"):
                    return 0.0
                if key == "PCU":
                    if rs.get("trap"):
                        return 1.0
                    if rs.get("running") or rs.get("waiting"):
                        return 0.85
                    return 0.2
                if key == "MICRO" and rs.get("running"):
                    return 0.55
                if key in ("PHY_UART", "UART"):
                    return 0.35
                return 0.0
        elif runtime != "PYTHON" and remote_activity is not None:
            wall = time.monotonic()
            # NEW: on µop change, force-heat PCU → DISPATCH → MICRO → engine path
            act = dict(remote_activity)
            if runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and remote_uop and remote_uop != self._path_uop:
                self._path_uop = remote_uop
                for key in ("PCU", "DISPATCH", "MICRO"):
                    act[key] = wall
                # NEW: under F8/F7 do not flash S1–S4 together — pipeline chase
                # teaches them in order; full-speed still lights the strip.
                if not self.packets_enabled:
                    for key in ("S1", "S2", "S3", "S4"):
                        act[key] = wall
                # engine keys from last µop (same map as sim_backend._uop_arch_keys)
                from runtime.sim_backend import _uop_arch_keys

                for key in _uop_arch_keys(remote_uop):
                    act[key] = wall
                act["ARBITER"] = wall  # NEW: every engine mem access crosses arbiter
            # V1.7.6: Keyboard-block heat from real keystrokes (same wall-clock
            # domain as the µop stamps; newest wins).
            if self._kbd_stamp:
                act["PHY_PS2"] = max(act.get("PHY_PS2", 0.0), self._kbd_stamp)
            remote_activity = act
            self._remote_activity = remote_activity  # NEW: inspectors see path heat too

            def heat_of(key: str) -> float:
                stamped = remote_activity.get(key)
                if stamped is None:
                    return 0.0
                return max(0.0, min(1.0, 1.0 - (wall - stamped) / 0.8))
        else:

            def heat_of(key: str) -> float:
                return mon.heat(key, now)

        # NEW: story dots light the blocks they touch, so block flashes stay in
        # sync with the flying dot instead of the (already finished) execution
        wall_now = time.monotonic()

        # NEW: F7 HOLD / F8 µop beat — heat only what the FPGA is doing NOW.
        # During S1–S3 chase: no EXECUTE / no engines (decode only).
        # During µop walk: story_now only. F7: held µop. Never stamp from a
        # queued-but-not-yet-active µop (that kept EXECUTE almost always on).
        if self.packets_enabled:
            if self._pipe_i >= 0:
                pass  # FETCH/DECODE/LOAD owns the strip
            elif self.story_now:
                self._stamp_uop_heat(self.story_now[0], wall_now)
            elif self.pace_mode == "F7":
                teach_uop = None
                if runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM"):
                    teach_uop = remote_uop or (remote_stats or {}).get("last_uop")
                    if (remote_stats or {}).get("waiting"):
                        teach_uop = "INPUT_LINE"
                else:
                    teach_uop = mon.last_micro_op
                if teach_uop:
                    self._stamp_uop_heat(str(teach_uop), wall_now)

        def _packet_glow(key: str) -> float:
            stamped = self._packet_stage_heat.get(key)
            if stamped is None:
                return 0.0
            return max(0.0, min(1.0, 1.0 - (wall_now - stamped) / 0.7))

        # NEW: while a statement story plays, live heat is stale (the statement
        # already ran; PYTHON cycle-heat is even frozen hot during the hold) —
        # paint blocks/wires from the narration only, so light == dot.
        story_live_off = bool(
            self.packets_enabled and (self._story_pairs or self.story_now)
        )

        def live_of(key: str) -> float:
            return 0.0 if story_live_off else heat_of(key)

        for key, (rect, _value) in self.blocks.items():
            self.canvas.itemconfigure(
                rect,
                fill=_blend(BLOCK_ACTIVE, BLOCK_IDLE,
                            max(live_of(key), _packet_glow(key))),
            )
        # NEW: the embedded SD list flashes with its block
        self.sd_list.configure(
            bg=_blend(BLOCK_ACTIVE, BLOCK_IDLE,
                      max(live_of("SD"), _packet_glow("SD")))
        )
        self._sync_sd_window()
        for line, key in self.wires:
            if key.startswith("S_"):
                key = key[2:]
            elif key == "MICRO2":
                key = "MICRO"
            elif key == "ARB_MEM":
                key = "ARBITER"
            if key == "MEM":  # the core<->memory bus: any region counts
                heat = max(
                    max(live_of("ARBITER"), _packet_glow("ARBITER")),
                    max(max(live_of(k), _packet_glow(k))
                        for k in ("M_PROG", "M_VARS", "M_STACKS", "M_VRAM",
                                  "M_STR", "M_ARR", "M_ROM", "M_IO", "M_WORK")),
                )
            else:
                heat = max(live_of(key), _packet_glow(key))
            self.canvas.itemconfigure(
                line, fill=_blend(PHOSPHOR, WIRE_IDLE, heat)
            )

        registers = m.registers
        self._set("UART", f"rx {len(m.uart.rx):>3}  tx {len(m.uart.tx):>3}")
        buffer = m.console.buffer[-16:]
        # NEW: board connector captions (plain English — not “idle” green boxes)
        dig_s = self._format_digits_strip(self._digits_value(m, remote_stats))
        gpio_s = self._gpio_lamp_text(m, remote_stats)
        if runtime == "PYTHON":
            self._set("PHY_PS2", "sim only\n(no board)")
            self._set("PHY_VGA", "sim glass\n64×16")
            self._set("PHY_UART", "sim only\n(no USB)")
            self._set("PHY_SD", "card.img\nlocal file")
            self._set("PHY_LED", f"{dig_s}\nµPC|state")
            self._set("PHY_GPIO", gpio_s)
        else:
            self._set("PHY_PS2", "USB kbd\n→ FIFO")
            self._set("PHY_VGA", "monitor\nscanout")
            self._set("PHY_UART", "UART link\nto PC")
            self._set("PHY_SD", "SD card\nSPI FAT32")
            self._set("PHY_LED", f"{dig_s}\nµPC|state")
            self._set("PHY_GPIO", gpio_s)
        if runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM"):
            self._set("PHY_PS2", "GUI keys\n→ RTL FIFO")
            self._set("PHY_VGA", "simulated\nscanout")
            self._set("PHY_UART", "simulator\nprocess link")
            self._set("PHY_SD", "card.img\nlocal file")
        if runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and remote_stats is not None:
            # NEW: live host line from SimBackend snapshot
            host = (remote_stats.get("last_host_line") or "")[-24:]
            self._set("CONSOLE", f"HOST: {host!r}" if host else "HOST line: ''")
            self._set("TOKENIZER", "RTL tokenizer")
        elif runtime in TETHER_RUNTIMES and remote_stats is not None:
            host = (remote_stats.get("last_host_line") or "")[-24:]
            self._set("CONSOLE", f"HOST: {host!r}" if host else "HOST line: ''")
            self._set("TOKENIZER", "RTL tokenizer")
        elif runtime != "PYTHON":
            self._set("CONSOLE", f"HOST line: {buffer!r}" if buffer else "HOST line: ''")
            self._set("TOKENIZER", f"HOST {mon.last_tokens}")
        else:
            self._set("CONSOLE", f"line: {buffer!r}" if buffer else "line: ''")
            self._set("TOKENIZER", f"{mon.last_tokens}")
        if runtime == "PYTHON":
            # NEW: same short status labels as FPGA-SIM (+ F7 HOLD / F8 STORY)
            pcu_st = self._pcu_status_from_fm(m.pcu.status)
            self._set(
                "PCU",
                f"{pcu_st}\nLINE {registers.line_number}\n"
                f"TPTR {registers.token_pointer:#06x}",
            )
            self._set("DISPATCH", mon.last_dispatch)
            # NEW: while the F8 story plays, MICRO box mirrors the narrated µop
            # (live µPC/op sit at END_STMT — one step ahead of the dots)
            snar = self._story_uop_upc()
            box_upc = snar[1] if snar else registers.micro_pc
            box_uop = snar[0] if snar else mon.last_micro_op
            box_routine = (
                self._routine_for_upc(box_upc)[1] if snar else mon.current_routine()
            )
            self._set(
                "MICRO",
                f"\u00b5PC {box_upc:#06x}   routine: {box_routine}"
                f"   op: {box_uop}",
            )
            # NEW: semantic zoom — richer PCU / MICRO when zoomed in
            if self._lod("PCU"):
                self._set(
                    "PCU",
                    f"{pcu_st}\nLINE {registers.line_number}\n"
                    f"TPTR {registers.token_pointer:#06x}\n"
                    f"entry {registers.statement_entry:#06x}\n"
                    f"{mon.last_command[:28] or '(idle)'}",
                )
            if self._lod("MICRO"):
                self._set(
                    "MICRO",
                    f"µPC {box_upc:#06x}  {box_routine}\n"
                    f"→ {box_uop}\n"
                    f"(click for full µop list)",
                )
        elif runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and remote_stats is not None:
            # NEW: live RTL STATUS/TRACE snapshot (same fields as open Inspectors)
            rs = remote_stats
            upc = int(rs.get("last_upc") or rs.get("upc") or 0)
            line_addr = int(rs.get("line_addr") or 0)
            tptr = int(rs.get("tptr") or 0)
            status = self._pcu_status_label(rs)
            src, _ = self._line_view_at(line_addr)
            # Shorten for box
            src_short = src if len(src) <= 28 else src[:25] + "…"
            self._set(
                "PCU",
                f"{status}\n{src_short}\n"
                f"@{line_addr:#06x} TPTR {tptr:#06x}",
            )
            # NEW: while the F8 story plays, DISPATCH/MICRO mirror the narrated
            # µop (live RTL µPC is parked at the end of the statement)
            snar = self._story_uop_upc()
            if snar:
                uop = snar[0]
                upc = int(snar[1])
            elif rs.get("waiting"):
                # NEW: parked at an INPUT wait — the stalled µop is INPUT_LINE
                # at the live STATUS µPC.  The last RETIRED µop is the previous
                # statement's END_STMT, so the box read one statement behind
                # (PYTHON shows INPUT_LINE here: its FM re-attempts the stall).
                uop = "INPUT_LINE"
                upc = int(rs.get("upc") or upc)
            else:
                uop = remote_uop or rs.get("last_uop") or "-"
            entry, keyword = self._routine_for_upc(upc) if upc else (0, "-")
            self._set(
                "DISPATCH",
                f"{keyword} → {entry:#06x}" if entry else "DISPATCH (idle)",
            )
            self._set(
                "MICRO",
                f"µPC {upc:#06x}  {keyword}\nop: {uop}",
            )
            if self._lod("PCU"):
                self._set(
                    "PCU",
                    f"{status}\n{src_short}\n"
                    f"@{line_addr:#06x}\nTPTR {tptr:#06x}",
                )
            if self._lod("MICRO"):
                self._set(
                    "MICRO",
                    f"µPC {upc:#06x}  {keyword}\n→ {uop}\n(click for µop list)",
                )
        else:
            # BOARD: coarse tether STATUS, or V1.7.2 V-line (no µop TRACE)
            rs = remote_stats or {}
            if rs.get("board_coarse"):
                st = self._pcu_status_label(rs)
                host = (rs.get("last_host_line") or "")[-28:]
                log = Path(rs["trace_path"]).name if rs.get("trace_path") else "session_*_BOARD.log"
                self._set(
                    "PCU",
                    f"{st}\nBOARD tether\n"
                    f"{('HOST: ' + host) if host else '(no host line)'}",
                )
                self._set(
                    "DISPATCH",
                    "no µop stream\n(use FPGA-SIM)",
                )
                self._set(
                    "MICRO",
                    f"flight log\n{log}\n(not µop TRACE)",
                )
                if self._lod("PCU"):
                    self._set(
                        "PCU",
                        f"{st}\nBOARD USB-UART\n"
                        f"run={int(rs.get('running', 0))} "
                        f"wait={int(rs.get('waiting', 0))}\n"
                        f"halt={int(rs.get('halted', 0))} "
                        f"trap={int(rs.get('trap', 0))}",
                    )
            else:
                # NEW V1.7.2: JS-style V-line — live µPC + line, no TRACE firehose
                st = self._pcu_status_label(rs)
                upc = int(rs.get("last_upc") or rs.get("upc") or 0)
                line_addr = int(rs.get("line_addr") or 0)
                src, _ = self._line_view_at(line_addr)
                src_short = src if len(src) <= 28 else src[:25] + "…"
                entry, keyword = self._routine_for_upc(upc) if upc else (0, "-")
                self._set(
                    "PCU",
                    f"{st}\n{src_short}\n"
                    f"@{line_addr:#06x}",
                )
                self._set(
                    "DISPATCH",
                    f"{keyword} → {entry:#06x}" if entry else "V-line\n(no TRACE)",
                )
                self._set(
                    "MICRO",
                    f"µPC {upc:#06x}  {keyword}\nV-line (not TRACE)",
                )
                if self._lod("PCU"):
                    self._set(
                        "PCU",
                        f"{st}\n{src_short}\n"
                        f"@{line_addr:#06x}\n"
                        f"µPC {upc:#06x}",
                    )

        accumulator = registers.accumulator
        if accumulator.is_string:
            if accumulator.has_string_descriptor:
                acc = f"S@{accumulator.string_pointer:#06x}/{accumulator.string_length}"
            else:
                acc = accumulator.text
        else:
            acc = accumulator.integer if accumulator.is_integer else accumulator.single
        if runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and remote_stats is not None:
            # NEW: ACC from STATUS?
            acc_s = self._format_remote_acc(
                int(remote_stats.get("acc_kind") or 0),
                int(remote_stats.get("acc") or 0),
            )
            self._set("REGS", f"ACC  {acc_s}\n(RTL STATUS)")
            self._set("UART", "tether\n(host link)")
        elif runtime in TETHER_RUNTIMES and remote_stats is not None:
            st = self._pcu_status_label(remote_stats)
            baud = int(remote_stats.get("uart_baud") or 115200)
            if remote_stats.get("board_coarse"):
                self._set("REGS", f"{st}\n(no ACC on UART)")
                self._set("UART", f"tether\n{baud} 8N1")
            else:
                upc = int(remote_stats.get("last_upc") or remote_stats.get("upc") or 0)
                self._set("REGS", f"{st}\nµPC {upc:#06x}\n(V-line)")
                self._set("UART", f"tether\n{baud} 8N1")
        elif runtime != "PYTHON":
            # NEW: FM register file is idle on BOARD — don't lie
            self._set("REGS", "RTL regs\n(see TRACE / µop)")
            self._set("UART", "tether\n(host link)")
        else:
            # NEW: register cells + change-flash when zoomed (RISC-V visualizer style)
            reg_map = {
                "ACC": str(acc),
                "COND": "T" if registers.condition else "F",
                "TMP": str(registers.temporary),
                "NAME": (
                    f"{chr(registers.name0) if registers.name0 else '-'}"
                    f"{chr(registers.name1) if registers.name1 else ''}"
                ),
            }
            now_wall = time.monotonic()
            for rk, rv in reg_map.items():
                prev = self._prev_reg_vals.get(rk)
                if prev is not None and prev != rv:
                    self._reg_flash_until[rk] = now_wall + 0.5
                self._prev_reg_vals[rk] = rv
            if self._lod("REGS"):
                parts = []
                for rk, rv in reg_map.items():
                    flash = now_wall < self._reg_flash_until.get(rk, 0)
                    mark = "*" if flash else " "
                    parts.append(f"{mark}{rk:<4} {rv}")
                self._set("REGS", "\n".join(parts))
            else:
                self._set(
                    "REGS",
                    f"ACC  {acc}\nCOND {'T' if registers.condition else 'F'}"
                    f"   TMP {registers.temporary}\n"
                    f"NAME {reg_map['NAME']}",
                )
            # Flash the REGS box outline briefly when any reg changed
            if any(now_wall < t for t in self._reg_flash_until.values()):
                self.canvas.itemconfigure(
                    self.blocks["REGS"][0], outline=PHOSPHOR_HI, width=2
                )
            elif self.inspect_key != "REGS":
                self.canvas.itemconfigure(
                    self.blocks["REGS"][0], outline=BLOCK_OUTLINE, width=1
                )

        variables = m.variables.items()[:4]
        if runtime != "PYTHON" and remote_stats is not None:
            # NEW: FPGA-SIM vars live in RTL Variable Memory — decoded NAME = value
            watch_names = remote_stats.get("watch") or []
            lines_n = remote_stats.get("lines", 0)
            if watch_names:
                watch = "\n".join(watch_names[:6])
            elif lines_n:
                watch = f"{lines_n} lines loaded\n(vars in RTL)"
            else:
                watch = "(none)"
        else:
            watch = "\n".join(f"{name:<3}= {value}" for name, value in variables)
            if not watch:
                watch = "(none)"
        self._set("WATCH", watch)

        # NEW: FPGA-SIM engine boxes show last TRACE strobe (matches open inspector)
        if runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and remote_stats is not None:
            from runtime.sim_backend import _uop_arch_keys

            ring = list(remote_stats.get("uop_ring") or [])
            if remote_uop and remote_uop != "-":
                ring = ring + [remote_uop]
            for eng_key, _label in self.ENGINES:
                hits = [u for u in ring if eng_key in _uop_arch_keys(u)]
                if hits and self._remote_heat(eng_key) > 0.05:
                    self._set(eng_key, hits[-1][:10])
                else:
                    self._set(eng_key, "")

        if runtime != "PYTHON" and remote_screen is not None:
            # NEW: VIDEO OUT mirrors active SIM/BOARD glass (shared catalog below)
            lines = [ln.rstrip() for ln in remote_screen.split("\n") if ln.strip()]
            preview = "\n".join(lines[:3]) if lines else "(blank)"
            self._set("SCREEN", f"{runtime} glass\n{preview[:60]}")
        else:
            cursor = m.video.cursor
            self._set("SCREEN", f"cursor {cursor // 64},{cursor % 64}")

        # microSD / FAT32 — one shared card.img for every runtime
        self._set_sd(self._storage_panel_text(m, runtime=runtime))

        # memory panel — NEW: FPGA-SIM uses RTL peeks (remote_stats), not idle FM
        if runtime != "PYTHON" and remote_stats is not None:
            program_bytes = int(remote_stats.get("program_bytes", 0))
            count = int(remote_stats.get("scalars", 0))
            for_depth = int(remote_stats.get("for_depth", 0))
            gosub_depth = int(remote_stats.get("gosub_depth", 0))
            string_used = int(remote_stats.get("string_used", 0))
        else:
            program_bytes = m.program.bytes_used
            count = len(m.variables.items())
            state = m.state()
            for_depth = state["for_depth"]
            gosub_depth = state["gosub_depth"]
            string_used = m.strings.bytes_used
        # NEW: captions carry the cap and the percentage, not just the count —
        # the bar shows a ratio but cannot be read as a number.
        self._set("M_PROG", _cap(program_bytes, mm.PROGRAM_SIZE, " B"))
        self._set_bar("M_PROG", program_bytes / mm.PROGRAM_SIZE)
        self._set("M_VARS", _cap(count, mm.SCALAR_SLOT_COUNT) + " scalars")
        self._set_bar("M_VARS", count / mm.SCALAR_SLOT_COUNT)
        self._set(
            "M_STACKS",
            f"FOR {_cap(for_depth, mm.FOR_STACK_DEPTH)}\n"
            f"GOSUB {_cap(gosub_depth, mm.GOSUB_STACK_DEPTH)}",
        )
        self._set_bar(
            "M_STACKS",
            max(for_depth / mm.FOR_STACK_DEPTH, gosub_depth / mm.GOSUB_STACK_DEPTH),
        )
        self._set("M_VRAM", f"{mm.VRAM_BASE:#06x}  {mm.VRAM_SIZE} B")
        self._set_bar("M_VRAM", heat_of("M_VRAM"))
        string_size = mm.STRING_TOP - mm.STRING_BASE + 1
        self._set("M_STR", _cap(string_used, string_size, " B"))
        self._set_bar("M_STR", string_used / string_size if string_size else 0)
        # Regions without live fill meters — show map labels / heat only
        self._set("M_ROM", "dispatch+ucode")
        self._set_bar("M_ROM", heat_of("M_ROM"))
        self._set("M_IO", "UART/KBD/cursor")
        self._set_bar("M_IO", heat_of("M_IO"))
        self._set("M_WORK", "buffers+sysvars")
        self._set_bar("M_WORK", heat_of("M_WORK"))
        self._set("M_ARR", "array RAM")
        self._set_bar("M_ARR", heat_of("M_ARR"))
        # NEW: arbiter caption + semantic-zoom hex row for memory regions
        self._set("ARBITER", "64K" if not self._lod("ARBITER") else "→RAM")
        if self._lod("M_PROG") or self._lod("M_VARS") or self._lod("M_VRAM"):
            hex_map = {}
            if runtime != "PYTHON" and remote_stats is not None:
                hex_map = remote_stats.get("region_hex") or {}
            for mk in ("M_PROG", "M_VARS", "M_VRAM", "M_STR", "M_ARR"):
                if not self._lod(mk):
                    continue
                row = ""
                if mk in hex_map:
                    raw_h = hex_map[mk]
                    if isinstance(raw_h, list):
                        row = " ".join(str(x) for x in raw_h[:1])[:42]
                    else:
                        row = str(raw_h).replace("\n", " ")[:42]
                elif runtime == "PYTHON" and mk in self.MEMORY_BASES:
                    base, n = self.MEMORY_BASES[mk]
                    try:
                        raw = bytes(m.memory[base + i] for i in range(min(16, n)))
                        row = raw.hex(" ")
                    except Exception:
                        row = ""
                if row:
                    # Keep the usage caption on line 1; hex on line 2
                    cur = ""
                    try:
                        cur = self.canvas.itemcget(self.blocks[mk][1], "text")
                    except Exception:
                        pass
                    first = (cur.split("\n")[0] if cur else mk)
                    self._set(mk, f"{first}\n{row}")

        stmt_cyc = mon.last_statement_cycles
        state = m.state()
        pace = getattr(self, "pace_mode", "RUN")
        if runtime == "PYTHON":
            pcu_st = self._pcu_status_from_fm(m.pcu.status)
            status = (
                f"{pcu_st}   stmts {mon.statements}"
                f"   µPC {registers.micro_pc:#06x}"
                f"   stmt {stmt_cyc:,} cyc"
                f"   total {state['cycles']:,} cyc"
                f"   FPGA ~{state['ms_at_100mhz']:.3f} ms @ 100 MHz"
            )
        else:
            lines_n = (remote_stats or {}).get("lines", 0)
            upc = int((remote_stats or {}).get("last_upc") or (remote_stats or {}).get("upc") or 0)
            # NEW: same pace/status wording as the BASIC computer badge
            if runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and remote_stats is not None:
                pcu_st = self._pcu_status_label(remote_stats)
            elif runtime in TETHER_RUNTIMES and remote_stats is not None and remote_stats.get("board_coarse"):
                pcu_st = self._pcu_status_label(remote_stats)
            else:
                pcu_st = pace
            status = (
                f"{pcu_st}  ·  RUNTIME {runtime}"
                f"  ·  prog {program_bytes} B / {lines_n} lines"
                f"  ·  str {string_used} B  ·  {count} vars"
            )
            if runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and upc:
                status += f"  ·  µPC {upc:#06x}"
            if runtime in TETHER_RUNTIMES and remote_stats is not None:
                if remote_stats.get("board_coarse"):
                    status += "  ·  coarse STATUS (no µop TRACE)"
                else:
                    status += f"  ·  V-line µPC {upc:#06x}"
        # A crash should be legible from the strip, not only from the digits.
        code, err_line, label = self._fault_state()
        if label:
            where = f" IN {err_line}" if err_line else ""
            # V1.7.6: name the pinned resource with zero clicks (BOARD at-fault
            # pull; empty string when no pool was near its wall).
            pinned = str((remote_stats or {}).get("board_fault_resource") or "")
            at_fault = f"  ·  at fault: {pinned}" if pinned else ""
            status = (
                f"!! ?{code} ERROR{where} — {_error_meaning(code)}"
                f"{at_fault}  ·  {status}  ·  click PCU for the post-mortem"
            )
        self.canvas.itemconfigure(self.status_text, text=status)
        self.canvas.itemconfigure(
            self.command_text,
            text=f"last command: {mon.last_command[:70]}" if mon.last_command else "",
        )
        # One-line hint under the strip: which storage backend is live.
        self.canvas.itemconfigure(
            self.sd_hint_text,
            text=self._storage_hint(m, runtime=runtime),
        )
        # NEW: remote snapshot already stashed at top of update(); refresh strip
        # NEW: teaching strip + SYNTHESIS badge
        if runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and remote_stats is not None:
            self.canvas.itemconfigure(
                self.teach_text, text=self._teach_strip(remote_stats, remote_uop),
            )
            if runtime == "T25-SIM":
                badge = "TANG-SIM = Verilator Tang RTL (not T100 FPGA-SIM)"
            elif runtime == "ASIC-SIM":
                badge = "ASIC-SIM = Verilator +define+ASIC=1"
                try:
                    from runtime.asic_sim_backend import _ASIC_PATCH_SERVER
                    from runtime.sim_backend import _factory_runtime

                    # NEW: show PATCH when default Architecture 2.0 ASIC binary
                    # V1.8.4: Architecture 2.0 is the default — no "(PATCH)" in the label
                    if not _factory_runtime() and _ASIC_PATCH_SERVER.is_file():
                        badge = "ASIC-SIM = Architecture 2.0 / Rev B"
                except Exception:
                    pass
            else:
                badge = "FPGA-SIM (SYNTHESIS) = same RTL as bitstream"
                try:
                    from runtime.sim_backend import server_flavor

                    flavor = server_flavor()
                    if flavor == "PATCH":  # V1.8.4: default flavour, plain label
                        badge = "FPGA-SIM = Architecture 2.0 / Rev B"
                    elif flavor == "DPI":
                        badge = "FPGA-SIM (DPI) — float via host; core RTL same"
                    elif flavor != "SYNTHESIS":
                        badge = f"FPGA-SIM ({flavor})"
                except Exception:
                    pass
            self.canvas.itemconfigure(self.synth_badge, text=badge)
        elif runtime in TETHER_RUNTIMES:
            # NEW: F7/F8 teaching is FPGA-SIM/PYTHON only; V-line is live PCU
            log = ""
            if remote_stats and remote_stats.get("trace_path"):
                log = Path(remote_stats["trace_path"]).name
            vlive = remote_stats and not remote_stats.get("board_coarse")
            baud = int((remote_stats or {}).get("uart_baud") or 115200)
            tether = "TANG-BOARD" if runtime == "TANG-BOARD" else "BOARD"
            log_pat = "traces/*_TANG-BOARD.log" if runtime == "TANG-BOARD" else "traces/*_BOARD.log"
            self.canvas.itemconfigure(
                self.teach_text,
                text=(
                    (f"{tether} · V-line µPC + glass · " if vlive else
                     f"{tether} · coarse STATUS + glass · ")
                    + f"log {log or log_pat} · "
                    + ("HDMI is live glass · " if runtime == "TANG-BOARD" else "")
                    + "µop teach → F9 FPGA-SIM"
                ),
            )
            self.canvas.itemconfigure(
                self.synth_badge,
                text=(
                    f"{tether} (UART {baud} · V-line)" if vlive
                    else f"{tether} (UART {baud})"
                ),
            )
        else:
            self.canvas.itemconfigure(self.teach_text, text="")
            self.canvas.itemconfigure(self.synth_badge, text="")
        # NEW: PYTHON teach strip from Monitor (same shape as FPGA-SIM)
        if runtime == "PYTHON":
            # NEW: during the F8 story, the strip names the narrated µop
            snar = self._story_uop_upc()
            strip_uop = snar[0] if snar else str(mon.last_micro_op)
            strip_kw = (
                self._routine_for_upc(snar[1])[1] if snar else mon.current_routine()
            )
            eng = self._engine_for_uop(strip_uop)
            self.canvas.itemconfigure(
                self.teach_text,
                text=(
                    f"BASIC {mon.last_command[:40] or '-'}  ·  "
                    f"keyword {strip_kw}  ·  "
                    f"µop {strip_uop}  ·  → {eng}"
                ),
            )
        # NEW: animated data packets on µop change (PYTHON Monitor / FPGA-SIM TRACE)
        # Only animate in F8 slow-mo or F7 µop-step — at full speed µops change
        # every frame, so dots were unreadable flicker ("no idea where dots fly").
        packets_on = bool(getattr(self, "packets_enabled", False))
        if not packets_on:
            if self.packets.flight or self.packets.queue or self.packets.story_hops:
                self.packets.clear()
            if hasattr(self, "data_caption"):
                self.canvas.itemconfigure(
                    self.data_caption,
                    text="DATA  press F8 (slow-mo) or F7 (µop-step) to watch packets move",
                )
            wall = time.monotonic()
        else:
            live_uop = None
            ring: list[str] = []
            entry_key = None
            if runtime == "PYTHON":
                live_uop = mon.last_micro_op
                ring = list(getattr(mon, "recent_uops", []) or [])
                # statement_pointer is fixed for the current statement (not tptr)
                entry_key = (
                    registers.statement_entry,
                    registers.line_number,
                    getattr(registers, "statement_pointer", 0),
                )
                if str(live_uop) in ("END_STMT", "NEXT_STATEMENT", "HALT"):
                    self._pipe_entry = None
            elif runtime in ("FPGA-SIM", "ASIC-SIM", "T25-SIM"):
                live_uop = remote_uop or (remote_stats or {}).get("last_uop")
                # NEW: INPUT wait — the live µop is the stalled INPUT_LINE, not
                # the previous statement's END_STMT (PYTHON's FM shows the
                # same because it re-attempts the stalled µop every frame)
                if (remote_stats or {}).get("waiting"):
                    live_uop = "INPUT_LINE"
                ring = list((remote_stats or {}).get("uop_ring") or [])
                upc = int((remote_stats or {}).get("last_upc")
                          or (remote_stats or {}).get("upc") or 0)
                entry, _kw = self._routine_for_upc(upc) if upc else (0, "-")
                la = int((remote_stats or {}).get("line_addr") or 0)
                # RTL STATUS may not expose statement_pointer — line_addr + entry
                # still changes per statement; clear on END so repeats re-chase
                entry_key = (entry, la)
                if str(live_uop) in ("END_STMT", "NEXT_STATEMENT", "HALT"):
                    self._pipe_entry = None
            # NEW: F8 statement story owns the chase, dots and MICRO arrow —
            # live µops are not mixed in, so everything narrates ONE statement.
            story_mode = bool(self._story_pairs or self.story_now)
            if story_mode:
                self._tick_pipeline_chase()
                self._tick_story()
            else:
                # F7 µop-step: chase on each new routine; dots ONLY from the µop
                # actually stepped.  (_pick_story_uop dug older µops out of the
                # ring, so stepping REM replayed a stale EVAL story — mismatch.)
                self._start_pipeline_chase(entry_key)
                self._tick_pipeline_chase()
                if live_uop:
                    self.packets.observe_uop(str(live_uop))
            wall = time.monotonic()
            dur = PACKET_MS * float(self._packet_scale or 1.0)
            self.packets.tick(
                self._packet_waypoints, duration_ms=dur,
                stage_heat=self._packet_stage_heat,
            )
            # Caption priority: dot in flight → pipeline stage → narrated µop
            if self.packets.flight or self.packets.queue:
                cap = self.packets.caption
            elif self._pipe_i >= 0:
                stages = ("FETCH", "DECODE", "LOAD µCODE")
                cap = f"FLOW  {stages[self._pipe_i]}  ({self._pipe_i + 1}/3)"
            elif self.story_now:
                cap = f"EXECUTE  µop {self.story_now[0]}"
            elif not story_mode and live_uop and not _uop_packet_hops(str(live_uop)):
                # F7 on a control-only µop (SKIP_TO_EOL, TEST_TOKEN, …): say so
                # instead of leaving stale dots/captions on screen
                cap = f"µop {live_uop} — control only, no data moves"
            else:
                cap = ""
            if hasattr(self, "data_caption"):
                self.canvas.itemconfigure(self.data_caption, text=cap)
        # Light S1–S5 from recent packet stages
        for sk in ("S1", "S2", "S3", "S4", "S5"):
            stamped = self._packet_stage_heat.get(sk)
            if stamped is not None and wall - stamped < 0.7 and sk in self.blocks:
                t = max(0.0, min(1.0, 1.0 - (wall - stamped) / 0.7))
                self.canvas.itemconfigure(
                    self.blocks[sk][0],
                    fill=_blend(BLOCK_ACTIVE, BLOCK_IDLE, max(t, live_of(sk))),
                )
        self._refresh_inspector()

    # -- click-to-inspect (live detail panels) ---------------------------------

    def _on_canvas_click(self, event) -> None:
        """NEW: open/retarget Inspector for the box under the pointer (zoom-safe)."""
        self.canvas.focus_set()  # click to focus for Home/wheel; do not steal on hover
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        hit = None
        # Prefer smallest containing block (nested/overlap safe)
        best_area = None
        for key, (rect, _val) in self.blocks.items():
            try:
                x0, y0, x1, y1 = self.canvas.coords(rect)
            except Exception:
                continue
            if x0 <= x <= x1 and y0 <= y <= y1:
                area = abs(x1 - x0) * abs(y1 - y0)
                if best_area is None or area < best_area:
                    best_area = area
                    hit = key
        if hit is None:
            return
        self._select_block(hit)
        self._show_inspector()
        self._refresh_inspector(force=True)

    def _select_block(self, key: str) -> None:
        prev = self.inspect_key
        self.inspect_key = key
        if prev and prev in self.blocks:
            self.canvas.itemconfigure(
                self.blocks[prev][0], outline=BLOCK_OUTLINE, width=1
            )
        if key in self.blocks:
            self.canvas.itemconfigure(
                self.blocks[key][0], outline=BLOCK_SELECT, width=2
            )

    def _show_inspector(self) -> None:
        if self._inspector is not None and self._inspector.winfo_exists():
            self._inspector.deiconify()
            self._inspector.lift()
            return
        win = tk.Toplevel(self.window)
        win.title("JMR INSPECTOR")
        win.configure(bg=ARCH_BG)
        win.geometry("720x520")
        # Closing hides; click another box reopens
        win.protocol("WM_DELETE_WINDOW", win.withdraw)
        tk.Label(win, text="Inspect values here · Use BASIC or Monitor window for F-keys",
                 bg=ARCH_BG, fg=TITLE_FG, wraplength=680).pack(side="bottom", fill="x", pady=6)
        frame = tk.Frame(win, bg=ARCH_BG)
        frame.pack(fill="both", expand=True, padx=8, pady=8)
        text = tk.Text(
            frame, bg=BLOCK_IDLE, fg=VALUE_FG, insertbackground=VALUE_FG,
            font=self.small_font, wrap="word", bd=0, highlightthickness=1,
            highlightbackground=BLOCK_OUTLINE, padx=8, pady=8,
        )
        scroll = tk.Scrollbar(frame, command=text.yview)
        text.configure(yscrollcommand=scroll.set, state="disabled")
        scroll.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        self._inspector = win
        self._inspector_text = text
        self._inspect_body = ""

    def _refresh_inspector(self, *, force: bool = False) -> None:
        if self.inspect_key is None:
            return
        if self._inspector is None or not self._inspector.winfo_exists():
            return
        if self._inspector.state() == "withdrawn" and not force:
            return
        body = self._inspector_body(self.inspect_key)
        if body == self._inspect_body and not force:
            return
        # Preserve scroll when only the arrow / live fields move
        text = self._inspector_text
        assert text is not None
        yview = text.yview()
        self._inspect_body = body
        text.configure(state="normal")
        text.delete("1.0", "end")
        text.insert("1.0", body)
        text.configure(state="disabled")
        # NEW: keep the live → arrow visible (MICRO / DISPATCH walk under F8)
        arrow_at = body.find("\n→")
        if arrow_at < 0:
            arrow_at = body.find("→")
        if arrow_at >= 0:
            line_no = body[:arrow_at].count("\n") + 1
            try:
                text.see(f"{line_no}.0")
            except Exception:
                pass
        else:
            try:
                text.yview_moveto(yview[0])
            except Exception:
                pass
        title = f"JMR INSPECTOR — {self.inspect_key}"
        if self._inspector is not None:
            self._inspector.title(title)

    def _inspector_body(self, key: str) -> str:
        if key == "MICRO":
            return self._inspect_micro()
        if key == "DISPATCH":
            return self._inspect_dispatch()
        if key == "PCU":
            return self._inspect_pcu()
        if key == "TOKENIZER":
            return self._inspect_tokenizer()
        if key == "CONSOLE":
            return self._inspect_console()
        if key == "UART":
            return self._inspect_uart()
        if key == "REGS":
            return self._inspect_regs()
        if key == "WATCH":
            return self._inspect_watch()
        if key == "SCREEN":
            return self._inspect_screen()
        if key == "SD":
            return self._inspect_sd()
        if key in self.ENGINE_BLURBS:
            return self._inspect_engine(key)
        if key in self.MEMORY_BLURBS:
            return self._inspect_memory(key)
        if key in self.STAGE_BLURBS:
            return self._inspect_stage(key)
        if key.startswith("PHY_"):
            return self._inspect_phy(key)
        return f"{key}\n\n(no detail panel yet)"

    def _inspect_micro(self) -> str:
        """Current BASIC keyword's hardwired µop list with live µPC arrow."""
        m, mon = self.machine, self.monitor
        header = (
            "MICROCODE — not a hidden CPU / not machine language\n"
            "────────────────────────────────────────────────────\n"
            "Each BASIC keyword has one fixed routine in System ROM.\n"
            "Each line below is a hardware strobe into an engine\n"
            "(EVAL → Expression, PRINT_VALUE → Print/VRAM, …).\n"
            "The token stream in PROGRAM RAM is never compiled.\n"
            "\n"
        )
        # NEW: FPGA-SIM — walk ROM at live RTL µPC (same image as FM)
        if self._fpga_sim_live():
            rs = self._remote_stats or {}
            upc = int(rs.get("last_upc") or rs.get("upc") or 0)
            uop = self._remote_uop or rs.get("last_uop") or "(waiting for µop)"
            # Prefer µPC paired with the live µop (ring) — last TRACE upc alone
            # could lag one drain behind the name under one-µop F8.
            for name, addr in reversed(list(rs.get("uop_upc_ring") or [])):
                if name == uop and addr:
                    upc = int(addr)
                    break
            # NEW: F8 story replay — arrow follows the narrated µop, not live RTL
            if self.story_now and self.story_now[1]:
                uop = self.story_now[0]
                upc = int(self.story_now[1])
            elif rs.get("waiting"):
                # NEW: INPUT wait — stalled µop is INPUT_LINE @ live STATUS µPC
                # (last RETIRED µop is the previous statement's END_STMT, which
                # made this inspector read one statement behind the prompt)
                uop = "INPUT_LINE"
                upc = int(rs.get("upc") or upc)
            entry, routine = self._routine_for_upc(upc) if upc else (0, "-")
            ring = rs.get("uop_ring") or []
            ring_s = " → ".join(ring[-8:]) if ring else "(empty)"
            header += (
                f"RUNTIME FPGA-SIM: live µop = {uop}\n"
                f"routine: {routine}   entry {entry:#06x}   µPC {upc:#06x}\n"
                f"recent: {ring_s}\n"
                f"\n  addr     µop\n"
                f"  ------   --------------------------------\n"
            )
            if not entry:
                return header + "  (idle — run a program to watch the µPC walk)\n"
            rom = m.microcode_rom
            lines = []
            addr = entry
            for _ in range(256):
                instr = rom.get(addr)
                if instr is None:
                    break
                mark = "→" if addr == upc else " "
                lines.append(f"{mark} {addr:#06x}  {instr}")
                if instr.op in (MicroOp.END_STMT, MicroOp.NEXT_STATEMENT, MicroOp.HALT):
                    break
                addr += 1
            if not lines:
                lines.append("  (no ROM at entry)")
            return header + "\n".join(lines) + "\n"

        if self._runtime != "PYTHON":
            uop = self._remote_uop or "(waiting for µop)"
            header += (
                f"RUNTIME {self._runtime}: live µop = {uop}\n"
                f"Routine listing below is the same ROM image the RTL runs\n"
                f"(see traces/session_*_{self._runtime}.log for the stream).\n\n"
            )
        entry = m.registers.statement_entry
        routine = mon.current_routine()
        upc = m.registers.micro_pc
        # Prefer last executed µop address — pcu.step() finishes a whole statement
        # so registers.micro_pc is often past END_STMT when the GUI samples.
        arrow_at = mon.last_micro_pc or upc
        # NEW: F8 story replay — arrow walks the narrated statement's µops
        if self.story_now and self.story_now[1]:
            arrow_at = int(self.story_now[1])
            upc = arrow_at  # header µPC mirrors the narration, not the parked core
            e2, r2 = self._routine_for_upc(arrow_at)
            if e2:
                entry, routine = e2, r2
        header += (
            f"routine: {routine}   entry {entry:#06x}   µPC {upc:#06x}"
            f"   last-op @{arrow_at:#06x}\n"
            f"last µop (FM): {mon.last_micro_op}\n"
            f"last dispatch: {mon.last_dispatch}\n"
            f"\n  addr     µop\n"
            f"  ------   --------------------------------\n"
        )
        if not entry:
            return header + "  (idle — run a program to watch the µPC walk)\n"
        rom = m.microcode_rom
        lines = []
        addr = entry
        for _ in range(256):
            instr = rom.get(addr)
            if instr is None:
                break
            mark = "→" if addr == arrow_at else " "
            lines.append(f"{mark} {addr:#06x}  {instr}")
            if instr.op in (MicroOp.END_STMT, MicroOp.NEXT_STATEMENT, MicroOp.HALT):
                break
            addr += 1
        if not lines:
            lines.append("  (no ROM at statement_entry)")
        return header + "\n".join(lines) + "\n"

    def _inspect_dispatch(self) -> str:
        m, mon = self.machine, self.monitor
        last = mon.last_dispatch
        # NEW: FPGA-SIM highlight from live µPC → keyword
        if self._fpga_sim_live():
            rs = self._remote_stats or {}
            upc = int(rs.get("last_upc") or rs.get("upc") or 0)
            _entry, keyword = self._routine_for_upc(upc) if upc else (0, "-")
            last = f"{keyword} → {_entry:#06x}" if _entry else last
        header = (
            "DISPATCH TABLE — wired BASIC keyword → ROM routine\n"
            "────────────────────────────────────────────────────\n"
            "Proof there is no interpreter loop over machine code:\n"
            "the opcode byte indexes this table and jumps µPC to a\n"
            "fixed address. Same image in FM and FPGA System ROM.\n"
            f"\nlast: {last}\n\n"
            f"{'keyword':<14} {'tok':<6} {'entry':<8} routine\n"
            f"{'-'*14} {'-'*6} {'-'*8} -------\n"
        )
        rows = []
        highlight = last
        for tok, addr in sorted(m.dispatch.items(), key=lambda kv: token_name(kv[0])):
            name = token_name(tok)
            mark = "→" if name in highlight else " "
            rows.append(f"{mark}{name:<13} {tok:#04x}  {addr:#06x}  {name}")
        return header + "\n".join(rows) + "\n"

    # `?SN ERROR` / `?UL ERROR IN 120` as the Print Engine wrote it to VRAM.
    _ERR_RE = re.compile(r"\?([A-Z/][A-Z0-9]) ERROR(?: IN (\d+))?")

    def _fault_state(self) -> tuple[str, int, str]:
        """(code, line, label) when the machine stopped on an error, else ("",0,"").

        One place decides "this is a crash", so the strip and the inspector
        cannot disagree. `registers.error_code` is NOT that place: it is only
        populated for ON ERROR GOTO traps, and a plain error prints and halts
        without leaving it set. The glass is the record of what the programmer
        was actually shown, and it clears itself when the screen scrolls on.
        """
        rs = self._remote_stats or {}
        if rs.get("trap"):
            err = int(rs.get("error_code") or 0)
            return (numeric_to_code(err) if err else "", int(rs.get("error_line") or 0), "TRAP")
        r = getattr(self.machine, "registers", None)
        if r is not None and getattr(r, "in_error_handler", False):
            err = int(getattr(r, "error_code", 0) or 0)
            return (
                numeric_to_code(err) if err else "",
                int(getattr(r, "error_line", 0) or 0),
                "TRAP",
            )
        # Scan the whole visible glass, not just its tail: the error is
        # normally followed by READY, the prompt, and blank rows, so a
        # last-few-lines window misses the very message it is looking for.
        # Still self-clearing — once it scrolls off, it is no longer reported.
        for line in reversed(self._glass_lines()):
            m = self._ERR_RE.search(line)
            if m:
                return (m.group(1), int(m.group(2) or 0), "ERROR")
        return ("", 0, "")

    def _glass_lines(self) -> list[str]:
        """Whatever text is on screen right now, whichever runtime drew it."""
        if self._remote_screen:
            return str(self._remote_screen).split("\n")
        try:
            return list(self.machine.screen_lines())
        except Exception:
            return []

    def _fault_block(self) -> str:
        """Post-mortem: what stopped, in which routine, on which BASIC line.

        Ported from the JS monitor. The pieces were already on screen — error
        code in the digits strip, µPC in the PCU box, the µop ring in TRACE —
        but reading a crash meant assembling them by hand from three places.
        """
        code, err_line, label = self._fault_state()
        if not label:
            return ""
        rs = self._remote_stats or {}
        if self._fpga_sim_live() or self._runtime != "PYTHON":
            upc = int(rs.get("last_upc") or rs.get("upc") or 0)
            line_addr = int(rs.get("line_addr") or 0)
            line_no = err_line or int(rs.get("line_number") or 0)
            tptr = int(rs.get("tptr") or 0)
        else:
            r = self.machine.registers
            upc = int(getattr(r, "micro_pc", 0) or 0)
            line_addr = int(getattr(r, "line_address", 0) or 0)
            line_no = err_line or int(getattr(r, "line_number", 0) or 0)
            tptr = int(getattr(r, "token_pointer", 0) or 0)
        entry, keyword = self._routine_for_upc(upc) if upc else (0, "-")
        src, tokens = ("-", "-")
        if line_no:
            src, tokens = self._line_view_by_number(line_no)
        elif line_addr:
            src, tokens = self._line_view_at(line_addr)
        rows = [
            "",
            f"!! {label} — ?{code} ERROR" + (f" IN {line_no}" if line_no else ""),
            "────────────────────────────────────────────────────",
            f"meaning    {_error_meaning(code)}",
            f"LINE       {line_no}   line addr {line_addr:#06x}   "
            f"TPTR {tptr:#06x}",
            f"µPC        {upc:#06x}   in {keyword} (entry {entry:#06x})",
            f"source:    {src}",
            f"tokens:    {tokens}",
        ]
        # The µop ring is this machine's run-up to the stop — the closest
        # thing it has to a stack trace.
        ring = list((self._remote_stats or {}).get("uop_ring") or [])
        if ring:
            rows.append("")
            rows.append("last µops before the stop:")
            rows.append("  " + " → ".join(str(u) for u in ring[-12:]))
        # V1.7.6 BOARD at-fault silicon (chip-pushed V/H/flight on trap).
        if rs.get("board_fault_digits") is not None or rs.get(
            "board_fault_for_depth"
        ) is not None:
            from functional_model import memory_map as _mm

            rows.append("")
            rows.append("at-fault silicon (BOARD chip push):")
            digits = rs.get("board_fault_digits")
            if digits is not None:
                rows.append(
                    f"  digits {int(digits):#010x}   "
                    f"µPC {int(rs.get('board_fault_upc') or 0):#06x}"
                )
            rows.append(
                "  FOR    "
                + _cap(rs.get("board_fault_for_depth"), _mm.FOR_STACK_DEPTH)
                + "   GOSUB "
                + _cap(rs.get("board_fault_gosub_depth"), _mm.GOSUB_STACK_DEPTH)
            )
            rows.append(
                "  string "
                + _cap(
                    rs.get("board_fault_string_used"),
                    _mm.STRING_TOP - _mm.STRING_BASE + 1,
                    "B",
                )
                + "   temp$ "
                + _cap(rs.get("board_fault_temp_str_sp"), _mm.TEMP_STRING_POOL_DEPTH)
            )
            rows.append(
                "  opnd   "
                + _cap(rs.get("board_fault_operand_sp"), _mm.EXPR_OPERAND_DEPTH)
                + "   oper  "
                + _cap(rs.get("board_fault_operator_sp"), _mm.EXPR_OPERATOR_DEPTH)
                + "   nest "
                + _cap(rs.get("board_fault_nest_sp"), _mm.EXPR_NEST_DEPTH)
            )
            pinned = str(rs.get("board_fault_resource") or "")
            if pinned:
                rows.append(f"  PINNED: {pinned} — this pool hit its wall")
        # Approach path: on-chip flight ring (chip-pushed on trap / halt-after-RUN).
        flight = list(rs.get("onchip_flight") or [])
        if flight:
            rows.append("")
            rows.append("approach path (on-chip flight ring):")
            tail = flight[-8:]
            rows.append(
                "  " + " → ".join(f"{u:#06x}/{op:02x}" for u, op in tail)
            )
        return "\n".join(rows) + "\n"

    def _inspect_pcu(self) -> str:
        m, mon = self.machine, self.monitor
        r = m.registers
        # NEW: FPGA-SIM — STATUS? + host program detokenize
        if self._fpga_sim_live():
            rs = self._remote_stats or {}
            line_addr = int(rs.get("line_addr") or 0)
            tptr = int(rs.get("tptr") or 0)
            upc = int(rs.get("last_upc") or rs.get("upc") or 0)
            entry, keyword = self._routine_for_upc(upc) if upc else (0, "-")
            src, tokens = self._line_view_at(line_addr)
            return (
                f"PROGRAM CONTROL UNIT — RUNTIME FPGA-SIM\n"
                "────────────────────────────────────────────────────\n"
                f"status     {self._pcu_status_label(rs)}\n"
                f"line addr  {line_addr:#06x}\n"
                f"TPTR       {tptr:#06x}\n"
                f"stmt entry {entry:#06x}  ({keyword})\n"
                f"µPC        {upc:#06x}\n"
                f"running    {bool(rs.get('running'))}   "
                f"waiting {bool(rs.get('waiting'))}   "
                f"halted {bool(rs.get('halted'))}\n"
                f"\nsource:  {src}\n"
                f"tokens:  {tokens}\n"
                + self._fault_block()
            )
        if self._runtime in TETHER_RUNTIMES:
            rs = self._remote_stats or {}
            if rs.get("board_coarse"):
                log = Path(rs["trace_path"]).name if rs.get("trace_path") else "traces/*_BOARD.log"
                return (
                    f"PROGRAM CONTROL UNIT — RUNTIME {self._runtime}\n"
                    "────────────────────────────────────────────────────\n"
                    "No V-line on this tether. HDMI/VGA is the live glass.\n"
                    f"status     {self._pcu_status_label(rs)}\n"
                    f"flight:    {log}\n"
                    "\nµop teach: F9 → FPGA-SIM or TANG-SIM.\n"
                    + self._fault_block()
                )
            line_addr = int(rs.get("line_addr") or 0)
            upc = int(rs.get("last_upc") or rs.get("upc") or 0)
            entry, keyword = self._routine_for_upc(upc) if upc else (0, "-")
            src, tokens = self._line_view_at(line_addr)
            glass = (
                "HDMI is the live glass; this is the UART dump."
                if self._runtime == "TANG-BOARD"
                else "VGA is the real screen; this is the dashcam."
            )
            return (
                f"PROGRAM CONTROL UNIT — RUNTIME {self._runtime} (V-line)\n"
                "────────────────────────────────────────────────────\n"
                "Same three numbers as the JS F10 heartbeat: state, µPC, line.\n"
                f"No TRACE firehose — {glass}\n"
                f"status     {self._pcu_status_label(rs)}\n"
                f"line addr  {line_addr:#06x}\n"
                f"stmt entry {entry:#06x}  ({keyword})\n"
                f"µPC        {upc:#06x}\n"
                f"running    {bool(rs.get('running'))}   "
                f"waiting {bool(rs.get('waiting'))}   "
                f"halted {bool(rs.get('halted'))}   "
                f"trap {bool(rs.get('trap'))}\n"
                f"\nsource:  {src}\n"
                f"tokens:  {tokens}\n"
                + self._fault_block()
            )
        if self._runtime != "PYTHON":
            return (
                f"PROGRAM CONTROL UNIT — RUNTIME {self._runtime}\n"
                "────────────────────────────────────────────────────\n"
                "Live LINE/TPTR/status live inside the RTL PCU.\n"
                f"Watch the phosphor screen + traces/session_*_{self._runtime}.log.\n"
                "Dispatch/microcode listings still match the FM ROM image.\n"
            )
        src, tokens = self._current_line_view()
        return (
            "PROGRAM CONTROL UNIT — walks tokenized BASIC, not machine code\n"
            "────────────────────────────────────────────────────\n"
            f"status     {self._pcu_status_from_fm(m.pcu.status)}\n"
            f"LINE       {r.line_number}\n"
            f"line addr  {r.line_address:#06x}\n"
            f"TPTR       {r.token_pointer:#06x}\n"
            f"stmt entry {r.statement_entry:#06x}\n"
            f"µPC        {r.micro_pc:#06x}\n"
            f"running    {r.running}   stalled {r.stalled}\n"
            f"stmts done {mon.statements}\n"
            f"\nsource:  {src}\n"
            f"tokens:  {tokens}\n"
            + self._fault_block()
        )

    def _current_line_view(self) -> tuple[str, str]:
        """Detokenize the line under the PCU (program or direct buffer)."""
        m = self.machine
        r = m.registers
        try:
            if r.line_number:
                rec = m.program.find(r.line_number)
                if rec is None:
                    return "(line not found)", "-"
                raw = bytes(m.memory.read_block(rec.tokens_address, rec.length))
                return f"{r.line_number} {detokenize(raw)}", raw.hex(" ").upper()
            # Direct statement buffer: header + tokens at DIRECT_STATEMENT_BUFFER
            base = mm.DIRECT_STATEMENT_BUFFER
            length = m.memory.read(base + 2)
            if length == 0:
                return "(direct / idle)", "-"
            raw = bytes(m.memory.read_block(base + mm.LINE_HEADER_SIZE, length))
            return f"(direct) {detokenize(raw)}", raw.hex(" ").upper()
        except Exception as exc:
            return f"(error: {exc})", "-"

    def _inspect_tokenizer(self) -> str:
        cx = self._context_snapshot()
        mon = self.monitor
        buf = self.machine.console.buffer
        host = cx["host_line"]
        # NEW: show token bytes for the last host/command line (both runtimes)
        tok_hex = mon.last_tokens
        try:
            line = (host or "").strip()
            if line and self._fpga_sim_live():
                result = self._prog_machine().tokenizer.tokenize(line)
                shown = result.token_bytes[:24].hex(" ").upper()
                if len(result.token_bytes) > 24:
                    shown += " .."
                tok_hex = shown or tok_hex
        except Exception:
            pass
        return (
            "TOKENIZER — ASCII line → BASIC token bytes\n"
            "────────────────────────────────────────────────────\n"
            "Keywords become one-byte opcodes; numbers/strings get\n"
            "typed payloads. Those bytes are what the PCU fetches.\n"
            "\n"
            + self._format_context_block(cx)
            + f"\nlast command: {cx['cmd']!r}\n"
            f"console buf:  {buf!r}\n"
            f"host/typed:   {host!r}\n"
            f"token bytes:  {tok_hex}\n"
            + (
                "\n(host tokenizes on FPGA-SIM; RTL tokenizer is for standalone)\n"
                if self._runtime != "PYTHON" else ""
            )
        )

    def _inspect_console(self) -> str:
        cx = self._context_snapshot()
        buf = self.machine.console.buffer
        host = cx["host_line"]
        return (
            "CONSOLE / LINE EDITOR\n"
            "────────────────────────────────────────────────────\n"
            "Collects a typed line (CR ends it), then host/console\n"
            "hands it to the tokenizer (or INPUT collector).\n"
            "\n"
            + self._format_context_block(cx)
            + f"\nFM buffer:  {buf!r}  (len {len(buf)})\n"
            f"host line:  {host!r}\n"
            + (
                "The chip/RTL console edits and tokenizes input. The GUI forwards keys.\n"
                "The reference-model buffer above is not the live RTL buffer.\n"
                if self._runtime != "PYTHON" else ""
            )
        )

    def _inspect_uart(self) -> str:
        cx = self._context_snapshot()
        m = self.machine
        if self._runtime != "PYTHON":
            return (
                f"UART (HOST LINK) — RUNTIME {self._runtime}\n"
                "────────────────────────────────────────────────────\n"
                "Tether path: PC ↔ simulator or board bridge.\n"
                "\n"
                + self._format_context_block(cx)
                + f"\nhost line: {cx['host_line']!r}\n"
                f"program:   {cx['lines']} lines / {cx['program_bytes']} bytes\n"
            )
        return (
            "UART (HOST LINK)\n"
            "────────────────────────────────────────────────────\n"
            + self._format_context_block(cx)
            + f"\nrx pending: {len(m.uart.rx)}\n"
            f"tx pending: {len(m.uart.tx)}\n"
        )

    def _inspect_regs(self) -> str:
        cx = self._context_snapshot()
        r = self.machine.registers
        if self._fpga_sim_live():
            return (
                "REGISTERS — RUNTIME FPGA-SIM (RTL STATUS)\n"
                "────────────────────────────────────────────────────\n"
                + self._format_context_block(cx)
                + f"\nline addr  {cx['line_addr']:#06x}\n"
                f"TPTR       {cx['tptr']:#06x}\n"
                f"uop ring:  {' → '.join(cx['ring'][-8:]) or '(empty)'}\n"
                + self._fault_block()
            )
        if self._runtime != "PYTHON":
            rs = self._remote_stats or {}
            if self._runtime in TETHER_RUNTIMES and rs.get("board_coarse"):
                st = self._pcu_status_label(rs)
                log = Path(rs["trace_path"]).name if rs.get("trace_path") else "traces/*_BOARD.log"
                return (
                    f"REGISTERS — RUNTIME {self._runtime}\n"
                    "────────────────────────────────────────────────────\n"
                    "Old bitstream — coarse STATUS only (no V-line µPC).\n"
                    f"status:  {st}\n"
                    f"running={int(rs.get('running', 0))} "
                    f"waiting={int(rs.get('waiting', 0))} "
                    f"halted={int(rs.get('halted', 0))} "
                    f"trap={int(rs.get('trap', 0))}\n"
                    f"host:    {rs.get('last_host_line')!r}\n"
                    f"flight:  {log}\n"
                    "\nFlash V1.7.2+ for live µPC; F9 FPGA-SIM for µop teach.\n"
                )
            if self._runtime in TETHER_RUNTIMES:
                st = self._pcu_status_label(rs)
                upc = int(rs.get("last_upc") or rs.get("upc") or 0)
                line_addr = int(rs.get("line_addr") or 0)
                log = Path(rs["trace_path"]).name if rs.get("trace_path") else "traces/*_BOARD.log"
                return (
                    f"REGISTERS — RUNTIME {self._runtime} (V-line)\n"
                    "────────────────────────────────────────────────────\n"
                    "Three numbers, like JS F10. Dashes here mean not sent.\n"
                    f"status:  {st}\n"
                    f"µPC      {upc:#06x}\n"
                    f"line     {line_addr:#06x}\n"
                    f"running={int(rs.get('running', 0))} "
                    f"waiting={int(rs.get('waiting', 0))} "
                    f"halted={int(rs.get('halted', 0))} "
                    f"trap={int(rs.get('trap', 0))}\n"
                    f"flight:  {log}\n"
                    + self._fault_block()
                )
            return (
                f"REGISTERS — RUNTIME {self._runtime}\n"
                "────────────────────────────────────────────────────\n"
                "No live STATUS stream on BOARD; open FPGA-SIM for ACC/µPC.\n"
                f"last µop: {self._remote_uop or '-'}\n"
            )
        name = (
            f"{chr(r.name0) if r.name0 else '-'}"
            f"{chr(r.name1) if r.name1 else ''}"
        )
        return (
            "REGISTERS — microcode working set\n"
            "────────────────────────────────────────────────────\n"
            + self._format_context_block(cx)
            + f"\nCOND  {r.condition}\n"
            f"TMP   {r.temporary}\n"
            f"ADDR  {r.address:#06x}\n"
            f"NAME  {name}\n"
            f"SCRATCH {r.scratch}\n"
            f"line addr {r.line_address:#06x}   TPTR {r.token_pointer:#06x}\n"
            + self._fault_block()
        )

    def _inspect_watch(self) -> str:
        cx = self._context_snapshot()
        watch = cx["watch"]
        body = "\n".join(watch) if watch else "(none)"
        return (
            f"VARIABLES — RUNTIME {cx['runtime']}\n"
            "────────────────────────────────────────────────────\n"
            f"program lines: {cx['lines']}   scalars shown: {len(watch)}"
            f" / total {cx['scalars']}\n"
            "\n"
            + self._format_context_block(cx)
            + f"\n{body}\n"
        )

    def _inspect_screen(self) -> str:
        cx = self._context_snapshot()
        if self._runtime != "PYTHON" and self._remote_screen is not None:
            glass = self._remote_screen
        else:
            vram = self.machine.memory.read_block(mm.VRAM_BASE, mm.VRAM_SIZE)
            rows = []
            for row in range(mm.TEXT_ROWS):
                chunk = bytes(vram[row * mm.TEXT_COLUMNS:(row + 1) * mm.TEXT_COLUMNS])
                rows.append(chunk.decode("ascii", "replace").replace("\x00", " "))
            glass = "\n".join(rows)
        return (
            "VIDEO OUT 64×16 — live glass\n"
            "────────────────────────────────────────────────────\n"
            + self._format_context_block(cx)
            + f"\n{glass}\n"
        )

    def _inspect_sd(self) -> str:
        cx = self._context_snapshot()
        return (
            "microSD / FAT32\n"
            "────────────────────────────────────────────────────\n"
            + self._format_context_block(cx)
            + "\n"
            + self._storage_panel_text(self.machine, runtime=self._runtime)
            + "\n\n"
            + self._storage_hint(self.machine, runtime=self._runtime)
            + "\n"
        )

    def _inspect_engine(self, key: str) -> str:
        cx = self._context_snapshot()
        blurb = self.ENGINE_BLURBS[key]
        heat = self._heat_of(key)
        if self._fpga_sim_live():
            hits = self._uops_for_arch_key(key)
            last_hit = hits[-1] if hits else "-"
            ring_s = " → ".join(hits[-8:]) if hits else "(none in recent TRACE)"
            return (
                f"{blurb}\n"
                "────────────────────────────────────────────────────\n"
                + self._format_context_block(cx)
                + f"\nheat (0..1):     {heat:.2f}\n"
                f"strobes (ring):  {ring_s}\n"
                f"last strobe:     {last_hit}\n"
            )
        return (
            f"{blurb}\n"
            "────────────────────────────────────────────────────\n"
            + self._format_context_block(cx)
            + f"\nheat (0..1): {heat:.2f}\n"
            f"last µop:    {cx['uop']}\n"
            f"last cmd:    {cx['cmd']!r}\n"
            f"dispatch:    {cx.get('dispatch', '-')}\n"
        )

    def _inspect_memory(self, key: str) -> str:
        blurb = self.MEMORY_BLURBS[key]
        if key not in self.MEMORY_BASES:
            # ARBITER is in MEMORY_BLURBS but owns no address range — it is the
            # port every region goes through, not a region. Clicking it used to
            # raise KeyError instead of opening its panel.
            return (
                f"{blurb}\n"
                "────────────────────────────────────────────────────\n"
                + self._format_context_block(self._context_snapshot())
                + f"\nheat (0..1): {self._heat_of(key):.2f}\n"
            )
        base, nbytes = self.MEMORY_BASES[key]
        # NEW: FPGA-SIM — FM memory is idle except host program image; use
        # remote_stats + TRACE heat + watch/screen where they apply.
        if self._fpga_sim_live():
            rs = self._remote_stats or {}
            heat = self._remote_heat(key)
            hits = self._uops_for_arch_key(key)
            ring_s = " → ".join(hits[-6:]) if hits else "(none in recent TRACE)"
            usage = ""
            if key == "M_PROG":
                usage = (
                    f"bytes used: {_cap(rs.get('program_bytes', 0), mm.PROGRAM_SIZE, ' B')}"
                    f"  lines: {rs.get('lines', 0)}\n"
                )
            elif key == "M_STR":
                usage = (
                    "bytes used: "
                    + _cap(
                        rs.get("string_used", 0),
                        mm.STRING_TOP - mm.STRING_BASE + 1,
                        " B",
                    )
                    + "\n"
                )
            elif key == "M_VARS":
                watch = rs.get("watch") or []
                body = "\n".join(watch) if watch else "(no scalars yet)"
                usage = (
                    f"scalars: {_cap(rs.get('scalars', 0), mm.SCALAR_SLOT_COUNT)}\n"
                    f"{body}\n"
                )
            elif key == "M_STACKS":
                usage = (
                    f"FOR depth: {_cap(rs.get('for_depth', 0), mm.FOR_STACK_DEPTH)}  "
                    f"GOSUB depth: "
                    f"{_cap(rs.get('gosub_depth', 0), mm.GOSUB_STACK_DEPTH)}\n"
                )
            elif key == "M_VRAM":
                glass = (self._remote_screen or "").strip()
                preview = "\n".join(
                    ln.rstrip() for ln in glass.split("\n") if ln.strip()
                )[:200]
                usage = f"glass preview:\n{preview or '(blank)'}\n"
            # NEW: source listing + hex from SimBackend snapshot (not idle GUI FM)
            extra = ""
            if key == "M_PROG":
                src = rs.get("prog_lines") or []
                if src:
                    extra = "SOURCE (host image = RTL poke):\n" + "\n".join(src) + "\n\n"
                else:
                    extra = "SOURCE: (empty — LOAD a program)\n\n"
            hex_rows = list((rs.get("region_hex") or {}).get(key) or [])
            if not hex_rows and key == "M_PROG":
                try:
                    hm = self._prog_machine()
                    data = bytes(hm.memory.read_block(base, nbytes))
                    for off in range(0, len(data), 16):
                        chunk = data[off:off + 16]
                        hx = chunk.hex(" ")
                        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
                        hex_rows.append(f"{base + off:#06x}  {hx:<47}  {asc}")
                except Exception:
                    pass
            hex_block = ""
            if hex_rows:
                hex_block = (
                    f"hex dump @ {base:#06x} ({nbytes} bytes):\n"
                    + "\n".join(hex_rows)
                    + "\n"
                )
            return (
                f"{blurb}\n"
                "────────────────────────────────────────────────────\n"
                + self._format_context_block(self._context_snapshot())
                + f"heat (0..1): {heat:.2f}\n"
                f"related µops: {ring_s}\n"
                f"{usage}"
                f"{extra}"
                f"{hex_block}"
            )
        # BOARD / missing snapshot — don't show idle GUI FM zeros as if they were RTL
        if self._runtime != "PYTHON":
            return (
                f"{blurb}\n"
                "────────────────────────────────────────────────────\n"
                f"RUNTIME {self._runtime}\n"
                "No live memory snapshot yet (waiting for backend stats).\n"
                "On FPGA-SIM after LOAD, this panel shows source + hex.\n"
            )
        try:
            data = bytes(self.machine.memory.read_block(base, nbytes))
        except Exception:
            data = b""
        hex_lines = []
        for off in range(0, len(data), 16):
            chunk = data[off:off + 16]
            hx = chunk.hex(" ")
            asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            hex_lines.append(f"{base + off:#06x}  {hx:<47}  {asc}")
        usage = ""
        if key == "M_PROG":
            usage = (
                "\nbytes used: "
                + _cap(self.machine.program.bytes_used, mm.PROGRAM_SIZE, " B")
                + "\n"
            )
            src_lines = []
            for rec in list(self.machine.program.lines())[:24]:
                try:
                    src_lines.append(
                        f"{rec.number} {detokenize(self.machine.program.tokens_of(rec))}"
                    )
                except Exception:
                    src_lines.append(f"{rec.number} ?")
            if src_lines:
                usage += "SOURCE:\n" + "\n".join(src_lines) + "\n"
        elif key == "M_STR":
            usage = (
                "\nbytes used: "
                + _cap(
                    self.machine.strings.bytes_used,
                    mm.STRING_TOP - mm.STRING_BASE + 1,
                    " B",
                )
                + "\n"
            )
        elif key == "M_VARS":
            items = self.machine.variables.items()
            body = "\n".join(f"{n} = {v}" for n, v in items[:24]) or "(none)"
            usage = f"\nscalars: {_cap(len(items), mm.SCALAR_SLOT_COUNT)}\n{body}\n"
        return (
            f"{blurb}\n"
            "────────────────────────────────────────────────────\n"
            + self._format_context_block(self._context_snapshot())
            + f"\n{usage}\n"
            f"hex dump @ {base:#06x} ({nbytes} bytes):\n"
            + "\n".join(hex_lines)
            + "\n"
        )

    def _inspect_stage(self, key: str) -> str:
        cx = self._context_snapshot()
        heat = self._heat_of(key)
        disp = cx.get("dispatch") or f"{cx['keyword']} → {cx['entry']:#06x}"
        return (
            "INSTRUCTION FLOW — one BASIC statement through the core\n"
            "────────────────────────────────────────────────────\n"
            f"{self.STAGE_BLURBS[key]}\n"
            "\n"
            + self._format_context_block(cx)
            + f"\nheat (0..1):   {heat:.2f}\n"
            f"last dispatch: {disp}\n"
        )

    def _inspect_phy(self, key: str) -> str:
        cx = self._context_snapshot()
        labels = {
            "PHY_PS2": (
                "KEYBOARD plug on the Nexys (USB Host → PS/2 bridge).\n"
                "Keys go into the Kbd FIFO for INPUT / INKEY$."
            ),
            "PHY_VGA": (
                "VGA MONITOR plug — paints the 64×16 glass from VRAM\n"
                "every frame (same picture as VIDEO OUT in the GUI)."
            ),
            "PHY_UART": (
                "PC console link (USB-UART).\n"
                "LOAD / RUN / KEY / STATUS travel here in BOARD mode."
            ),
            "PHY_SD": (
                "microSD CARD slot (J1, edge near USB).\n"
                "Permanent SAVE/LOAD / adventure files (FAT32)."
            ),
            "PHY_LED": (
                "8-DIGIT display on the board (not the 16 small LEDs).\n"
                "Left 4 = µPC · Right 4 = BASIC error or "
                "0001 run / 0002 wait / 0003 halt / 0004 crash / 0000 idle"
            ),
            "PHY_GPIO": (
                "User GPIO — 8 outputs (POKE 46304) and 4 inputs (PEEK 46305).\n"
                "Nexys: Pmod JC = OUT, JD[1:4] = IN. ASIC: isolators on the carrier."
            ),
        }
        dig = self._format_digits_strip(
            self._digits_value(self.machine, self._remote_stats)
        )
        body = (
            "BOARD CONNECTORS (real Nexys plugs)\n"
            "────────────────────────────────────────────────────\n"
            "These boxes are the board’s physical connectors — keyboard,\n"
            "VGA, PC console, microSD, and the 8-digit strip.\n"
            "\n"
            f"{labels.get(key, key)}\n"
            f"8-digit now: {dig}\n"
            "\n"
            + self._format_context_block(cx)
        )
        heat = self._heat_of(key)
        if self._fpga_sim_live():
            hits = self._uops_for_arch_key(key)
            ring_s = " → ".join(hits[-6:]) if hits else "(none in recent TRACE)"
            body += (
                f"\nheat (0..1):  {heat:.2f}\n"
                f"related µops: {ring_s}\n"
            )
        else:
            body += f"\nheat (0..1):  {heat:.2f}\n"
        return body

    def _set_sd(self, text: str) -> None:
        """NEW: update the scrollable SD list only when it changes — a rewrite
        every frame would reset the user's scroll position."""
        if text == self._sd_list_text:
            return
        self._sd_list_text = text
        self.sd_list.configure(state="normal")
        self.sd_list.delete("1.0", "end")
        self.sd_list.insert("1.0", text)
        self.sd_list.configure(state="disabled")

    @staticmethod
    def _storage_panel_text(machine: Machine, *, runtime: str = "PYTHON") -> str:
        """Shared card.img catalog — same list for PYTHON / FPGA-SIM / BOARD."""
        from functional_model.engines.storage_engine import (
            Fat32Backend,
            HostFileBackend,
            MemoryBackend,
            SdCardBackend,
        )

        backend = machine.storage.backend
        mem = machine.memory
        seq_open = bool(mem.read(mm.IO_STORAGE_STATUS) & mm.STORAGE_STATUS_SEQ_OPEN)
        mode = mem.read(mm.IO_SEQ_MODE)
        mode_ch = chr(mode) if mode in (ord("I"), ord("O")) else "-"
        busy = "BUSY" if mem.read(mm.IO_STORAGE_STATUS) & mm.STORAGE_STATUS_BUSY else ""

        try:
            names = list(backend.catalog())
        except Exception:
            names = []

        if isinstance(backend, Fat32Backend):
            fs = mem.read(mm.IO_FS_STATUS)
            # NEW: one shared disk — do not label per-runtime catalogs
            header = (
                "Local card.img · source files"
                if runtime in TETHER_RUNTIMES
                else "Local card.img"
            )
            if fs & mm.FS_STATUS_MOUNTED:
                header += " FAT32"
            header += f" ({len(names)})"
            if seq_open:
                header += f"  #{mem.read(mm.IO_SEQ_CHANNEL)}:{mode_ch}"
            if busy:
                header += f"  {busy}"
        elif isinstance(backend, HostFileBackend):
            header = f"host:{backend.root.name} ({len(names)})"
        elif isinstance(backend, (SdCardBackend, MemoryBackend)):
            header = f"{type(backend).__name__} ({len(names)})"
        else:
            header = f"{type(backend).__name__} ({len(names)})"

        if not names:
            return f"{header}\n(empty)"
        return f"{header}\n" + "\n".join(names)

    @staticmethod
    def _storage_hint(machine: Machine, *, runtime: str = "PYTHON") -> str:
        from functional_model.engines.storage_engine import Fat32Backend, HostFileBackend

        backend = machine.storage.backend
        if isinstance(backend, Fat32Backend):
            n = len(backend.catalog())
            path = getattr(machine, "sd_image_path", None)
            where = Path(path).name if path else "card.img"
            return (
                f"Local image: {where} · {n} files · F12 Files. "
                + (
                    "TANG-BOARD uses the onboard microSD."
                    if runtime == "TANG-BOARD"
                    else "BOARD uses the computer’s physical SD card."
                    if runtime == "BOARD"
                    else "Simulators use this local image; storage/ contains source files."
                )
            )
        if isinstance(backend, HostFileBackend):
            return f"storage: host directory {backend.root}"
        return f"storage: {type(backend).__name__}"


# ============================================================================
# The application
# ============================================================================


class App:
    def __init__(
        self,
        machine: Machine,
        script: Path | None,
        run_it: bool,
        board=None,
    ) -> None:
        # Phase-2 Board owns the machine; phase-1 passes machine alone.
        self.board = board
        self.machine = board.machine if board is not None else machine
        self.monitor = Monitor(self.machine)
        self.slowmo = False
        # NEW: F7 µop-step — pause continuous run; each F7 advances one µop
        self.uop_step = False
        self._step_pending = False
        self._mid_uop_stmt = False
        self._frame_cycles_start = 0

        self.root = tk.Tk()
        title = "JMR BASIC COMPUTER"
        if board is not None and board.phase == 2:
            title += " (phase 2 / HDMI+USB+SD)"
        else:
            from functional_model.engines.storage_engine import Fat32Backend

            if isinstance(self.machine.storage.backend, Fat32Backend):
                title += " (microSD / FAT32)"
        self.root.title(title)
        self.root.configure(bg=BEZEL)
        self.key_help = tk.StringVar(master=self.root, value=shortcut_text())
        self.key_footer = tk.Label(self.root, textvariable=self.key_help,
            bg=BEZEL, fg=TITLE_FG, font=("Helvetica", 11), wraplength=940)
        self.key_footer.pack(side="bottom", fill="x", pady=6)
        if board is not None and board.phase == 2:
            self.screen = ScanoutScreen(self.root, board)
        else:
            self.screen = PhosphorScreen(self.root, self.machine)
        # NEW: HELP / LIST - MORE waits for a key like board DIR. Pump Tk so
        # keys reach the keyboard FIFO while execute_line is blocked on MORE.
        def _more_idle() -> None:
            try:
                blink_on = int(time.monotonic() * 2) % 2 == 0
                self.screen.update(blink_on)
                self.root.update()
            except tk.TclError:
                pass
            time.sleep(0.01)

        self.machine.more_idle = _more_idle
        self.hint = tk.Label(
            self.root,
            text="",
            bg=BEZEL, fg=TITLE_FG, font=("Helvetica", 11), wraplength=940,
        )
        self.hint.pack(pady=(2, 6))
        self._file_transfer_busy = False
        # NEW: fixed key help — pace/status lives on runtime_badge (both runtimes)
        self._hint_keys = ""
        # Runtime backend badge (PYTHON / SIM / BOARD). F9 cycles.
        from runtime import AsicSimBackend, BoardBackend, PythonBackend, SimBackend, T25SimBackend, TangBoardBackend

        # F9: PYTHON → FPGA-SIM → BOARD (T100 Nexys) → ASIC-SIM → TANG-SIM → TANG-BOARD.
        # F3 jumps to TANG-SIM (internal name T25-SIM). FPGA-SIM / BOARD stay T100.
        self._backends = [
            PythonBackend(self.machine),
            SimBackend(),
            BoardBackend(),
            AsicSimBackend(),
            T25SimBackend(),
            TangBoardBackend(),
        ]
        self._backend_index = 0
        self._sim_line_buf = ""
        # NEW: F11 / typed EDITOR → LOAD "EDITOR" on the machine (not a host window)
        self._editor_launching = False
        # NEW: detect catalog changes so PYTHON Fat32 flushes to shared card.img
        self._last_sd_catalog: list[str] | None = None
        self.runtime_badge = tk.Label(
            self.root,
            text="RUNTIME: PYTHON",
            bg=BEZEL,
            fg="#33FF33",
            font=("Menlo", 12, "bold"),
        )
        self.runtime_badge.pack(pady=(0, 4))
        # NEW V1.7.6: live key readout — held keys, last event (REPEAT tagged),
        # running autorepeat count. FIXED width: these windows are not
        # size-locked, so a free-width label would reflow the BASIC window on
        # every keystroke.
        self.key_status = tk.Label(
            self.root,
            text="",
            bg=BEZEL,
            fg="#FFE08A",
            font=("Menlo", 11),
            width=76,
            anchor="w",
        )
        self.key_status.pack(pady=(0, 4))
        self._refresh_runtime_badge()

        self.arch_window = tk.Toplevel(self.root)
        self.arch_window.title("JMR ARCHITECTURE MONITOR")
        self.arch_window.configure(bg=ARCH_BG)
        self.arch_key_footer = tk.Label(self.arch_window, textvariable=self.key_help,
            bg=ARCH_BG, fg=TITLE_FG, font=("Helvetica", 11), wraplength=940)
        self.arch_key_footer.pack(side="bottom", fill="x", pady=6)
        self.arch = ArchitectureView(self.arch_window, self.machine, self.monitor)
        self.arch.key_help = self.key_help
        self.arch.pace_mode = self._pace_mode()
        # NEW: Nexys UART up → start on BOARD so DIR/NEW paint the FPGA glass,
        # not PYTHON card.img. Tests set JMR_BOARD_PORT to a fake path. F9 cycles.
        for i, b in enumerate(self._backends):
            if b.name == "BOARD" and b.available:
                self._backend_index = i
                self._activate_runtime(b)
                break
        else:
            self._refresh_status_line(restore_hint=False)

        self.root.bind("<Key>", self.on_key)
        self.root.bind("<<Paste>>", self.on_paste)
        # Linux terminals often eat Ctrl-C as SIGINT before Tk sees <Key>.
        self.root.bind("<Control-c>", self._on_break_chord)
        self.root.bind("<Control-C>", self._on_break_chord)
        self.arch_window.bind("<Control-c>", self._on_break_chord)
        self.arch_window.bind("<Control-C>", self._on_break_chord)
        # NEW: F-keys must work when Architecture Monitor has focus. Bind ONLY on
        # the toplevel (its bindtag reaches the canvas child). Binding the canvas
        # too fired on_key TWICE per press — F8 toggled on+off, F9 skipped a
        # runtime — which looked like "function keys stop working".
        self.arch_window.bind("<Key>", self.on_key)
        self._last_key_sig = None  # duplicate-delivery guard (bindtag safety net)
        # NEW V1.7.6 (JS debugger parity): real-time key capture. KeyRelease
        # binds mirror the <Key> binds; X11 autorepeat is detectable here
        # (a held key resends KeyPress only), so "keysym already down on a
        # press" IS the repeat signal.
        self.root.bind("<KeyRelease>", self.on_key_release)
        self.arch_window.bind("<KeyRelease>", self.on_key_release)
        self._keys_down: set[str] = set()
        self._key_trace: deque = deque(maxlen=200)
        self._key_repeat_total = 0
        self._last_key_event = ""
        self._kbd_last_t = 0.0
        self._last_cap_sig = None  # capture-only dedup (never filters dispatch)
        self._last_break_at = 0.0
        # Terminal Ctrl-C is SIGINT, not a Tk key — same BREAK as Esc.
        import signal as _signal

        def _sigint(_signum, _frame) -> None:
            try:
                self.root.after(0, lambda: self._request_break(0x03))
            except Exception:
                pass

        try:
            _signal.signal(_signal.SIGINT, _sigint)
        except Exception:
            pass
        # Flush the FAT32 card so SAVE.DAT etc. survive the next launch.
        self.root.protocol("WM_DELETE_WINDOW", self._quit)
        # NEW: X / F10 hide the monitor (skip canvas heat) — does not quit BASIC
        self.arch_window.protocol("WM_DELETE_WINDOW", self._hide_arch_monitor)
        atexit.register(self._flush_sd)

        # BASIC left + focused; architecture monitor immediately to its right.
        self._place_windows()

        # Board already booted in Board.__init__; phase-1 boots here.
        if board is None:
            self.machine.boot()
        # Boot burned cycles and stamped heat; start the fade baseline clean.
        self.machine.cycles.reset()
        self.monitor.clear_activity()
        if script:
            # feed the file through the UART / USB so the monitor shows it arriving
            for line in script.read_text().splitlines():
                if line.strip():
                    self._receive(line + "\r")
            if run_it:
                self._receive("RUN\r")

        self._frame_cycles_start = self.machine.cycles.total
        self.root.after(FRAME_MS, self.loop)

    def _receive(self, data: str) -> None:
        """Host keystrokes: PYTHON uses UART/USB; SIM/BOARD use RuntimeBackend."""
        backend = self._backends[self._backend_index]
        if backend.name != "PYTHON":
            # NEW: while PCU is RUNNING, keys must enter the RTL FIFO for
            # PEEK(14400)/INKEY$ — do not echo_char (that painted a blinking
            # "monitor" cursor on the game glass) or buffer a command line.
            running_fn = getattr(backend, "is_program_running", None)
            inject = getattr(backend, "inject_key", None)
            if callable(running_fn) and callable(inject) and running_fn():
                try:
                    for ch in data:
                        if ch == "\r":
                            inject(0x0D)
                        elif ch in ("\x08", "\x7f"):
                            inject(0x08)
                        elif ch in ("\x11", "\x12", "\x13", "\x14"):
                            # NEW: arrows → FIFO for INKEY$/PEEK(14400) (17/18/19/20)
                            inject(ord(ch))
                        elif ch and 0x20 <= ord(ch) <= 0x7E:
                            inject(ord(ch))
                except (RuntimeError, OSError) as exc:
                    self.hint.configure(text=str(exc))
                return
            for ch in data:
                # Echo onto SIM/BOARD phosphor so typing is visible
                echo = getattr(backend, "echo_char", None)
                if callable(echo) and ch != "\r":
                    try:
                        echo(ch)
                    except Exception:
                        pass
                if ch == "\r":
                    # NEW: host EDITOR — swallow so RTL never sees a missing verb.
                    if self._try_host_editor_line(self._sim_line_buf):
                        n = len(self._sim_line_buf)
                        self._sim_line_buf = ""
                        self._kill_echoed_line(n)
                        continue
                    if callable(echo):
                        try:
                            echo("\r")
                        except Exception:
                            pass
                    line = self._sim_line_buf
                    self._sim_line_buf = ""
                    try:
                        backend.type_line(line)
                    except Exception as exc:
                        # SerialException (errno 5) used to dump a Tk traceback
                        # and drop DIR/NEW while VGA still showed the chip.
                        self.hint.configure(text=str(exc))
                elif ch in ("\x08", "\x7f"):
                    self._sim_line_buf = self._sim_line_buf[:-1]
                elif ch in ("\x11", "\x12", "\x13", "\x14"):
                    # NEW: arrows are FIFO/EDIT bytes, not typed BASIC text
                    pass
                else:
                    self._sim_line_buf += ch
            return
        if self.board is not None and self.board.phase == 2 and self.board.usb:
            # Strip trailing CR for inject_text path when caller already adds it.
            if data.endswith("\r"):
                self.board.usb.inject_text(data[:-1] + "\r")
            else:
                self.board.usb.inject_text(data)
        else:
            if self._try_host_editor_python(data):
                return
            self.machine.receive(data)
            # NEW: a keystroke arrived at the (modeled) PS/2 port — light the
            # pad + Kbd FIFO at every speed.  INKEY$/PEEK games never run an
            # INPUT µop, so key traffic was invisible on the monitor.
            self.monitor.touch("PHY_PS2", "KBD")

    def _glass_idle_for_editor(self) -> bool:
        """True at READY — do not steal EDITOR from INPUT / RUN / EDIT n."""
        backend = self._backends[self._backend_index]
        running_fn = getattr(backend, "is_program_running", None)
        if callable(running_fn) and running_fn():
            return False
        if backend.name == "PYTHON":
            if self.machine.pcu.status in (Status.RUNNING, Status.WAITING_INPUT):
                return False
            if getattr(self.machine.console, "edit_mode", False):
                return False
        return True

    def _try_host_editor_line(self, line: str) -> bool:
        """If `line` is EDITOR [name], LOAD the on-chip EDITOR.BAS. No RTL."""
        if self._editor_launching or not self._glass_idle_for_editor():
            return False
        from editor import parse_editor_command

        name = parse_editor_command(line)
        if name is None:
            return False
        self._open_host_editor(name or None)
        return True

    def _try_host_editor_python(self, data: str) -> bool:
        """Intercept EDITOR at CR on the PYTHON UART path; cancel the glass line."""
        if self._editor_launching or "\r" not in data or not self._glass_idle_for_editor():
            return False
        from editor import parse_editor_command

        body, _cr, rest = data.partition("\r")
        line = self.machine.console.buffer + body
        if parse_editor_command(line) is None:
            return False
        if body:
            self.machine.receive(body)
        self.machine.receive("\x18")
        self._try_host_editor_line(line)
        if rest:
            self._receive(rest)
        return True

    def _kill_echoed_line(self, n: int) -> None:
        """Backspace SIM/BOARD echo of a swallowed EDITOR line."""
        backend = self._backends[self._backend_index]
        echo = getattr(backend, "echo_char", None)
        if not callable(echo) or n <= 0:
            return
        for _ in range(n):
            try:
                echo("\x08")
            except Exception:
                break

    def _open_host_editor(self, filename: str | None = None) -> None:
        """LOAD/RUN storage EDITOR.BAS on the current runtime (FPGA program)."""
        self._editor_launching = True
        try:
            self._receive('LOAD "EDITOR"\r')
            self._receive("RUN\r")
            if filename:
                self._receive(filename + "\r")
        finally:
            self._editor_launching = False
        self.hint.configure(
            text="EDITOR on the machine — FILE? name · E edit · D cut · Y copy · P paste · S save · Q quit"
        )

    def _place_windows(self) -> None:
        """Put BASIC on the left (active), architecture monitor beside it."""
        self.root.update_idletasks()
        self.arch_window.update_idletasks()
        gap = 8
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        basic_w = self.root.winfo_reqwidth()
        basic_h = self.root.winfo_reqheight()
        arch_w = self.arch_window.winfo_reqwidth()
        x0 = max(0, min(40, screen_w - basic_w - arch_w - gap))
        y0 = max(0, min(40, screen_h - basic_h))
        self.root.geometry(f"+{x0}+{y0}")
        arch_h = min(self.arch_window.winfo_reqheight(), max(300, screen_h - y0 - 60))
        self.arch_window.geometry(f"{arch_w}x{arch_h}+{x0 + basic_w + gap}+{y0}")
        # Brief topmost so macOS brings BASIC forward, then release it.
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.update()
        self.root.attributes("-topmost", False)
        self.root.focus_force()
        self.screen.canvas.focus_set()

    def _arch_visible(self) -> bool:
        """NEW: False when X/F10 hid the monitor — loop skips all canvas work."""
        try:
            return (
                self.arch_window.winfo_exists()
                and self.arch_window.state() != "withdrawn"
            )
        except tk.TclError:
            return False

    def _hide_arch_monitor(self) -> None:
        """NEW: withdraw monitor + drop F8 story so the core is not held."""
        self.arch.cancel_story()
        self.arch.packets_enabled = False
        try:
            self.arch.packets.clear()
        except Exception:
            pass
        # NEW: SIM must not stay in arch_hold after the window disappears
        for b in self._backends:
            if getattr(b, "name", "") in ("FPGA-SIM", "ASIC-SIM", "T25-SIM"):
                b.arch_hold = False
        self.arch_window.withdraw()
        self.hint.configure(text="Architecture Monitor hidden · F10 to show")

    def _show_arch_monitor(self) -> None:
        """NEW: F10 restore — place beside BASIC and refresh next loop frame."""
        self.arch_window.deiconify()
        self.arch_window.lift()
        self._place_windows()
        self.hint.configure(text=self._hint_keys)

    def _toggle_arch_monitor(self) -> None:
        """NEW: F10 — hide/show Architecture Monitor (faster when hidden)."""
        if self._arch_visible():
            self._hide_arch_monitor()
        else:
            self._show_arch_monitor()

    def _pace_mode(self) -> str:
        """NEW: shared pace token — RUN | F7 | F8 (same on PYTHON and FPGA-SIM)."""
        if self.uop_step:
            return "F7"
        if self.slowmo:
            return "F8"
        return "RUN"

    def _pace_status_text(self) -> str:
        """NEW: clear human pace for the BASIC computer status line."""
        pace = self._pace_mode()
        if pace == "F7":
            return "F7 HOLD — press F7 for next µop · F6 resume"
        if pace == "F8":
            return "F8 SLOW — one statement at a time · F8 off / F6 resume"
        return "RUN"

    def _refresh_status_line(self, *, restore_hint: bool = True) -> None:
        """NEW: one status line for both runtimes — runtime · pace.

        Badge is the status; hint stays the fixed key help (unless a temporary
        error/BREAK left it alone — restore_hint=False).
        """
        backend = self._backends[self._backend_index]
        colors = {
            "PYTHON": "#33FF33",
            "FPGA-SIM": "#33AAFF",
            "BOARD": "#FFAA33",
            "ASIC-SIM": "#FF66CC",  # NEW: Rev A ASIC Verilator
            "T25-SIM": "#66FFCC",  # F9 shows TANG-SIM
            "TANG-BOARD": "#FFCC66",
        }
        fg = colors.get(backend.name, "#FFFFFF")
        if not backend.available:
            fg = "#666666"
        runtime = backend.name
        # NEW: FPGA-SIM badge shows SYNTHESIS/DPI flavor; ASIC-SIM is its own label.
        if backend.name == "FPGA-SIM":
            try:
                from runtime.sim_backend import server_flavor

                flavor = server_flavor()
                if flavor == "PATCH":  # V1.8.4: default flavour, plain label
                    runtime = "FPGA-SIM"
                elif flavor == "SYNTHESIS":
                    runtime = "FPGA-SIM (SYNTHESIS)"
                elif flavor == "DPI":
                    runtime = "FPGA-SIM (DPI)"
                else:
                    runtime = "FPGA-SIM (override)"
            except Exception:
                pass
            runtime = f"{runtime} · T100"
        elif backend.name == "BOARD":
            runtime = "BOARD (T100 Nexys)"
        elif backend.name == "ASIC-SIM":
            runtime = "ASIC-SIM"
            try:
                from runtime.asic_sim_backend import _ASIC_PATCH_SERVER
                from runtime.sim_backend import _factory_runtime

                if not _factory_runtime() and _ASIC_PATCH_SERVER.is_file():
                    runtime = "ASIC-SIM"  # V1.8.4: default flavour, plain label
                else:
                    runtime = "ASIC-SIM (Rev A)"
            except Exception:
                runtime = "ASIC-SIM (Rev A)"
        elif backend.name == "T25-SIM":
            runtime = "TANG-SIM"
        elif backend.name == "TANG-BOARD":
            runtime = "TANG-BOARD (HDMI live)"
        pace = self._pace_status_text()
        # TANG-BOARD has no F7/F8; "RUN" here was F6 pace and looked like
        # LEVEL2_S was executing. Show the tether PCU (IDLE = HDMI READY).
        if backend.name == "TANG-BOARD":
            rs = getattr(self, "_remote_stats", None) or {}
            if rs:
                pace = self._pcu_status_label(rs)
            else:
                pace = "IDLE"
        self.runtime_badge.configure(
            text=f"RUNTIME: {runtime}  ·  {pace}",
            fg=fg,
        )
        # NEW: window title names the computer so PYTHON vs BOARD is not a badge-only secret
        try:
            self.root.title(f"JMR BASIC COMPUTER · {runtime}")
        except Exception:
            pass
        # Keep Architecture Monitor in lockstep with the BASIC computer badge
        # (arch may not exist yet during App.__init__)
        arch = getattr(self, "arch", None)
        if arch is not None:
            arch.pace_mode = self._pace_mode()
        self._hint_keys = ""
        self.key_help.set(shortcut_text(backend.name))
        if restore_hint:
            self.hint.configure(text="")

    def _refresh_runtime_badge(self) -> None:
        # NEW: badge now carries pace too — shared path for PYTHON + FPGA-SIM
        self._refresh_status_line(restore_hint=False)

    def _cycle_runtime(self) -> None:
        n = len(self._backends)
        start = self._backend_index
        for _ in range(n):
            self._backend_index = (self._backend_index + 1) % n
            if self._backends[self._backend_index].available:
                break
        else:
            # No other available — try next and show why
            self._backend_index = (start + 1) % n
            backend = self._backends[self._backend_index]
            hints = {
                "FPGA-SIM": "FPGA-SIM needs `make -C sim sim_server_synth`",
                "BOARD": "BOARD (T100 Nexys): plug PROG USB or run `make board`",
                "ASIC-SIM": "ASIC-SIM needs `make -C sim sim_server_asic`",
                "T25-SIM": "TANG-SIM needs `make -C sim sim_server_t25`",
                "TANG-BOARD": "TANG-BOARD: plug MCU USB-C (not FPGA USB-C)",
            }
            self.hint.configure(
                text=hints.get(backend.name, f"{backend.name} unavailable")
            )
            self._backend_index = start
            self._refresh_runtime_badge()
            return
        backend = self._backends[self._backend_index]
        self._activate_runtime(backend)

    def _select_runtime_named(self, name: str) -> None:
        """F3 jumps to TANG-SIM (internal name T25-SIM) without cycling F9."""
        idx = next(
            (i for i, b in enumerate(self._backends) if getattr(b, "name", "") == name),
            None,
        )
        if idx is None:
            self.hint.configure(text=f"{name} not in GUI backends")
            return
        backend = self._backends[idx]
        if not backend.available:
            hints = {
                "T25-SIM": "TANG-SIM needs `make -C sim sim_server_t25` then restart the GUI",
            }
            self.hint.configure(text=hints.get(name, f"{name} unavailable"))
            return
        if self._backend_index == idx:
            shown = {
                "T25-SIM": "TANG-SIM",
                "TANG-BOARD": "TANG-BOARD",
                "BOARD": "BOARD (T100 Nexys)",
            }.get(backend.name, backend.name)
            self.hint.configure(
                text=f"RUNTIME: {shown} (already) · F9 cycle · traces → "
                f"{backend.trace_path() or '(none)'}"
            )
            return
        self._backend_index = idx
        self._activate_runtime(backend)

    def _activate_runtime(self, backend) -> None:
        # NEW: remount card.img so SAVEs from the other runtime show up
        remount = getattr(backend, "remount_card", None)
        if callable(remount):
            try:
                remount()
            except Exception:
                pass
        # BOARD / TANG-BOARD have no µop teach path
        if backend.name in TETHER_RUNTIMES:
            self.uop_step = False
            self._step_pending = False
            self.slowmo = False
            self.arch.cancel_story()
            for other in self._backends:
                if other is backend:
                    continue
                rel = getattr(other, "release_uart", None)
                if callable(rel) and getattr(other, "name", "") in TETHER_RUNTIMES:
                    try:
                        rel()
                    except Exception:
                        pass
            if backend.name == "TANG-BOARD":
                try:
                    backend.attach()
                except Exception:
                    pass
            elif backend.name == "BOARD" and not backend.available:
                try:
                    backend._try_reopen()
                except Exception:
                    pass
        shown = {
            "FPGA-SIM": "FPGA-SIM · T100",
            "BOARD": "BOARD (T100 Nexys)",
            "T25-SIM": "TANG-SIM",
            "TANG-BOARD": "TANG-BOARD",
        }.get(backend.name, backend.name)
        self._refresh_runtime_badge()
        self.hint.configure(
            text=f"RUNTIME: {shown} · F9 cycle · traces → "
            f"{backend.trace_path() or '(none)'}"
        )
        # NEW: badge already has pace; next loop frame restores fixed key hint
        self.arch.pace_mode = self._pace_mode()
        # Force full screen redraw on switch
        if hasattr(self.screen, "previous"):
            self.screen.previous = [None] * len(self.screen.previous)

    # -- keyboard -> UART ------------------------------------------------------

    def _capture_key(self, event: tk.Event, *, down: bool) -> None:
        """V1.7.6 key capture: held-set, autorepeat tag, trace, heat, log.

        Repeat detection is "keysym already in _keys_down on a press" — X11
        detectable autorepeat resends KeyPress only, never an interleaved
        KeyRelease, so a held key never looks like a fresh press. F-keys are
        GUI chrome (never reach the machine) and do not stamp Keyboard heat;
        Escape DOES (BREAK — KEY 0x1B, same as the FPGA USB keyboard).
        """
        keysym = event.keysym
        sig = (
            getattr(event, "serial", None),
            getattr(event, "time", None),
            keysym,
            down,
        )
        if sig == self._last_cap_sig:
            return
        self._last_cap_sig = sig
        repeat = False
        if down:
            repeat = keysym in self._keys_down
            if repeat:
                self._key_repeat_total += 1
            else:
                self._keys_down.add(keysym)
        else:
            self._keys_down.discard(keysym)
        t = time.monotonic()
        is_fkey = keysym.startswith("F") and keysym[1:].isdigit()
        if not is_fkey:
            self._kbd_last_t = t
        self._key_trace.append((t, keysym, down, repeat))
        self._last_key_event = (
            f"{keysym} {'DOWN' if down else 'UP'}{' REPEAT' if repeat else ''}"
        )
        # Capture into the active backend's flight recorder when it has one
        # (SIM + BOARD do; PYTHON keeps the in-memory trace only) — so a
        # held-key storm can be lined up against a fault by timestamp.
        note = getattr(self._backends[self._backend_index], "_note", None)
        if note is not None:
            try:
                note(
                    f"KEY {'DOWN' if down else 'UP'} keysym={keysym} "
                    f"repeat={repeat} t={t:.3f}"
                )
            except Exception:
                pass
        self._refresh_key_status()

    def _refresh_key_status(self) -> None:
        held = " ".join(sorted(self._keys_down)) or "(none)"
        text = (
            f"KEYS held:[{held}]  last:{self._last_key_event or '(none yet)'}"
            f"  repeats={self._key_repeat_total}"
        )
        if len(text) > 76:
            text = text[:75] + "…"
        try:
            self.key_status.configure(text=text)
        except tk.TclError:
            pass

    def on_key_release(self, event: tk.Event) -> None:
        self._capture_key(event, down=False)

    def _open_files(self):
        if getattr(self, '_file_transfer_busy', False): return
        from runtime.file_window import FileWindow
        existing = getattr(self, '_file_window', None)
        if existing is not None and existing.window.winfo_exists():
            existing.refresh_destination(); existing.window.lift(); return
        self._file_window = FileWindow(self)

    def on_key(self, event: tk.Event) -> None:
        if getattr(self, '_file_transfer_busy', False): return "break"
        keysym = event.keysym
        # NEW: swallow duplicate deliveries of the SAME physical F-key press (a
        # key event can reach us via more than one bindtag; F8 double-toggle =
        # "broken"). Only F-keys: normal typing must never be filtered.
        if keysym.startswith("F") and keysym[1:].isdigit():
            sig = (getattr(event, "serial", None), getattr(event, "time", None), keysym)
            if sig == self._last_key_sig:
                return
            self._last_key_sig = sig
        # NEW V1.7.6: real-time key capture (display + trace + Keyboard-block
        # heat). Own dedup sig so a bindtag double-delivery cannot inflate the
        # repeat count; NEVER filters dispatch below.
        self._capture_key(event, down=True)
        if keysym == "F1":
            from tkinter import messagebox
            messagebox.showinfo("Keyboard shortcuts", KEY_DETAILS, parent=self.root)
            return "break"
        if keysym == "F12":
            self._open_files()
            return "break"
        # NEW: F6 resumes continuous run (exits µop-step)
        if keysym == "F3":
            self._select_runtime_named("T25-SIM")
            return
        if keysym in ("F4", "F5"):
            backend = self._backends[self._backend_index]
            try:
                from runtime.chip_debug import ChipDebug
                debug = ChipDebug(backend)
                backend._chip_pause_used = True
                if keysym == "F4":
                    status = debug.pause()
                    self.hint.configure(text="Chip paused before next statement" if status & 4 else "Chip is idle")
                else:
                    debug.step()
                    self.hint.configure(text="Chip: execute one statement, then pause")
                backend._chip_pause_used = True
            except Exception as exc:
                self.hint.configure(text=str(exc))
            return "break"
        if keysym == "F6":
            backend = self._backends[self._backend_index]
            if getattr(backend, "_chip_pause_used", False):
                try:
                    from runtime.chip_debug import ChipDebug
                    ChipDebug(backend).resume()
                    backend._chip_pause_used = False
                except Exception as exc:
                    self.hint.configure(text=str(exc))
                    return "break"
            self.uop_step = False
            self._step_pending = False
            # NEW: do NOT clear _mid_uop_stmt here — the core may be mid-routine
            # and forgetting that made full speed re-decode from the token
            # pointer into the wrong routine (?SN ERROR IN 4380). The loop's
            # full-speed path drains the statement µop-by-µop first.
            self.arch.cancel_story()
            backend = self._backends[self._backend_index]
            if backend.name in ("FPGA-SIM", "ASIC-SIM", "T25-SIM"):
                backend.arch_step_mode = False
                backend.arch_step_pending = False
            self._refresh_status_line()
            return
        # NEW: F7 = µop-step mode; each press advances one µop
        if keysym == "F7":
            backend = self._backends[self._backend_index]
            if backend.name in TETHER_RUNTIMES:
                self.hint.configure(
                    text="F7 micro-op stepping is available in simulators only."
                )
                return
            if not self.uop_step:
                self.uop_step = True
                # NEW: keep _mid_uop_stmt as-is — resetting it while the core sat
                # mid-routine forced a re-decode, so F7 "jumped" instead of
                # stepping the next µop of the current statement.
                self.arch.cancel_story()  # F8 narration yields to live stepping
            # Re-assert every press (survives F9 / focus / stale flags)
            self._step_pending = True
            if backend.name in ("FPGA-SIM", "ASIC-SIM", "T25-SIM"):
                backend.arch_step_mode = True
                backend.arch_step_pending = True
            self._refresh_status_line()
            return
        # F8 toggles slow-motion pacing from the cycle cost model.
        if keysym == "F8":
            backend = self._backends[self._backend_index]
            if backend.name in TETHER_RUNTIMES:
                self.hint.configure(
                    text="F8 slow mode is available in simulators only."
                )
                return
            self.slowmo = not self.slowmo
            # NEW: F8-on takes over from F7 µop-step — the loop gives uop_step
            # precedence, so pressing F8 while stepping used to do NOTHING
            # (only the hint changed).  Mirrors F7 taking over from F8.
            if self.slowmo and self.uop_step:
                self.uop_step = False
                self._step_pending = False
            # NEW: clear FPGA-SIM clock budget so on↔off never inherits a stale delay
            for b in self._backends:
                if getattr(b, "name", "") in ("FPGA-SIM", "ASIC-SIM", "T25-SIM"):
                    b.arch_slowmo = bool(self.slowmo)
                    b.arch_hold = False
                    b.last_poll_cycles = 0
                    # NEW: F8-on leaves step mode (see uop_step clear above)
                    if self.slowmo:
                        b.arch_step_mode = False
                        b.arch_step_pending = False
            self._refresh_status_line()
            # Turning F8 off: stop narration; the loop's full-speed path drains
            # any half-done statement before machine.tick() (?SN ERROR IN 4380)
            if not self.slowmo:
                self.arch.cancel_story()
            return
        # F9 cycles PYTHON → SIM → BOARD (skips unavailable with a flash).
        if keysym == "F9":
            self._cycle_runtime()
            return
        # NEW: F10 hide/show Architecture Monitor (skips canvas heat when hidden)
        if keysym == "F10":
            self._toggle_arch_monitor()
            return
        # NEW: F11 LOAD/RUN EDITOR.BAS on the glass (FPGA program, no extra RTL)
        if keysym == "F11":
            self._open_host_editor()
            return
        # Ctrl-C / Esc = BREAK. FPGA kbd latches 0x03 / 0x1B (jmr_core)
        # break_catch). Esc used to send 0x18 (FM kill-line) and never
        # reached the BOARD FIFO; Ctrl-C flashed the hint because BOARD
        # had no break_request(). On macOS Tk, event.char is often empty
        # for Control chords, so also match Control+c via state (0x4).
        if (
            keysym == "Escape"
            or event.char == "\x03"
            or ((event.state & 0x4) and keysym.lower() == "c")
        ):
            self._request_break(0x1B if keysym == "Escape" else 0x03)
            return
        if keysym in ("Return", "KP_Enter"):
            self._receive("\r")
        elif keysym == "BackSpace":
            self._receive("\x08")
        elif keysym == "Delete":
            self._receive("\x7f")
        elif keysym == "Left":
            # NEW V1.6: EDIT mid-line cursor (console KEY_LEFT); RUN → INKEY$ 17
            self._receive("\x11")
        elif keysym == "Right":
            self._receive("\x12")
        elif keysym == "Up":
            # NEW: INKEY$/PEEK(14400) CHR$(19) while RUN
            self._receive("\x13")
        elif keysym == "Down":
            self._receive("\x14")
        elif event.char and 0x20 <= ord(event.char) <= 0x7E:
            self._receive(event.char)

    def _on_break_chord(self, event: tk.Event):
        """<Control-c> bind — Linux often never delivers that chord to <Key>."""
        self._capture_key(event, down=True)
        self._request_break(0x03)
        return "break"

    def _request_break(self, code: int) -> None:
        """Esc / Ctrl-C → BREAK. Same bytes as the Nexys USB keyboard."""
        now = time.monotonic()
        if now - getattr(self, "_last_break_at", 0.0) < 0.05:
            return
        self._last_break_at = now
        self._sim_line_buf = ""
        backend = self._backends[self._backend_index]
        if backend.name == "PYTHON":
            if self.machine.pcu.status in (Status.RUNNING, Status.WAITING_INPUT):
                self.machine.request_break()
            elif code == 0x1B:
                # Idle FM: keep Level II kill-line (READY does not honour BREAK).
                self._receive("\x18")
            return
        brk = getattr(backend, "break_request", None)
        if callable(brk):
            try:
                brk(code)
            except TypeError:
                brk()
            except Exception as exc:
                self.hint.configure(text=str(exc))
        else:
            self.hint.configure(text="BREAK")

    def on_paste(self, _event: tk.Event) -> None:
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            return
        self._receive(text.replace("\r\n", "\r").replace("\n", "\r"))

    def _apply_pcu_outcome(self, outcome) -> None:
        """NEW: map sequencer Outcome → PCU Status after one µop (F7 path)."""
        from functional_model.sequencer import Outcome

        m = self.machine
        pcu = m.pcu
        if outcome is Outcome.ERROR:
            pcu.status = Status.ERROR
            self._mid_uop_stmt = False
            return
        if outcome is Outcome.STALL:
            m.registers.stalled = True
            pcu.status = Status.WAITING_INPUT
            # Stay mid-statement — clearing this made F8 re-decode and abandon INPUT
            self._mid_uop_stmt = True
            return
        if outcome is Outcome.HALT:
            pcu.status = Status.HALTED
            self._mid_uop_stmt = False
            m.console.ready()
            m.console.prompt()
            return
        if outcome in (Outcome.CONTINUE, Outcome.CONTINUE_HERE):
            self._mid_uop_stmt = False
            pcu.status = Status.RUNNING
            return
        # None = still inside the statement
        pcu.status = Status.RUNNING

    def _python_uop_step(self) -> int:
        """NEW: advance exactly one micro-op (or accept one console line)."""
        from functional_model.errors import BasicError
        from functional_model.sequencer import Outcome

        m = self.machine
        pcu = m.pcu
        seq = pcu.sequencer
        regs = m.registers
        before = m.cycles.total
        m.uart.poll(m.keyboard)

        if pcu.status is Status.WAITING_INPUT:
            # Same order as Machine.tick: feed the line editor, then resume the
            # stalled INPUT_LINE (it re-stalls on its own until a line arrives).
            m.console.poll()
            if regs.stalled:
                regs.stalled = False
                outcome = seq.step_one()
                if outcome is not None:
                    self._apply_pcu_outcome(outcome)
                else:
                    self._mid_uop_stmt = True
                    pcu.status = Status.RUNNING
            return m.cycles.total - before

        if pcu.status is not Status.RUNNING:
            # ERROR / HALTED / READY — still allow stepping out of ERROR via poll path
            if pcu.status is Status.ERROR:
                # NEW: F7 after SN error — clear to READY so the next line can run
                pcu.status = Status.HALTED
                m.pending_error = None
                m.console.ready()
                m.console.prompt()
                return 0
            m.console.poll()
            line = m.console.take_line()
            if line is None:
                return 0
            # Start the line; for RUN / direct stmt enter RUNNING then one µop
            old_limit = m.statement_limit
            old_exec = m._execute

            def _slice_one():
                if pcu.status in (Status.WAITING_INPUT, Status.RUNNING):
                    self._advance_one_uop_core()

            m.statement_limit = 1
            m._execute = _slice_one
            try:
                m.execute_line(line)
            finally:
                m._execute = old_exec
                m.statement_limit = old_limit
            return m.cycles.total - before

        self._advance_one_uop_core()
        return m.cycles.total - before

    def _advance_one_uop_core(self) -> None:
        """NEW: one sequencer.step_one while PCU is RUNNING."""
        from functional_model.errors import BasicError

        m = self.machine
        pcu = m.pcu
        seq = pcu.sequencer
        regs = m.registers
        try:
            if regs.stalled:
                # Mirror PCU.step: clear the stall, resume the same statement.
                # INPUT_LINE re-stalls by itself until the console has a line.
                regs.stalled = False
                outcome = seq.step_one()
                if outcome is not None:
                    self._apply_pcu_outcome(outcome)
                else:
                    self._mid_uop_stmt = True
                    pcu.status = Status.RUNNING
                return
            if not self._mid_uop_stmt:
                if not pcu._locate_statement():
                    pcu.status = Status.HALTED
                    m.console.ready()
                    m.console.prompt()
                    return
                entry = pcu._decode()
                regs.micro_pc = entry
                regs.statement_entry = entry
                regs.branched = False
                m.trace.note_statement_start()
                self._mid_uop_stmt = True
            outcome = seq.step_one()
            if outcome is not None:
                self._apply_pcu_outcome(outcome)
            else:
                pcu.status = Status.RUNNING
        except BasicError as error:
            m.pending_error = error
            pcu.status = Status.ERROR
            self._mid_uop_stmt = False

    def _python_run_statement(self) -> list[tuple[str, int]]:
        """NEW: F8 story — run ONE whole statement; return its (µop, µPC) list.

        µPC is sampled before each step (post-decode), so it is the address of
        the µop that executed — the story replay walks these in the MICRO box.
        """
        m = self.machine
        regs = m.registers
        pairs: list[tuple[str, int]] = []
        for _ in range(400):  # statements are dozens of µops; bound for safety
            if m.pcu.status is not Status.RUNNING:
                break
            upc = regs.micro_pc if self._mid_uop_stmt else None
            c0 = m.cycles.total
            self._advance_one_uop_core()
            if m.cycles.total == c0 and not self._mid_uop_stmt:
                break  # nothing retired (end of program → HALTED)
            if upc is None:
                upc = regs.statement_entry  # first µop = routine entry
            pairs.append((str(self.monitor.last_micro_op), upc))
            if not self._mid_uop_stmt:
                break  # END_STMT / NEXT_STATEMENT — statement complete
        return pairs

    def _finish_python_statement(self) -> None:
        """NEW: drain a half-done statement before continuous machine.tick().

        F7/F8 stop on µop boundaries, but PCU.step() always re-decodes from the
        token pointer — mid-statement that lands in the wrong routine (NEXT
        tokens decoded as LET → ?SN ERROR IN 4380 when leaving slow-mo).
        A stalled INPUT_LINE is left alone: PCU.step()'s own resume path
        continues it correctly without re-decoding.
        """
        m = self.machine
        for _ in range(400):
            if not self._mid_uop_stmt or m.pcu.status is not Status.RUNNING:
                return
            self._advance_one_uop_core()

    # -- the frame loop ----------------------------------------------------------

    def loop(self) -> None:
        if getattr(self, "_file_transfer_busy", False):
            self.root.after(FRAME_MS, self.loop)
            return
        machine = self.machine
        backend = self._backends[self._backend_index]
        blink_on = int(time.monotonic() * 2) % 2 == 0
        # NEW: dots only fly in slow-mo / µop-step on PYTHON + FPGA-SIM
        # (BOARD has no µop stream — do not invent FM heat / packets)
        teach_ok = backend.name in ("PYTHON", "FPGA-SIM", "ASIC-SIM", "T25-SIM")
        # NEW: X/F10 hide — skip ALL monitor canvas work for speed
        arch_on = self._arch_visible()
        if arch_on:
            self.arch.packets_enabled = bool(teach_ok and (self.slowmo or self.uop_step))
            # NEW: same pace token on BASIC badge + Architecture Monitor PCU
            self.arch.pace_mode = self._pace_mode()
        self._refresh_status_line(restore_hint=False)
        if backend.name == "PYTHON":
            before = machine.cycles.total
            if self.uop_step:
                if self._step_pending:
                    self._step_pending = False
                    self._python_uop_step()
                    # NEW: pulse the monitor — this press must animate even if
                    # the µop name repeats (EVAL,EVAL,… loops looked dead)
                    if arch_on:
                        self.arch.step_flash = True
                delta = machine.cycles.total - before
            elif self.slowmo:
                # NEW: F8 statement story — run ONE whole statement, then hold
                # the core while the monitor narrates exactly that statement.
                # The narration is a bounded timeline (chase + µop walk), so it
                # always drains and the next statement follows: no stuck F8.
                if arch_on and self.arch.story_active():
                    if machine.pcu.status is Status.WAITING_INPUT:
                        # keep INPUT echo/resume live during narration
                        self._python_uop_step()
                elif machine.pcu.status is Status.RUNNING:
                    pairs = self._python_run_statement()
                    if arch_on and pairs:
                        self.arch.begin_story(pairs)
                else:
                    # READY prompt / WAITING_INPUT: console lines, INPUT resume
                    self._python_uop_step()
                delta = 0  # the story clock paces F8; frames stay at FRAME_MS
            else:
                # NEW: F7/F8 stop on µop boundaries; machine.tick() would
                # re-decode a half-done statement from the token pointer and
                # land in the wrong routine (?SN ERROR IN 4380 after leaving
                # slow-mo) — finish the statement µop-by-µop first.
                self._finish_python_statement()
                for _ in range(TICKS_PER_FRAME):
                    machine.tick()
                    if machine.pcu.status is not Status.RUNNING:
                        break
                delta = machine.cycles.total - before
            self.screen.update(blink_on)
        else:
            # SIM / BOARD: poll backend and paint its screen, not the FM VRAM
            # F7 step mode is handled inside SimBackend.poll via arch_step_*
            if backend.name in ("FPGA-SIM", "ASIC-SIM", "T25-SIM"):
                # F7 = one µop per press.  F8 = statement story: poll runs ONE
                # statement (arch_slowmo) and is then held (arch_hold) while the
                # monitor narrates it — same behavior as the PYTHON runtime.
                if self.uop_step:
                    backend.arch_slowmo = False
                    backend.arch_hold = False
                    backend.arch_step_mode = True
                    if self._step_pending:
                        backend.arch_step_pending = True
                        self._step_pending = False
                else:
                    backend.arch_step_mode = False
                    backend.arch_slowmo = bool(self.slowmo)
                    backend.arch_hold = arch_on and self.arch.story_active()
            try:
                backend.poll()
            except Exception:
                pass
            # NEW: F8 statement story — narrate the statement this poll just ran
            if backend.name in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and self.slowmo and not self.uop_step:
                pairs = getattr(backend, "last_stmt_uops", None)
                if pairs:
                    backend.last_stmt_uops = []
                    if arch_on:
                        self.arch.begin_story(pairs)
            # NEW: F7 pulse + same status line as PYTHON (no FPGA-only hint text)
            if (backend.name in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and self.uop_step
                    and getattr(backend, "arch_step_moved", False)):
                backend.arch_step_moved = False
                # NEW: pulse the monitor — this press must animate even if the
                # µop name repeats (INVADERS parks in EVAL,EVAL,… and F7
                # looked completely dead in FPGA-SIM)
                if arch_on:
                    self.arch.step_flash = True
                self.hint.configure(text=self._hint_keys)
            if (backend.name in ("FPGA-SIM", "ASIC-SIM", "T25-SIM") and self.uop_step
                    and getattr(backend, "arch_step_idle", False)):
                backend.arch_step_idle = False
                # Detail stays on the shared status badge — tip in the hint only
                st = {}
                try:
                    live = getattr(backend, "live_state", None)
                    st = live() if callable(live) else {}
                except Exception:
                    st = {}
                if st.get("waiting"):
                    self.hint.configure(
                        text="F7 HOLD · WAITING INPUT — type in BASIC window, then F7"
                    )
                elif st.get("halted") or not st.get("running"):
                    self.hint.configure(
                        text="F7 HOLD · not RUNNING — type RUN (or a line), then F7"
                    )
            text = backend.screen_text()
            cur = None
            # NEW: hide block cursor while PCU RUNNING (Invaders etc.) — matches
            # FM _draw_cursor which suppresses during Status.RUNNING.  INPUT wait
            # and READY still show the blink.
            running_fn = getattr(backend, "is_program_running", None)
            if not (callable(running_fn) and running_fn()):
                cur_fn = getattr(backend, "cursor", None)
                if callable(cur_fn):
                    try:
                        raw = cur_fn()
                        cur = None if raw is None else int(raw)
                    except Exception:
                        cur = None
            if hasattr(self.screen, "update_from_text"):
                cp = None
                cp_fn = getattr(backend, "color_plane_bytes", None)
                if callable(cp_fn):
                    try:
                        cp = cp_fn()
                    except Exception:
                        cp = None
                # NEW: COLOR FG for text ink (FPGA-SIM INK? / host color_fg)
                fg = None
                fg_fn = getattr(backend, "color_fg", None)
                if callable(fg_fn):
                    try:
                        fg = int(fg_fn())
                    except Exception:
                        fg = None
                bg = None
                bg_fn = getattr(backend, "color_bg", None)
                if callable(bg_fn):
                    try:
                        bg = int(bg_fn())
                    except Exception:
                        bg = None
                self.screen.update_from_text(
                    text, blink_on, cursor=cur, color_plane=cp, color_fg=fg,
                    color_bg=bg,
                )
            else:
                self.screen.update(blink_on)
            # NEW: F8 pacing comes from the story timeline, not a cycle delay —
            # frames must keep flowing at FRAME_MS for the narration to animate
            delta = 0
        # NEW: keep one shared card.img — flush PYTHON writes / pull FPGA-SIM SPI
        # writes so the microSD panel updates immediately (SCOTTADV SAVE.DAT).
        self._sync_shared_card(backend)
        if arch_on:
            remote = None if backend.name == "PYTHON" else backend.screen_text()
            # NEW: SIM backend supplies µop activity stamps + last µop name so
            # the BASIC PROCESSOR CORE lights up while the Verilator core runs
            act_fn = getattr(backend, "activity", None)
            stats_fn = getattr(backend, "memory_stats", None)
            # NEW: SimBackend host Machine has the LOADed program; GUI FM is idle
            host = getattr(backend, "host_machine", None)
            self.arch.update(
                runtime=backend.name, remote_screen=remote,
                remote_activity=act_fn() if callable(act_fn) else None,
                remote_uop=getattr(backend, "last_uop", None),
                remote_stats=stats_fn() if callable(stats_fn) else None,
                remote_host=host if backend.name != "PYTHON" else None,
                kbd_last_t=self._kbd_last_t,
            )
        delay = FRAME_MS
        if self.slowmo and delta > 0:
            delay = max(FRAME_MS, int(1000.0 * delta / SLOWMO_CYCLES_PER_SEC))
            # NEW: cap so F8 on→off never leaves a multi-second frozen frame
            delay = min(delay, 400)
        self.root.after(delay, self.loop)

    def _sync_shared_card(self, backend) -> None:
        """NEW: one card.img for PYTHON + FPGA-SIM — flush/remount as needed."""
        # FPGA-SIM: SPI writes already flushed in poll(); remount PYTHON view
        consume = getattr(backend, "consume_card_dirty", None)
        if callable(consume) and consume():
            py = self._backends[0]
            remount = getattr(py, "remount_card", None)
            if callable(remount):
                try:
                    remount()
                except Exception:
                    pass
            self._last_sd_catalog = None  # force panel refresh

        # PYTHON: when catalog grows (SAVE / adventure SAVE.DAT), persist now
        try:
            names = list(self.machine.storage.catalog())
        except Exception:
            return
        if self._last_sd_catalog is None:
            self._last_sd_catalog = names
            return
        if names == self._last_sd_catalog:
            return
        self._last_sd_catalog = names
        self._flush_sd()
        # Tell FPGA-SIM to reload SPI image so LOAD/OPEN see PYTHON's SAVE
        for b in self._backends:
            if getattr(b, "name", "") in ("FPGA-SIM", "ASIC-SIM", "T25-SIM"):
                remount = getattr(b, "remount_card", None)
                if callable(remount):
                    try:
                        remount()
                    except Exception:
                        pass
                break

    def _flush_sd(self) -> None:
        """Write the in-memory card image back to disk (if we have a path)."""
        path = getattr(self.machine, "sd_image_path", None)
        card = getattr(self.machine, "sd_card", None)
        if path is None or card is None:
            return
        try:
            card.save_image(Path(path))
        except OSError:
            pass

    def _quit(self) -> None:
        self._flush_sd()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def attach_project_sd(machine: Machine, sd_image: Path | None = None):
    """Mount a FAT32 card on `machine`, persisted to disk by default.

    Default path is project `card.img`.  If missing or not a valid FAT32
    image, create/reseed from `storage/` (root files only).  Returns
    (card, volume).  Caller should flush via `card.save_image(path)` on exit.
    """
    from functional_model.engines.storage_engine import Fat32Backend, StorageEngine
    from hardware_model.fat32 import Fat32Volume
    from hardware_model.sd_spi import SdSpiCard
    from tools.make_sd_image import create_image

    path = Path(sd_image) if sd_image is not None else DEFAULT_SD_IMAGE
    if not path.is_file():
        create_image(path)

    def _try_mount(raw: Path):
        card = SdSpiCard(machine.memory, raw)
        card.init()
        volume = Fat32Volume(machine.memory, card)
        volume.mount()
        return card, volume

    try:
        card, volume = _try_mount(path)
    except OSError:
        # Corrupt / empty image (e.g. previous placeholder) — reseed.
        create_image(path)
        card, volume = _try_mount(path)

    machine.storage = StorageEngine(
        machine.memory, Fat32Backend(volume), stream_sectors=True
    )
    # Stash for the architecture monitor and quit-time flush.
    machine.sd_card = card  # type: ignore[attr-defined]
    machine.sd_volume = volume  # type: ignore[attr-defined]
    machine.sd_image_path = path  # type: ignore[attr-defined]
    return card, volume


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", type=Path, help="type a file in at boot")
    parser.add_argument("--run", action="store_true", help="RUN the script after typing it")
    parser.add_argument(
        "--storage",
        type=Path,
        help="use a host directory instead of the default microSD/FAT32 card",
    )
    parser.add_argument(
        "--phase2",
        action="store_true",
        help="USB HID keyboard + HDMI font-ROM scanout (still uses the SD card)",
    )
    parser.add_argument(
        "--sd-image",
        type=Path,
        default=None,
        help=f"FAT32 card image path (default: {DEFAULT_SD_IMAGE.name}, persisted on quit)",
    )
    arguments = parser.parse_args(argv)

    if arguments.phase2:
        from functional_model.memory import Memory
        from hardware_model.board import make_phase2_board
        from hardware_model.fat32 import Fat32Volume
        from hardware_model.sd_spi import SdSpiCard
        from tools.make_sd_image import create_image

        # Same persistent card as the default (non-phase2) path.
        path = arguments.sd_image if arguments.sd_image is not None else DEFAULT_SD_IMAGE
        if not path.is_file():
            create_image(path)
        else:
            # Validate; reseed if corrupt.
            try:
                mem_probe = Memory()
                c = SdSpiCard(mem_probe, path)
                c.init()
                Fat32Volume(mem_probe, c).mount()
            except OSError:
                create_image(path)
        board = make_phase2_board(sd_image=path)
        board.machine.statement_limit = SLICE
        board.machine.sd_card = board.card  # type: ignore[attr-defined]
        board.machine.sd_image_path = path  # type: ignore[attr-defined]
        App(board.machine, arguments.script, arguments.run, board=board).run()
        return 0

    # Default: phosphor + UART, SAVE/LOAD/OPEN on persistent FAT32 card.img.
    if arguments.storage:
        from functional_model.engines.storage_engine import HostFileBackend

        machine = Machine(HostFileBackend(arguments.storage))
    else:
        machine = Machine()
        attach_project_sd(machine, arguments.sd_image)
    machine.statement_limit = SLICE
    App(machine, arguments.script, arguments.run).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
