"""Verilator SIM backend — persistent jmr_sim_server process.

GUI default: JMR_STANDALONE — KEY → RTL console_engine (same path as the board).
That is the good FPGA-SIM. Disk is project card.img (board uses the physical µSD).

JMR_SIM_HOST_CONSOLE=1 is only for automated parity (fast host poke); do not use
it for day-to-day GUI debugging.
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from collections import deque

from functional_model import Machine
from functional_model import memory_map as mm
from functional_model.engines.storage_engine import Fat32Backend, StorageEngine

from .backend import ROOT, RuntimeBackend, open_project_card

SIM_DIR = ROOT / "sim"
# NEW: F9 FPGA-SIM defaults to Architecture 2.0 PATCH synth binary when present.
# Opt out: JMR_FACTORY=1 or JMR_ENABLE_PATCH_ARCH=0 → factory synth;
# DPI float (sim_build/) via JMR_SIM_DPI=1 or JMR_SIM_SERVER=…
_DPI_SERVER = SIM_DIR / "sim_build" / "jmr_sim_server"
_SYNTH_SERVER = SIM_DIR / "sim_build_synth" / "jmr_sim_server"
_SYNTH_PATCH_SERVER = SIM_DIR / "sim_build_synth_patch" / "jmr_sim_server"


def _factory_runtime() -> bool:
    """True when user asked for golden factory (no Patch RAM gate)."""
    if os.environ.get("JMR_FACTORY", "").strip().lower() in ("1", "true", "yes"):
        return True
    return os.environ.get("JMR_ENABLE_PATCH_ARCH", "").strip().lower() in (
        "0",
        "false",
        "no",
    )


def _resolve_server() -> Path:
    override = os.environ.get("JMR_SIM_SERVER", "").strip()
    if override:
        return Path(override)
    # NEW: explicit DPI opt-in for float-vector / bit-exact debug sessions.
    if os.environ.get("JMR_SIM_DPI", "").strip() in ("1", "true", "yes"):
        return _DPI_SERVER
    # Default: Architecture 2.0 patch synth when built; else factory synth.
    if not _factory_runtime() and _SYNTH_PATCH_SERVER.is_file():
        return _SYNTH_PATCH_SERVER
    if _SYNTH_SERVER.is_file():
        return _SYNTH_SERVER
    return _DPI_SERVER


SERVER = _resolve_server()
TRACES = ROOT / "traces"


def server_flavor() -> str:
    """NEW: 'PATCH' | 'SYNTHESIS' | 'DPI' | 'override' — GUI runtime badge.

    Re-checks env (do not trust import-time SERVER alone — factory opt-out).
    """
    if os.environ.get("JMR_SIM_SERVER", "").strip():
        return "override"
    if os.environ.get("JMR_SIM_DPI", "").strip().lower() in ("1", "true", "yes"):
        return "DPI"
    if _factory_runtime():
        return "SYNTHESIS"
    if _SYNTH_PATCH_SERVER.is_file():
        return "PATCH"
    if _SYNTH_SERVER.is_file():
        return "SYNTHESIS"
    return "DPI"
# BULK max ~4K bytes per command (sim_main.cpp)
_BULK_MAX = 4096


# NEW: arch-monitor activity from the µop trace stream.  The GUI monitor's
# Monitor.heat() is FM-cycle based and the FM machine is idle on SIM, so the
# BASIC PROCESSOR CORE showed no activity while the Verilator core ran.  Map
# each traced µop (by name) to ArchitectureView block keys instead.
def _uop_arch_keys(name: str) -> tuple[str, ...]:
    """Tiles lit by this µop — shared by FPGA-SIM TRACE and GUI F7/F8 teaching.

    Ground truth: rtl/sequencer/micro_sequencer.sv strobes + FM sequencer
    _op_* handlers. Only list engines that µop actually touches — do not
    over-light FLOAT/STR/ARR on every EVAL.
    """
    if name.startswith("PRINT") or name == "CLS":
        return ("PRINT", "VIDEO", "M_VRAM", "PHY_VGA", "ARBITER")
    # INPUT_PROMPT writes "? " to the glass — not a keyboard read
    if name == "INPUT_PROMPT":
        return ("PRINT", "VIDEO", "M_VRAM", "ARBITER")
    if name.startswith("INPUT"):
        return ("KBD", "PHY_PS2", "M_WORK", "ARBITER")
    if name.startswith("FILE") or name in ("SAVE", "LOAD"):
        return ("STORE", "PHY_SD", "SD", "ARBITER")
    if name.startswith("GFX"):
        # RTL: µSEQ does VRAM RMW itself (no graphics_engine.sv, no EXPR strobe)
        return ("GFX", "VIDEO", "M_VRAM", "ARBITER")
    if name == "EVAL":
        # strobe_eval → expression_engine; tokens from PROGRAM; sub-engines
        # (float/string/array/var) light only when those paths run — TRACE has
        # no sub-op, so keep this honest to the EVAL strobe.
        return ("EXPR", "M_PROG", "ARBITER")
    if name in ("CLEAR_NAME", "STORE_NAME"):
        return ("VAR",)  # name latch only — no memory traffic
    if name in ("READ_VAR_NAME", "STORE_VAR"):
        return ("VAR", "M_VARS", "ARBITER")
    if name in ("ZERO_VARS", "CLEAR_MEMORY"):
        # FM/RTL CLEAR also frees arrays + string space
        return ("VAR", "ARR", "STR", "M_VARS", "M_ARR", "M_STR", "ARBITER")
    if name in ("READ_ARRAY_NAME", "DIM_ARRAY", "DIM_INIT", "DIM_BOUND"):
        return ("ARR", "M_ARR", "ARBITER")
    if name in ("GOTO_ACC", "GOSUB_ACC", "ON_BRANCH", "DO_RETURN", "FOR_BEGIN",
                "NEXT_ITERATION", "READ_DATA", "RESTORE_ACC", "SKIP_TO_NEXT"):
        return ("FLOW", "M_STACKS", "M_PROG", "ARBITER")
    if name in ("POKE", "PEEK"):
        return ("EXPR", "M_IO", "M_VRAM", "M_WORK", "ARBITER")
    # Token-stream peeks/matches — µSEQ reads PROGRAM via the arbiter
    if name in (
        "MATCH", "SKIP_TOKEN", "SKIP_TO_EOL", "TEST_TOKEN", "TEST_VAR_NAME",
        "TEST_STMT_END", "ACCEPT_THEN", "READ_LINE_NUMBER",
        "SKIP_THEN_TO_ELSE", "SKIP_ELSE_CLAUSE",
    ):
        return ("M_PROG", "ARBITER")
    return ()


_OP_NAME_CACHE: dict[int, str] = {}


def _op_name(num: int) -> str:
    """Opcode number → MicroOp name (same table the ROM was assembled with)."""
    if not _OP_NAME_CACHE:
        from functional_model import microcode as mc

        mc._init_opcodes()
        _OP_NAME_CACHE.update(mc._OP_NAMES)
    return _OP_NAME_CACHE.get(num, f"OP{num}")


class SimBackend(RuntimeBackend):
    # NEW: user-facing runtime label (was "SIM") — it is the FPGA design in
    # Verilator, distinct from the PYTHON functional model and the real BOARD.
    name = "FPGA-SIM"

    # NEW: optional server_path / runtime_name let ASIC-SIM reuse this class.
    def __init__(
        self,
        *,
        server_path: Path | None = None,
        runtime_name: str | None = None,
    ) -> None:
        self._server = Path(server_path) if server_path is not None else _resolve_server()
        if runtime_name:
            self.name = runtime_name
        self._proc: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()
        self._screen = ""
        # NEW: packed color plane from COLOR? (3072 B) for glass palette paint
        self._color_plane = bytearray(3072)
        self._color_fg = 1
        self._color_bg = 0
        # NEW: host LINE pixel colors (re-applied after COLOR? so glass stays green)
        self._host_pixel_colors: dict[tuple[int, int], int] = {}
        # NEW: wall-clock stamps of recent µop activity (arch monitor keys)
        self._activity: dict[str, float] = {}
        self._last_uop = "-"
        # NEW: live RTL snapshot for Architecture Inspector (FPGA-SIM open panels)
        self._last_upc = 0
        self._uop_ring: list[str] = []
        # NEW: (µop, uPC) pairs so MICRO inspector can walk under F8 one-µop pace
        self._uop_upc_ring: list[tuple[str, int]] = []
        self._last_host_line = ""
        # NEW: chars already KEY'd by echo_char (avoid double-type on CR)
        self._echoed = ""
        # NEW: GUI FPGA-SIM = RTL console_engine (board-faithful). Escape hatch
        # JMR_SIM_HOST_CONSOLE=1 is for check_runtime_parity only — not day-to-day.
        _host = os.environ.get("JMR_SIM_HOST_CONSOLE", "").strip().lower()
        self._rtl_console = _host not in ("1", "true", "yes", "on")
        # NEW: flight recorder — session log is for bugs/crashes, not µop spam.
        # Keep a decoded ring in RAM; dump it only on TRAP/fault (or JMR_TRACE_UOPS=1).
        self._trace_uops_full = os.environ.get("JMR_TRACE_UOPS", "").strip() in (
            "1", "true", "TRUE", "yes", "YES",
        )
        self._flight: deque[str] = deque(maxlen=512)
        self._uop_total = 0
        self._uop_noted = 0
        # NEW: F8 slow-mo / F7 step flags (GUI sets these each frame)
        self.arch_slowmo = False
        self.arch_hold = False  # NEW: GUI narrating — park the core this poll
        self.last_stmt_uops: list[tuple[str, int]] = []  # NEW: statement story
        self._stmt_collect: list[tuple[str, int]] | None = None
        # NEW: story leftovers — one RUNCLK chunk can retire µops of the NEXT
        # statement(s); they are narrated by later polls instead of discarded
        # (discarding made FPGA-SIM skip statements PYTHON narrates).
        self._stmt_pending: list[tuple[str, int]] = []
        self.arch_step_mode = False
        self.arch_step_pending = False
        self.arch_step_moved = False
        self.arch_step_idle = False
        self.last_poll_cycles = 0
        self._live: dict = {
            "running": 0,
            "halted": 0,
            "waiting": 0,
            "trap": 0,
            "upc": 0,
            "line_addr": 0,
            "tptr": 0,
            "acc_kind": 0,
            "acc": 0,
            "digits": 0,
        }
        # NEW: SPI write count — flush card.img when RTL writes (SCOTTADV SAVE.DAT)
        self._sd_writes = 0
        self._card_dirty = False
        # NEW: last PATCH_COMMIT feature flags (bit1 = LINE_DRAW) for host LINE
        self._patch_feature_flags = 0
        # NEW: VERSION_TEXT / rev from PATCH.BIN (V1.8.2: RTL prints these from Patch SRAM)
        self._patch_enable = False
        self._patch_revision = 0
        self._patch_version_lines: list[str] = []
        self._patch_help_lines: list[str] = []  # NEW V1.8.2: HELP_EXTRA (host HELP mirror)
        # Local FM Machine for tokenization / program layout only (not execution).
        # NEW: mount the same card.img the Verilator SPI model uses — LOAD/SAVE
        # and OPEN/INPUT# share one FAT32 volume (storage/ is seed only).
        self._machine = Machine()
        self._machine.boot()
        self._attach_card()
        self._machine.new_program()
        TRACES.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        self._trace = TRACES / f"session_{stamp}_{self.name}.log"
        mode = "FULL_UOPS" if self._trace_uops_full else "FLIGHT (TRAP dumps µop tail)"
        cons = "RTL_CONSOLE" if self._rtl_console else "HOST_CONSOLE"
        self._trace.write_text(
            f"# JMR SIM backend (Verilator server)\n"
            f"# started_utc={datetime.now(timezone.utc).isoformat()}\n"
            f"# log_mode={mode}  (set JMR_TRACE_UOPS=1 for every µop)\n"
            f"# console={cons}  (JMR_SIM_HOST_CONSOLE=1 → host shortcuts)\n"
            f"# events: TYPE / NOTE / TRAP / FAULT — start reading at the end\n"
            f"# server={self._server}\n",
            encoding="utf-8",
        )
        if self._server.is_file():
            self._start_server()
            # Match PYTHON boot: banner + READY + prompt on the Verilog phosphor
            self._boot_screen()

    @property
    def available(self) -> bool:
        return self._server.is_file()

    def _start_server(self) -> None:
        if self._proc is not None:
            return
        env = os.environ.copy()
        # NEW: board-faithful console — same console_engine as standalone silicon
        if self._rtl_console:
            env["JMR_STANDALONE"] = "1"
            env["JMR_CARD_IMG"] = str(self._sd_path)
        # NEW: ASIC-SIM flavor marker for sim_main / future wrappers
        if self.name == "ASIC-SIM":
            env["JMR_ASIC_SIM"] = "1"
        if self.name == "T25-SIM":
            env["JMR_T25_SIM"] = "1"
        self._proc = subprocess.Popen(
            [str(self._server)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            # NEW: never PIPE stderr unread — a full pipe deadlocks Verilator
            # mid-RUNCLK (ASIC-SIM CF looked hung). Discard tool chatter.
            stderr=subprocess.DEVNULL,
            text=True,
            cwd=str(SIM_DIR),
            bufsize=1,
            env=env,
        )
        ready = self._proc.stdout.readline() if self._proc.stdout else ""
        self._trace.open("a", encoding="utf-8").write(f"# server {ready.strip()}\n")

    def _put_chars(self, text: str) -> None:
        """Queue chars into print engine and flush (no newline).

        print_engine lit buffer is 31 chars — chunk so long LIST lines are whole.
        Model I fold: a-z → A-Z (same as KeyboardEngine.push / real FPGA).
        """
        if not text:
            return
        folded = "".join(
            chr(ord(ch) - 32) if "a" <= ch <= "z" else ch for ch in text
        )
        for i in range(0, len(folded), 31):
            chunk = folded[i : i + 31]
            for ch in chunk:
                self._cmd(f"CHAR 0x{ord(ch):02x}")
            self._cmd("PRINT_FLUSH")

    def _put_nl(self) -> None:
        """Video newline (must not use empty PRINT_FLUSH — that prints ACC 0)."""
        self._cmd("NL")

    def _put_line(self, text: str) -> None:
        """Print a line + newline (FM print_line)."""
        self._put_chars(text)
        self._put_nl()

    def _ready_prompt(self) -> None:
        """READY + '>' like FM console.ready() + console.prompt()."""
        # NEW: RTL console owns READY/prompt — do not paint via print engine
        if self._rtl_console:
            self._refresh_screen()
            return
        self._put_line("READY")
        self._put_chars(">")
        self._refresh_screen()

    def _boot_screen(self) -> None:
        """Cold boot glass: CLS, banner, READY, prompt."""
        self._ensure_server()
        if self._rtl_console:
            # NEW: console_engine ST_BOOT paints banner; RTL jmr_patch_loader
            # reads PATCH.BIN from the SD model (same path as the board).
            self._cmd("RESET")
            self._note("BOOT rtl_console standalone=1")
            # SD mount + PATCH.BIN can take >400k clocks — pump to READY/>
            self._pump_rtl_console(20_000_000, store=False)
            self._refresh_screen()
            self._drain_trace()
            self._stamp_console_activity(store=False)
            return
        self._cmd("CLS")
        # Power-on: Level II defaults every letter to single (RAM starts as 0).
        self._bulk_write(
            mm.DEFAULT_TYPE_TABLE,
            bytes([mm.TYPE_SINGLE] * mm.DEFAULT_TYPE_TABLE_SIZE),
        )
        self._put_line("JMR LEVEL II BASIC-NATIVE-CPU V2.0.2")
        self._ready_prompt()
        self._drain_trace()

    def _maybe_commit_patch_from_card(self) -> None:
        """NEW: host PATCH_COMMIT retired — RTL jmr_patch_loader boots from SD.

        Optionally cache VERSION_TEXT from card for host-side notes; do not
        pulse PATCH_COMMIT (would diverge from board).
        """
        if _factory_runtime():
            return
        try:
            raw = self._machine.storage.load_image("PATCH.BIN")
        except Exception:
            return
        try:
            from functional_model.patch_bin import REC_HELP_EXTRA, REC_VERSION_TEXT, parse_patch

            img, reason = parse_patch(raw)
        except Exception:
            return
        if img is None:
            self._note(f"PATCH card reject {reason}")
            return
        self._patch_feature_flags = int(img.feature_flags) & 0xFFFF
        self._patch_enable = True
        self._patch_revision = int(img.revision)
        self._patch_version_lines = list(img.text_lines(REC_VERSION_TEXT))
        # NEW V1.8.2: HELP_EXTRA from the card too (host mirror of RTL HELP tail)
        self._patch_help_lines = list(img.text_lines(REC_HELP_EXTRA))
        self._note(
            f"PATCH on card rev={img.revision} flags=0x{self._patch_feature_flags:x} "
            "(RTL loader)"
        )

    def _runclk_total(self, total: int, chunk: int = 200_000) -> None:
        """NEW: advance Verilator clocks in chunks (standalone settle / boot)."""
        left = max(0, int(total))
        while left > 0:
            n = min(chunk, left)
            self._cmd(f"RUNCLK {n}")
            left -= n

    def _stamp_console_activity(self, *, store: bool) -> None:
        """NEW: arch-monitor heat for console_engine path (not µop TRACE)."""
        now = time.time()
        self._activity["CONSOLE"] = now
        self._activity["KBD"] = now
        self._activity["PHY_PS2"] = now
        self._activity["VIDEO"] = now
        self._activity["PRINT"] = now
        self._activity["M_VRAM"] = now
        self._activity["ARBITER"] = now
        if store:
            self._activity["STORE"] = now
            self._activity["PHY_SD"] = now
            self._activity["SD"] = now

    def _glass_text_lines(self, scr: str) -> list[str]:
        """Non-empty glass rows with semigraphics/controls blanked.

        SET/POINT cells (bit7) must not hide READY/>/-- MORE -- for pump
        idle detect after games (Invaders) — TRS-80 NEW does not CLS.
        """
        lines: list[str] = []
        for ln in scr.splitlines():
            text = "".join(
                ch if 32 <= ord(ch) < 127 else " " for ch in ln
            ).rstrip()
            if text:
                lines.append(text)
        return lines

    def _console_at_prompt(self, scr: str) -> bool:
        """True when glass shows the standalone '>' prompt (idle console)."""
        lines = self._glass_text_lines(scr)
        if not lines:
            return False
        # Exact '>' only — '>HELP' is a typed line, not the idle prompt.
        return lines[-1] == ">"

    def _console_at_more(self, scr: str | None = None) -> bool:
        """True when console_engine is parked on live '-- MORE --' (DIR/HELP/LIST -)."""
        lines = self._glass_text_lines(scr if scr is not None else self._screen)
        return bool(lines) and lines[-1].startswith("-- MORE")

    def _continue_rtl_more(self) -> None:
        """NEW: TRS-80 / FM — any key advances MORE; do not auto-key in pump."""
        # Enter matches GUI bare RETURN; RTL ST_DIR_WAIT accepts any non-BREAK key.
        self._cmd("KEY 0x0d")
        self._echoed = ""
        self._note("MORE_CONT")
        self._pump_rtl_console(5_000_000, store=False)
        self._refresh_screen()

    def _pump_rtl_console(self, max_clocks: int, *, store: bool) -> None:
        """NEW: clock until prompt / live MORE (pause) / PCU RUN / budget."""
        clocks = 0
        chunk = 200_000
        while clocks < max_clocks:
            self._cmd(f"RUNCLK {chunk}")
            clocks += chunk
            self._drain_trace()
            self._refresh_screen()
            self._stamp_console_activity(store=store)
            scr = self._screen
            # TRS-80 / PYTHON: pause on MORE for a key (was auto KEY 0x20 — skipped pages).
            if self._console_at_more(scr):
                return
            st = self._status()
            if st.get("running") and not st.get("waiting"):
                # RUN started — poll() continues the program
                return
            if self._console_at_prompt(scr):
                return
        self._note(f"rtl_console pump timeout clocks={clocks}")

    def _type_line_rtl(self, text: str) -> None:
        """NEW: KEY → keyboard FIFO → console_engine (board-identical path)."""
        stripped = text.strip()
        upper = stripped.upper()
        if upper in ("CLS", "NEW"):
            self._host_pixel_colors.clear()
        # LINE graphics: do NOT host-intercept. RTL OP_GFX_LINE_STMT handles
        # both RUN and direct. Host BS-erase + MEM_WR + empty CR left the
        # console prompt dead after the first LINE (trace: works once, then
        # KEY_LINE/HOST fight and glass READY corrupted).
        store = upper in ("DIR",) or upper.startswith(
            ("LOAD", "CLOAD", "SAVE", "CSAVE", "REMOVE")
        )
        # Board DIR remounts the µSD. FPGA-SIM's SPI RAM is a snapshot of
        # card.img from backend start — reload it so a newer burn (PAC_CS.BAS)
        # is visible without quitting the GUI.
        if store:
            try:
                self.sync_card()
                self.remount_card()
            except Exception:
                pass
        self._stamp_console_activity(store=store)
        # echo_char already delivered keystrokes; only type missing chars
        if text != self._echoed:
            for ch in text:
                self._cmd(f"KEY 0x{ord(ch) & 0xFF:02x}")
                self._runclk_total(4_000, chunk=4_000)
            self._drain_trace()
        self._echoed = ""
        self._cmd("KEY 0x0d")
        self._runclk_total(4_000, chunk=4_000)
        self._note(f"KEY_LINE rtl len={len(text)}")

        # NEW V1.6: EDIT n leaves the glass mid-line (no `>`). Do not wait for prompt.
        if upper.startswith("EDIT"):
            self._runclk_total(2_000_000, chunk=200_000)
            self._refresh_screen()
            self._drain_trace()
            return

        if upper in ("RUN", "RUN_PROGRAM") or upper.startswith("RUN "):
            # Start on-chip RUN; poll() supplies the heavy clocks
            self._pump_rtl_console(2_000_000, store=False)
            self._refresh_screen()
            return

        if upper.startswith(("LOAD", "CLOAD", "SAVE", "CSAVE")):
            budget = 50_000_000
        elif upper == "DIR" or upper.startswith("REMOVE"):
            budget = 30_000_000
        elif upper == "LIST" or upper.startswith("LIST "):
            budget = 30_000_000 if upper.startswith("LIST -") or upper == "LIST -" else 10_000_000
        elif upper == "HELP" or upper.startswith("HELP ") or upper == "NEW" or upper == "CLS":
            budget = 5_000_000 if upper.startswith("HELP") else 2_000_000
        elif upper == "VERSION":
            budget = 2_000_000
        elif stripped[:1].isdigit():
            budget = 5_000_000
            self._activity["TOKENIZER"] = time.time()
        else:
            # PRINT / direct statements via console → PCU
            budget = 10_000_000

        self._pump_rtl_console(budget, store=store)
        if store:
            try:
                self.sync_card()
            except Exception:
                pass
        self._refresh_screen()
        self._drain_trace()

    def _try_host_gfx_line(self, stripped: str) -> bool:
        """NEW: parse LINE (x1,y1)-(x2,y2)[,c] and poke VRAM (FPGA-SIM interim).

        Must not paint with host CHAR — RTL console owns the glass.
        """
        m = re.match(
            r"^LINE\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s*-\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)"
            r"(?:\s*,\s*(-?\d+))?\s*$",
            stripped,
            re.IGNORECASE,
        )
        if not m:
            return False
        x1, y1, x2, y2 = (int(m.group(i)) for i in range(1, 5))
        color = int(m.group(5)) if m.group(5) is not None else None
        # Semigraphics bounds — same as GraphicsEngine._check
        oob = False
        for x, y in ((x1, y1), (x2, y2)):
            if not (0 <= x < 128 and 0 <= y < 48):
                oob = True
                self._note(f"HOST_LINE_DRAW reject FC x={x} y={y}")
                break
        # Erase live-echoed characters (stay on RTL console editor — no CHAR)
        n_bs = len(self._echoed) if self._echoed else len(stripped)
        for _ in range(n_bs):
            self._cmd("KEY 0x08")
            self._runclk_total(500, chunk=500)
        self._echoed = ""
        if not oob:
            self._host_bresenham_vram(x1, y1, x2, y2, color)
            self._note(f"HOST_LINE_DRAW ({x1},{y1})-({x2},{y2}) c={color}")
            self._activity["VIDEO"] = time.time()
            self._activity["M_VRAM"] = time.time()
        # Empty CR → console READY/> (same as pressing Enter on blank line)
        self._cmd("KEY 0x0d")
        self._runclk_total(50_000, chunk=10_000)
        self._refresh_screen()
        return True

    def _host_bresenham_vram(
        self, x1: int, y1: int, x2: int, y2: int, color: int | None
    ) -> None:
        """Bresenham into RTL VRAM via MEM_WR (semigraphics cells)."""
        dx = abs(x2 - x1)
        dy = -abs(y2 - y1)
        sx = 1 if x1 < x2 else -1
        sy = 1 if y1 < y2 else -1
        err = dx + dy
        x, y = x1, y1
        fg = 1  # phosphor green — same default as VideoEngine.fg / SET
        if color is not None:
            fg = color & 0xF
        else:
            try:
                for r in self._cmd("INK?"):
                    if r.startswith("INK "):
                        for part in r.split():
                            if part.startswith("fg="):
                                fg = int(part.split("=", 1)[1]) & 0xF
            except Exception:
                pass
            if fg == 0:
                fg = 1  # never default LINE to black
        while True:
            self._host_set_pixel(x, y, fg)
            if x == x2 and y == y2:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def _apply_host_pixel_colors(self) -> None:
        """NEW: stamp host LINE colors onto packed plane (FM set_color layout)."""
        for (px, py), c in self._host_pixel_colors.items():
            pix = py * mm.GRAPHICS_WIDTH + px
            byte_i = pix >> 1
            if byte_i >= len(self._color_plane):
                continue
            b = self._color_plane[byte_i]
            n = c & 0xF
            if pix & 1:
                self._color_plane[byte_i] = (b & 0x0F) | (n << 4)
            else:
                self._color_plane[byte_i] = (b & 0xF0) | n

    def _host_set_pixel(self, x: int, y: int, color: int) -> None:
        """SET one semigraphics pixel in RTL VRAM; color on host plane for glass."""
        from functional_model.engines.video_engine import VideoEngine

        cell, bit = VideoEngine._decode_point(x, y)
        replies = self._cmd(f"MEM_RD 0x{cell:04x}")
        cur = 0
        for r in replies:
            if r.startswith("DATA "):
                cur = int(r.split()[1], 16) & 0xFF
                break
            if r.startswith("OK "):
                cur = int(r.split()[1], 0) & 0xFF
                break
        if not (cur & mm.SEMIGRAPHICS_FLAG):
            cur = mm.SEMIGRAPHICS_FLAG
        cur = (cur | (1 << bit) | mm.SEMIGRAPHICS_FLAG) & 0xFF
        self._cmd(f"MEM_WR 0x{cell:04x} 0x{cur:02x}")
        c = color & 0xF
        self._host_pixel_colors[(x, y)] = c
        pix = y * mm.GRAPHICS_WIDTH + x
        byte_i = pix >> 1
        if byte_i < len(self._color_plane):
            b = self._color_plane[byte_i]
            if pix & 1:
                self._color_plane[byte_i] = (b & 0x0F) | (c << 4)
            else:
                self._color_plane[byte_i] = (b & 0xF0) | c

    def _note(self, msg: str) -> None:
        """One concise TRACE line for humans/LLMs (not µop spam)."""
        self._trace.open("a", encoding="utf-8").write(f"NOTE {msg}\n")

    def _dump_flight(self, reason: str) -> None:
        """NEW: write STATUS + last decoded µops — the crash window for LLMs."""
        st = dict(self._live)
        try:
            st.update(self._status())
        except Exception:
            pass
        lines = [
            f"FAULT reason={reason}",
            (
                f"STATUS running={st.get('running', 0)} halted={st.get('halted', 0)} "
                f"waiting={st.get('waiting', 0)} trap={st.get('trap', 0)} "
                f"upc={st.get('upc', self._last_upc):#06x} "
                f"line_addr={st.get('line_addr', 0):#06x} "
                f"tptr={st.get('tptr', 0):#06x} "
                f"acc_kind={st.get('acc_kind', 0):#04x} "
                f"acc={st.get('acc', 0):#010x} "
                f"last_uop={self._last_uop} uop_total={self._uop_total}"
            ),
            f"FLIGHT last {len(self._flight)} µops:",
        ]
        lines.extend(self._flight)
        lines.append("HOST_FLIGHT_END")
        # NEW: RTL on-chip dashcam (same ring that will be in the .bit)
        lines.append("ONCHIP_FLIGHT:")
        try:
            for r in self._cmd("FLIGHT?"):
                if r.startswith("FLIGHT") or r == "FLIGHT_END":
                    lines.append(r)
        except Exception as exc:
            lines.append(f"ONCHIP_FLIGHT_ERR {exc}")
        with self._trace.open("a", encoding="utf-8") as f:
            for ln in lines:
                f.write(ln + "\n")

    def echo_char(self, ch: str) -> None:
        """Live keystroke echo onto the SIM phosphor (GUI typing)."""
        if not ch or not self.available:
            return
        self._ensure_server()
        # NEW: RTL console — KEY FIFO like BoardBackend (console echoes itself)
        if self._rtl_console:
            now = time.time()
            self._activity["CONSOLE"] = now
            self._activity["KBD"] = now
            self._activity["PHY_PS2"] = now
            if ch in ("\x08", "\x7f"):
                self._cmd("KEY 0x08")
                self._echoed = self._echoed[:-1]
            elif ch in ("\r", "\n"):
                return
            elif ch in ("\x11", "\x12", "\x13", "\x14"):
                # NEW: arrows → RTL kbd FIFO (EDIT left/right; RUN INKEY$ 17–20)
                self._cmd(f"KEY 0x{ord(ch) & 0xFF:02x}")
            elif 0x20 <= ord(ch) <= 0x7E:
                self._cmd(f"KEY 0x{ord(ch) & 0xFF:02x}")
                self._echoed += ch
            else:
                return
            self._runclk_total(4_000, chunk=4_000)
            self._refresh_screen()
            return
        if ch in ("\x08", "\x7f"):
            # NEW: BS via video_engine (CHAR 0x08 + flush)
            self._cmd("CHAR 0x08")
            self._cmd("PRINT_FLUSH")
            self._refresh_screen()
            return
        if ch == "\r" or ch == "\n":
            self._put_nl()
            self._refresh_screen()
            return
        if 0x20 <= ord(ch) <= 0x7E:
            # Fold like KeyboardEngine — glass shows UPPERCASE
            self._put_chars(ch)
            self._refresh_screen()

    def cursor(self) -> int:
        """RTL video cursor cell index (for blinking block on GUI)."""
        if not self.available or self._proc is None:
            return 0
        try:
            self._ensure_server()
            for r in self._cmd("CURSOR?"):
                if r.startswith("CURSOR "):
                    return int(r.split()[1], 0) & 0x3FF
        except Exception:
            pass
        return 0

    def _recover_core(self, reason: str) -> None:
        """Soft-reset Verilator DUT after BREAK/trap/NEW while waiting.

        rst_n clears sticky seq helper_phase / PCU WAITING_INPUT, but also
        resets program_end_r to 0x2000 — re-poke the tokenized image + end.
        VRAM is not cleared by rst, so CLS to avoid overlapping glass junk.
        """
        self._cmd("RESET")
        self._note(f"RESET reason={reason}")
        self._host_pixel_colors.clear()
        if self._rtl_console:
            # NEW: RTL jmr_patch_loader re-reads PATCH.BIN after rst (same as board)
            self._pump_rtl_console(20_000_000, store=False)
            self._refresh_screen()
            return
        self._cmd("CLS")
        self._poke_program_image()

    def break_request(self, code: int = 0x03) -> None:
        """Ctrl-C (0x03) or Esc (0x1B): halt PCU / show BREAK — not glass-only."""
        self._ensure_server()
        self._note("BREAK")
        if self._rtl_console:
            # NEW: KEY 0x03/0x1B latches break_req_r (jmr_core break_catch), same
            # as the board BREAK key. RESET used to wipe program_end_r to 0x2000
            # and ST_BOOT CLS'd the glass — program looked erased after Ctrl-C.
            self._cmd(f"KEY 0x{int(code) & 0xFF:02x}")
            self._runclk_total(200_000)
            self._refresh_screen()
            self._drain_trace()
            return
        # Host-console path: RESET still needed to clear sticky INPUT wait.
        self._recover_core("BREAK")
        self._put_line("BREAK")
        self._ready_prompt()

    def _cmd(self, line: str) -> list[str]:
        if self._proc is None or self._proc.stdin is None or self._proc.stdout is None:
            raise RuntimeError("SIM server not running — run: make -C sim sim_server")
        with self._lock:
            self._proc.stdin.write(line + "\n")
            self._proc.stdin.flush()
            replies: list[str] = []
            while True:
                resp = self._proc.stdout.readline()
                if not resp:
                    break
                resp = resp.rstrip("\n")
                replies.append(resp)
                # Commands that finish with OK / DATA / SCREEN / STATUS / TRACE_END / ERR / PONG
                if (
                    resp.startswith("OK")
                    or resp.startswith("DATA ")
                    or resp.startswith("SCREEN:")
                    or resp.startswith("COLOR:")
                    # NEW: INK? reply (COLOR FG/BG) — without this terminator,
                    # _refresh_screen hung forever after COLOR? (ASIC-SIM CF
                    # boot looked like a hang; same bug on FPGA-SIM glass).
                    or resp.startswith("INK ")
                    or resp.startswith("STATUS ")
                    or resp.startswith("CURSOR ")
                    or resp.startswith("DBG ")
                    or resp.startswith("STOR ")
                    # NEW V1.6.8: SOUND? probe (engine + MMIO overlay)
                    or resp.startswith("SOUND ")
                    or resp.startswith("ERR")
                    or resp == "PONG"
                    or resp == "TRACE_END"
                    or resp == "FLIGHT_END"
                    # NEW: STATEHIST? (JMR_PROFILE cycle census) streams one
                    # line per non-zero bucket then STATEHIST_END. Same class of
                    # bug as the INK  terminator above -- without this,
                    # tools/profile_cycles.py hangs forever after collecting a
                    # complete census, with both processes at 0% CPU.
                    or resp == "STATEHIST_END"
                    or resp == "BYE"
                ):
                    break
                if (
                    resp.startswith("TRACE ")
                    or resp.startswith("FLIGHT ")
                    # STATEHIST? body rows (see the STATEHIST_END terminator).
                    or resp.startswith("SEQ_")
                    or resp.startswith("PCU_")
                    or resp.startswith("SIM_CYCLES ")
                ):
                    continue
            return replies

    def _ensure_server(self) -> None:
        if not self.available:
            raise RuntimeError("SIM needs `make -C sim sim_server`")
        if self._proc is None:
            self._start_server()

    def mem_rd_ack(self, addr: int) -> int:
        """Explicit debugger read, acknowledged after the chip grants its RAM bus."""
        from runtime.chip_debug import ChipDebug
        return ChipDebug(self).peek(addr)

    def mem_wr_ack(self, addr: int, value: int) -> None:
        """Explicit debugger write; chip rejects writes while BASIC is running."""
        from runtime.chip_debug import ChipDebug
        ChipDebug(self).poke(addr, value)

    def mem_wr(self, addr: int, data: int) -> None:
        self._cmd(f"MEM_WR 0x{addr:04x} 0x{data:02x}")

    def _bulk_write(self, addr: int, data: bytes) -> None:
        """Write bytes via BULK (chunked to ~4K)."""
        offset = 0
        while offset < len(data):
            chunk = data[offset : offset + _BULK_MAX]
            hexbytes = chunk.hex()
            replies = self._cmd(f"BULK 0x{addr + offset:04x} {hexbytes}")
            if not replies or not replies[-1].startswith("OK"):
                raise RuntimeError(f"BULK failed at 0x{addr + offset:04x}: {replies}")
            offset += len(chunk)

    def _poke_program_image(self) -> None:
        """Dump local Machine PROGRAM_BASE..program_end + SYSVAR_PROGRAM_END to RTL."""
        prog_end = self._machine.memory.program_end
        nbytes = max(0, prog_end - mm.PROGRAM_BASE)
        if nbytes:
            image = self._machine.memory.read_block(mm.PROGRAM_BASE, nbytes)
            self._bulk_write(mm.PROGRAM_BASE, bytes(image))
        # SYSVAR_PROGRAM_END as little-endian word (core latches BFF0/BFF1)
        lo = prog_end & 0xFF
        hi = (prog_end >> 8) & 0xFF
        self._cmd(f"MEM_WR 0x{mm.SYSVAR_PROGRAM_END:04x} 0x{lo:02x}")
        self._cmd(f"MEM_WR 0x{mm.SYSVAR_PROGRAM_END + 1:04x} 0x{hi:02x}")
        self._trace.open("a", encoding="utf-8").write(
            f"EDGE POKE_PROGRAM end=0x{prog_end:04x} bytes={nbytes}\n"
        )

    def _poke_variable_state(self) -> None:
        """NEW/LOAD: push the host Machine's cleared variable RAM into the RTL.

        FM new_program() clears scalars, arrays, strings and FN definitions, but
        the Verilator core keeps its OWN RAM and we only poked the program image
        — so a previous program's variables survived NEW/LOAD on FPGA-SIM while
        PYTHON (which runs the FM directly) was correct.

        This bit STARTREK: level2_selftest does DIM C(1,2), so STARTREK's
        DIM C(9,2) re-bound the stale 1x2 descriptor.  C(5,2) then read 0
        instead of -1, the course vectors collapsed to (0,0), and NAV could not
        move while TOR kept re-asking the course (torpedo never left its cell).
        """
        mem = self._machine.memory
        # Level II: NEW/CLOAD wipe values but keep DEFINT… and CLEAR n size.
        # Do NOT poke DEFAULT_TYPE_TABLE / SYSVAR_STRING_LIMIT — those live in
        # RTL RAM (DEFINT/CLEAR ran there); the host FM copy is often stale.
        for base, size in (
            (mm.SCALAR_TABLE_BASE, mm.SCALAR_SLOT_COUNT * mm.SCALAR_SLOT_SIZE),
            (mm.ARRAY_BASE, mm.ARRAY_SIZE),
            (mm.FN_TABLE_BASE, mm.FN_TABLE_ENTRY_SIZE * mm.FN_TABLE_MAX),
        ):
            self._bulk_write(base, bytes(mem.read_block(base, size)))
        # Allocator pointers the core reads back (array end, string next).
        for addr in (mm.SYSVAR_ARRAY_END, mm.SYSVAR_STRING_NEXT):
            word = mem.read_word(addr)
            self._cmd(f"MEM_WR 0x{addr:04x} 0x{word & 0xFF:02x}")
            self._cmd(f"MEM_WR 0x{addr + 1:04x} 0x{(word >> 8) & 0xFF:02x}")
        for addr in (mm.SYSVAR_TEMP_STRING_SP, mm.DIM_BOUNDS_COUNT):
            self._cmd(f"MEM_WR 0x{addr:04x} 0x{mem.read(addr) & 0xFF:02x}")

    def _attach_card(self) -> None:
        """NEW: host Fat32 view of card.img (same file as sim SPI + PYTHON)."""
        card, volume, path = open_project_card()
        self._sd_card = card
        self._sd_path = path
        self._machine.storage = StorageEngine(
            self._machine.memory, Fat32Backend(volume), stream_sectors=True
        )
        self._machine.sd_card = card  # type: ignore[attr-defined]
        self._machine.sd_image_path = path  # type: ignore[attr-defined]

    def _flush_card(self) -> None:
        """NEW: persist host Fat32 writes, then refresh the Verilator SPI model."""
        try:
            self._sd_card.save_image(self._sd_path)
        except Exception:
            pass
        try:
            self._cmd("SD_RELOAD")
        except Exception:
            pass

    def catalog(self) -> list[str] | None:
        try:
            return list(self._machine.storage.catalog())
        except Exception:
            return None

    def remount_card(self) -> None:
        # NEW: pull disk after PYTHON flushed, and refresh SPI model too
        self._attach_card()
        try:
            self._cmd("SD_RELOAD")
        except Exception:
            pass

    def sync_card(self) -> bool:
        """NEW: if RTL wrote sectors, flush to card.img and remount host Fat32.

        Returns True when the shared catalog may have changed (SCOTTADV SAVE.DAT
        etc. show up in the microSD panel immediately, not only on quit).
        """
        if self._proc is None:
            return False
        try:
            replies = self._cmd("SD?")
        except Exception:
            return False
        writes = self._sd_writes
        for r in replies:
            if r.startswith("OK ") and "writes=" in r:
                for part in r.split():
                    if part.startswith("writes="):
                        try:
                            writes = int(part.split("=", 1)[1])
                        except ValueError:
                            pass
        if writes <= self._sd_writes:
            return False
        self._sd_writes = writes
        try:
            self._cmd("SD_FLUSH")
        except Exception:
            return False
        self._attach_card()
        self._card_dirty = True
        return True

    def consume_card_dirty(self) -> bool:
        """NEW: GUI polls this to remount the shared PYTHON card view."""
        dirty = getattr(self, "_card_dirty", False)
        self._card_dirty = False
        return dirty

    def _mem_rd(self, addr: int) -> int:
        """NEW: one-byte peek into Verilator RAM (architecture monitor)."""
        try:
            replies = self._cmd(f"MEM_RD 0x{addr & 0xFFFF:04x}")
        except Exception:
            if addr & 0xFFE0 == 0xB4E0: raise
            return 0
        for r in replies:
            if r.startswith("DATA "):
                try:
                    return int(r.split()[1], 0) & 0xFF
                except ValueError:
                    if addr & 0xFFE0 == 0xB4E0: raise RuntimeError("Invalid transfer reply")
                    return 0
        if addr & 0xFFE0 == 0xB4E0: raise RuntimeError("Missing transfer reply")
        return 0

    def _mem_rd_word(self, addr: int) -> int:
        return self._mem_rd(addr) | (self._mem_rd(addr + 1) << 8)

    @property
    def host_machine(self):
        """NEW: tokenized program image the GUI inspectors must read (not the idle FM)."""
        return self._machine

    def peek_block(self, addr: int, n: int) -> bytes:
        """NEW: RTL MEM_RD window for memory inspectors (64-byte dumps)."""
        return bytes(self._mem_rd(addr + i) & 0xFF for i in range(n))

    def memory_stats(self) -> dict:
        """NEW: live RTL memory sizes for the architecture monitor.

        On FPGA-SIM the GUI's PYTHON Machine is idle, so Program/String/Vars
        bars stayed near empty after LOAD / adventure data.  Peek the same
        sysvars the core uses (and the host tokenized image for program size).
        """
        now = time.monotonic()
        cached = getattr(self, "_stats_cache", None)
        # Throttle slot walks — full SCOTTADV can have hundreds of scalars
        if cached is not None and now - cached[0] < 0.4:
            # NEW: always refresh live STATUS/TRACE fields into the cached dict
            out = dict(cached[1])
            out.update(self._live_fields())
            return out

        prog_host = self._machine.program.bytes_used
        prog_end = self._mem_rd_word(mm.SYSVAR_PROGRAM_END)
        prog_rtl = max(0, prog_end - mm.PROGRAM_BASE) if prog_end else 0
        program_bytes = max(prog_host, prog_rtl)

        str_next = self._mem_rd_word(mm.SYSVAR_STRING_NEXT)
        if str_next == 0:
            str_next = mm.STRING_TOP + 1
        string_used = max(0, (mm.STRING_TOP + 1) - str_next)

        for_depth = self._mem_rd(mm.SYSVAR_FOR_SP)
        gosub_depth = self._mem_rd(mm.SYSVAR_GOSUB_SP)

        # Walk scalar table — NEW: decode values (not just names) for WATCH
        from functional_model.values import Value

        watch: list[str] = []
        scalars = 0
        addr = mm.SCALAR_TABLE_BASE
        for _ in range(mm.SCALAR_SLOT_COUNT):
            n0 = self._mem_rd(addr)
            if n0 == 0:
                break
            scalars += 1
            if len(watch) < 24:
                n1 = self._mem_rd(addr + 1)
                kind = self._mem_rd(addr + 2)
                name = chr(n0) + (chr(n1) if n1 else "")
                if kind == ord("I"):
                    word = self._mem_rd_word(addr + 4)
                    value = word - 0x10000 if word & 0x8000 else word
                    watch.append(f"{name}% = {value}")
                elif kind == ord("F"):
                    bits = (
                        self._mem_rd(addr + 4)
                        | (self._mem_rd(addr + 5) << 8)
                        | (self._mem_rd(addr + 6) << 16)
                        | (self._mem_rd(addr + 7) << 24)
                    )
                    try:
                        fval = Value.of_single_bits(bits).single
                        watch.append(f"{name}! = {fval}")
                    except Exception:
                        watch.append(f"{name}! = @{bits:#010x}")
                else:
                    length = self._mem_rd(addr + 4)
                    pointer = self._mem_rd_word(addr + 5)
                    # NEW: peek a short string preview from String Space when possible
                    preview = ""
                    if length and pointer:
                        try:
                            raw = bytes(
                                self._mem_rd(pointer + 1 + i) & 0xFF
                                for i in range(min(length, 24))
                            )
                            preview = raw.decode("ascii", "replace")
                        except Exception:
                            preview = ""
                    if preview:
                        watch.append(f'{name}$ = "{preview}"')
                    else:
                        watch.append(f"{name}$ = ${length}@{pointer:#06x}")
            addr += mm.SCALAR_SLOT_SIZE

        # The standalone console edits RTL RAM, not the host tokenizer's copy.
        from functional_model.tokenizer import detokenize

        prog_lines: list[str] = []
        if self._rtl_console:
            lines = 0
            addr = mm.PROGRAM_BASE
            end = min(max(prog_end, addr), mm.PROGRAM_TOP + 1)
            while addr + 3 <= end:
                number = self._mem_rd_word(addr)
                length = self._mem_rd(addr + 2)
                if not length or addr + 3 + length > end:
                    break
                lines += 1
                if lines <= 24:
                    try:
                        text = detokenize(self.peek_block(addr + 3, length))
                    except Exception:
                        text = "?"
                    prog_lines.append(f"{number} {text}")
                addr += 3 + length
        else:
            all_recs = list(self._machine.program.lines())
            lines = len(all_recs)
            for rec in all_recs[:24]:
                try:
                    text = detokenize(self._machine.program.tokens_of(rec))
                except Exception:
                    text = "?"
                prog_lines.append(f"{rec.number} {text}")
        if lines > 24:
            prog_lines.append(f"… ({lines - 24} more)")

        # NEW: hex windows for open memory inspectors (host prog + RTL peeks)
        def _fmt_hex(base: int, data: bytes) -> list[str]:
            rows = []
            for off in range(0, len(data), 16):
                chunk = data[off:off + 16]
                hx = chunk.hex(" ")
                asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
                rows.append(f"{base + off:#06x}  {hx:<47}  {asc}")
            return rows

        region_hex: dict[str, list[str]] = {}
        # NEW: match Architecture Monitor inspectors — VRAM full; others 256 B
        try:
            prog_data = (self.peek_block(mm.PROGRAM_BASE, 256) if self._rtl_console
                         else bytes(self._machine.memory.read_block(mm.PROGRAM_BASE, 256)))
            region_hex["M_PROG"] = _fmt_hex(mm.PROGRAM_BASE, prog_data)
        except Exception:
            region_hex["M_PROG"] = []
        for key, base, nbytes in (
            ("M_VARS", mm.SCALAR_TABLE_BASE, 256),
            ("M_STR", max(mm.STRING_BASE, mm.STRING_TOP - 255), 256),
            ("M_VRAM", mm.VRAM_BASE, mm.VRAM_SIZE),
            ("M_WORK", mm.WORK_RAM_BASE, 256),
            ("M_STACKS", mm.STACK_BASE, 256),
            ("M_ARR", mm.ARRAY_BASE, 256),
            ("M_IO", mm.IO_BASE, 256),
            ("M_ROM", mm.SYSTEM_ROM_BASE, 256),
        ):
            try:
                region_hex[key] = _fmt_hex(base, self.peek_block(base, nbytes))
            except Exception:
                region_hex[key] = []

        stats = {
            "program_bytes": program_bytes,
            "string_used": string_used,
            "scalars": scalars,
            "for_depth": for_depth,
            "gosub_depth": gosub_depth,
            "lines": lines,
            "watch": watch,
            "prog_lines": prog_lines,
            "region_hex": region_hex,
        }
        stats.update(self._live_fields())
        self._stats_cache = (now, stats)
        return stats

    def _live_fields(self) -> dict:
        """NEW: STATUS + TRACE snapshot for open Inspectors / box text."""
        st = dict(self._live)
        if st.get("trap"):
            # digits_o is {fault uPC, Level II error code} while trapped.
            st["error_code"] = int(st.get("digits", 0)) & 0xFFFF
            address = int(st.get("line_addr", 0))
            st["error_line"] = (self._mem_rd_word(address)
                                if mm.PROGRAM_BASE <= address <= mm.PROGRAM_TOP else 0)
        st["last_uop"] = self._last_uop
        st["last_upc"] = self._last_upc
        st["uop_ring"] = list(self._uop_ring)
        st["uop_upc_ring"] = list(self._uop_upc_ring)
        st["last_host_line"] = self._last_host_line
        return st

    def _status(self) -> dict[str, int]:
        replies = self._cmd("STATUS?")
        out: dict[str, int] = {
            "running": 0,
            "halted": 0,
            "waiting": 0,
            "trap": 0,
            "upc": 0,
            "line_addr": 0,
            "tptr": 0,
            "acc_kind": 0,
            "acc": 0,
            "digits": 0,
        }
        for r in replies:
            if r.startswith("STATUS "):
                for part in r.split()[1:]:
                    if "=" in part:
                        k, v = part.split("=", 1)
                        try:
                            out[k] = int(v, 0)
                        except ValueError:
                            pass
                break
        # NEW: cache for inspectors (also used between polls)
        self._live.update(out)
        if out.get("upc"):
            self._last_upc = out["upc"]
        return out

    def _run_program(self) -> None:
        """Pulse PCU RUN_PROGRAM, then refresh TRACE/SCREEN."""
        # NEW: F8 story / F7 step — start with a tiny clock budget instead of
        # the server's 20M-clock burst, which ran the whole program before the
        # monitor could narrate anything (2000 was still whole statements —
        # headless test reached INPUT with 0 stories).  poll() takes over from
        # here statement-by-statement (F8) / µop-by-µop (F7).  Older server
        # binaries ignore the argument (falls back to the full burst).
        teach = bool(
            getattr(self, "arch_slowmo", False)
            or getattr(self, "arch_step_mode", False)
        )
        if teach:
            # 1 clock: PCU starts, ~no µops retire — F7's first press steps the
            # program's FIRST µop (50 clocks + io-idle ran tiny programs to HALT)
            replies = self._cmd("RUN_PROGRAM 1")
        else:
            replies = self._cmd("RUN_PROGRAM")
        st = self._status()
        status = " ".join(replies)
        self._note(
            f"RUN_PROGRAM {status} "
            f"halted={st['halted']} waiting={st['waiting']}"
        )
        # NEW: under teach leave the trace buffer for poll() — draining here
        # would eat the first statement's opening µops out of its story
        if not teach:
            self._drain_trace()
        self._refresh_screen()
        # NEW: on timeout leave PCU running — poll() keeps clocking (Invaders /
        # PEEK games).  Do not SEQ_STOP: while pcu_running the core ignores
        # seq_run anyway, and stopping would freeze interactive play.
        # Keys while running go via inject_key (not echo_char / line editor).
        if any("timeout" in r for r in replies):
            self._note(
                "RUN initial burst done (timeout clocks); "
                "PCU still running — poll continues; KEY→FIFO for PEEK/INKEY$"
            )
        if any("trap" in r for r in replies):
            self._note(
                "RUN TRAP — unimplemented µop, µPC out of ROM, or unsupported "
                "expression token"
            )
            self._dump_flight("RUN_TRAP")
            # NEW: recover so LIST/NEW/RUN work again without restarting the GUI
            self._recover_core("TRAP")
            self._ready_prompt()

    def is_program_running(self) -> bool:
        """True while PCU RUNNING (not INPUT wait) — FIFO is for PEEK/INKEY$."""
        try:
            st = self._status()
            return bool(
                st.get("running") and not st.get("waiting") and not st.get("halted")
            )
        except Exception:
            return False

    def inject_key(self, code: int) -> None:
        """Push one byte into the RTL keyboard FIFO (no CR, no phosphor echo)."""
        self._ensure_server()
        self._cmd(f"KEY 0x{code & 0xFF:02x}")
        # NEW: real key into the RTL FIFO — light PS/2 pad + Kbd FIFO blocks
        now = time.monotonic()
        self._activity["PHY_PS2"] = now
        self._activity["KBD"] = now

    def _send_keys(self, text: str) -> None:
        """Inject KEY bytes + CR (INPUT reply when PCU waiting)."""
        # NEW: INPUT reply is also a "host line" for TOKENIZER/CONSOLE strip
        self._last_host_line = text
        # NEW: match BoardBackend — echo_char already KEY'd live strokes into the
        # FIFO (RTL INPUT echoes them). Re-sending the whole line painted
        # ADV01ADV01 and made SCOTTADV OPEN the wrong name → OD at LINE INPUT#.
        if text != self._echoed:
            for ch in text:
                self._cmd(f"KEY 0x{ord(ch) & 0xFF:02x}")
        self._echoed = ""
        self._cmd("KEY 0x0d")
        # NEW: keys entered the RTL FIFO — light PS/2 pad + Kbd FIFO blocks
        now0 = time.monotonic()
        self._activity["PHY_PS2"] = now0
        self._activity["KBD"] = now0
        # Clock forward — do NOT pulse RUN_PROGRAM (that would restart).
        # NEW: F8 story / F7 step — do NOT burst-clock to the next prompt here.
        # This loop ran STARTREK's whole turn (up to 2M clocks) at full speed,
        # so the monitor never had statements to narrate in FPGA-SIM slow-mo.
        # poll()'s WAITING branch consumes the queued reply, then its
        # arch_slowmo/step branches advance statement-by-statement / µop-by-µop.
        if getattr(self, "arch_slowmo", False) or getattr(self, "arch_step_mode", False):
            self._drain_trace()
            self._refresh_screen()
            return
        # NEW Phase2: keep clocking through same INPUT wait; stop on next wait.
        left_wait = False
        for _ in range(2000):
            self._cmd("RUNCLK 1000")
            st = self._status()
            if st.get("halted"):
                break
            if not st.get("waiting"):
                left_wait = True
            elif left_wait:
                break  # another INPUT prompt
            if not st.get("running") and not st.get("waiting"):
                break
        self._drain_trace()
        self._refresh_screen()
        # NEW Phase2: READY only after program completes post-INPUT
        if self._status().get("halted"):
            self._ready_prompt()

    def type_line(self, text: str) -> None:
        # NEW: remember last host line for TOKENIZER/CONSOLE inspectors
        self._last_host_line = text
        self._trace.open("a", encoding="utf-8").write(f"TYPE {text}\n")
        self._ensure_server()
        stripped = text.strip()
        if not stripped:
            # NEW: bare RETURN advances DIR/HELP/LIST - MORE (RTL ST_DIR_WAIT).
            if self._rtl_console and self._console_at_more():
                self._continue_rtl_more()
                return
            # NEW Phase5: a bare RETURN is a real INPUT reply (STARTREK's
            # "HIT RETURN TO ACKNOWLEDGE YOUR ORDERS"); only meaningful while
            # the PCU is parked in an INPUT wait, otherwise still a no-op.
            if self._status().get("waiting"):
                self._send_keys("")
                self._note("INPUT_KEYS text=''")
            elif self._rtl_console:
                # EDIT's line lives on chip, so the GUI's input buffer can be
                # empty even when Enter must commit an edited program line.
                self._cmd("KEY 0x0d")
                self._echoed = ""
                self._pump_rtl_console(2_000_000, store=False)
                self._stats_cache = None
            return

        # NEW: board-faithful path — console_engine owns DIR/LOAD/LIST/…
        if self._rtl_console:
            # NEW: key already KEYed via echo_char may have left MORE; just pump.
            if self._console_at_more():
                if self._echoed:
                    self._echoed = ""
                    self._note("MORE_CONT")
                    self._pump_rtl_console(5_000_000, store=False)
                    self._refresh_screen()
                else:
                    self._continue_rtl_more()
                return
            st = self._status()
            if st.get("waiting"):
                # Pass the GUI line buf (same string echo_char accumulated), not
                # strip()'d — otherwise text!=_echoed and we double-KEY.
                self._send_keys(text)
                self._note(f"INPUT_KEYS text={text!r}")
                return
            self._type_line_rtl(text)
            return

        # Fast host path: CLS / PRINT "…" for responsiveness (direct statements)
        upper = stripped.upper()
        if upper == "CLS":
            self._cmd("CLS")
            self._ready_prompt()
            self._drain_trace()
            return
        m_print = re.match(r'^PRINT\s+"(.*)"\s*$', stripped, re.IGNORECASE | re.DOTALL)
        if m_print and not stripped[0].isdigit():
            payload = m_print.group(1)
            self._put_chars(payload)
            self._put_nl()
            self._put_chars(">")
            self._refresh_screen()
            self._drain_trace()
            self._note(f"PRINT_RTL text={payload!r}")
            return

        if upper == "NEW":
            self._machine.new_program()
            # NEW: RESET first — clears WAITING_INPUT / sticky helpers; then
            # clear a program window + poke end (rst also zeros program_end_r).
            self._cmd("RESET")
            self._note("RESET reason=NEW")
            self._cmd("CLS")
            self._bulk_write(mm.PROGRAM_BASE, bytes(64))
            self._poke_program_image()
            self._poke_variable_state()  # NEW: vars/arrays must not survive NEW
            self._stats_cache = None  # NEW: refresh monitor memory bars
            self._note("NEW")
            self._ready_prompt()
            return

        if upper in ("RUN", "RUN_PROGRAM"):
            # NEW: if still waiting/trapped/running from a prior run, abort before RUN
            st = self._status()
            if st.get("waiting") or st.get("trap") or st.get("running"):
                self._recover_core("pre-RUN")
            self._run_program()
            # Only READY after a clean halt (timeout/wait keep the glass)
            st = self._status()
            if st.get("halted"):
                self._ready_prompt()
            return

        if upper == "LIST" or re.fullmatch(r"LIST\s+-", upper):
            # Host-side LIST from tokenized image (same bytes RTL runs)
            from functional_model.machine import LIST_PAGE_LINES
            from functional_model.tokenizer import detokenize

            page = bool(re.fullmatch(r"LIST\s+-", upper))
            records = list(self._machine.program.lines())
            self._note(f"LIST n={len(records)} page={int(page)}")
            if not records:
                self._put_line("(empty)")
            else:
                on_page = 0
                for rec in records:
                    text = detokenize(self._machine.program.tokens_of(rec))
                    self._put_line(f"{rec.number} {text}")
                    if not page:
                        continue
                    on_page += 1
                    if on_page < LIST_PAGE_LINES:
                        continue
                    self._put_line("-- MORE --")
                    # Host path: auto-continue (RTL KEY space via pump)
                    on_page = 0
            self._ready_prompt()
            return

        # NEW: DIR / HELP / REMOVE — host mirror of RTL console_engine (parity).
        # Same card.img catalog as LOAD/SAVE; not key-injected into standalone.
        if upper == "DIR":
            try:
                names = list(self._machine.storage.catalog())
            except Exception:
                names = []
            self._note(f"DIR n={len(names)}")
            for name in names:
                self._put_line(name)
            self._ready_prompt()
            return

        if upper == "HELP":
            from functional_model.machine import CONSOLE_HELP_LINES

            self._note("HELP")
            for line in CONSOLE_HELP_LINES:
                self._put_line(line)
            # NEW V1.8.2: PATCH.BIN HELP_EXTRA after factory HELP (PYTHON parity)
            if self._patch_enable:
                for line in getattr(self, "_patch_help_lines", []):
                    self._put_line(line)
            self._ready_prompt()
            return

        # NEW: HELP BASIC — paged keyword sheet (host auto-continues MORE)
        if re.fullmatch(r"HELP\s+BASIC", upper):
            from functional_model.machine import (
                CONSOLE_HELP_BASIC_LINES,
                LIST_PAGE_LINES,
            )

            self._note("HELP BASIC")
            on_page = 0
            for line in CONSOLE_HELP_BASIC_LINES:
                self._put_line(line)
                on_page += 1
                if on_page < LIST_PAGE_LINES:
                    continue
                self._put_line("-- MORE --")
                on_page = 0
            self._ready_prompt()
            return

        if upper.startswith("HELP"):
            self._put_line("?SN ERROR")
            self._ready_prompt()
            return

        # NEW: VERSION — banner + feature line + PATCH VERSION_TEXT (match PYTHON)
        if upper == "VERSION":
            from functional_model.machine import BANNER, VERSION_FEATURES

            self._put_line(BANNER)
            self._put_line(VERSION_FEATURES)
            extra = ""
            if self._patch_enable and self._patch_version_lines:
                for line in self._patch_version_lines:
                    self._put_line(line)
                extra = " | ".join(self._patch_version_lines)
            elif self._patch_enable:
                fb = f"ARCH 2.0 PATCHABLE + PATCH rev {self._patch_revision}"
                self._put_line(fb)
                extra = fb
            self._note(
                f"VERSION {BANNER} / {VERSION_FEATURES}"
                + (f" / {extra}" if extra else "")
            )
            self._ready_prompt()
            return

        m_rem = re.match(r'^REMOVE\s+"([^"]+)"\s*$', stripped, re.IGNORECASE)
        if not m_rem:
            m_rem = re.match(
                r"^REMOVE\s+([A-Za-z0-9_./-]+)\s*$", stripped, re.IGNORECASE
            )
        if m_rem:
            name = m_rem.group(1).strip()
            if "/" in name or name.startswith("."):
                self._put_line("?FC ERROR")
                self._ready_prompt()
                return
            try:
                self._machine.storage.delete(name)
            except Exception:
                self._note(f"REMOVE FAIL name={name!r}")
                self._put_line("?NF ERROR")
                self._ready_prompt()
                return
            self._flush_card()
            self._card_dirty = True
            self._note(f"REMOVE card={self._sd_path.name} name={name!r}")
            self._ready_prompt()
            return

        # NEW: SAVE/CSAVE "NAME" — same card.img Fat32 as PYTHON (JMRB1 image).
        # Host poke still feeds the RTL program RAM; the file itself lives on
        # the shared disk so BOARD µSD and OPEN/INPUT# see one catalog.
        # CSAVE is the Level II cassette alias (same path; no tape hardware).
        m_save = re.match(r'^C?SAVE\s+"([^"]+)"\s*$', stripped, re.IGNORECASE)
        if not m_save:
            m_save = re.match(r'^C?SAVE\s+([A-Za-z0-9_./-]+)\s*$', stripped, re.IGNORECASE)
        if m_save:
            name = m_save.group(1).strip()
            if "/" in name or name.startswith("."):
                self._put_line("?FC ERROR")
                self._ready_prompt()
                return
            records = list(self._machine.program.lines())
            if not records:
                self._put_line("(EMPTY)")
                self._ready_prompt()
                return
            try:
                self._machine.save_program(name)
            except Exception:
                self._put_line("?IO ERROR")
                self._ready_prompt()
                return
            self._flush_card()
            self._card_dirty = True
            self._note(f"SAVE card={self._sd_path.name} name={name!r} lines={len(records)}")
            self._ready_prompt()
            return

        # NEW: LOAD/CLOAD "NAME" from card.img (text .BAS seed or JMRB1 SAVE image)
        # CLOAD is the Level II cassette alias (same path; clears vars like NEW).
        m_load = re.match(r'^C?LOAD\s+"([^"]+)"\s*$', stripped, re.IGNORECASE)
        if not m_load:
            m_load = re.match(r'^C?LOAD\s+([A-Za-z0-9_./-]+)\s*$', stripped, re.IGNORECASE)
        if m_load:
            name = m_load.group(1)
            st = self._status()
            if st.get("waiting") or st.get("trap") or st.get("running"):
                self._cmd("RESET")
                self._note("RESET reason=pre-LOAD")
            try:
                self._machine.load_program(name)
            except Exception:
                self._note(f'LOAD FAIL name={name!r} (not on card.img)')
                self._put_line("?NF ERROR")
                self._ready_prompt()
                return
            self._poke_program_image()
            # FM load_program() calls new_program(), so clear RTL vars too.
            self._poke_variable_state()
            self._stats_cache = None  # NEW: monitor shows real program size
            self._note(
                f"LOAD card={self._sd_path.name} name={name!r} "
                f"end=0x{self._machine.memory.program_end:04x}"
            )
            self._ready_prompt()
            return

        # Numbered program line → tokenize locally, BULK poke image
        # NEW Phase2: while WAITING_INPUT, digits are INPUT reply not a program line
        st = self._status()
        if st.get("waiting"):
            self._send_keys(stripped)
            self._note(f"INPUT_KEYS text={stripped!r}")
            return

        if stripped[0].isdigit():
            self._machine.type_line(stripped)
            self._poke_program_image()
            self._put_chars(">")
            self._refresh_screen()
            return

        # Unknown immediate — do NOT key-inject (that garbled the glass)
        self._note(f"REJECT {stripped!r}")
        self._put_line("?SN ERROR")
        self._ready_prompt()

    def _decode_screen(self, body: str) -> str:
        """Decode SCREEN: escapes — \\\\ \\n \\xHH (semigraphics)."""
        out: list[str] = []
        i = 0
        n = len(body)
        while i < n:
            if body.startswith("\\\\", i):
                out.append("\\")
                i += 2
            elif body.startswith("\\n", i):
                out.append("\n")
                i += 2
            elif body.startswith("\\x", i) and i + 4 <= n:
                out.append(chr(int(body[i + 2 : i + 4], 16) & 0xFF))
                i += 4
            else:
                out.append(body[i])
                i += 1
        return "".join(out)

    def _refresh_screen(self) -> None:
        replies = self._cmd("SCREEN?")
        for r in replies:
            if r.startswith("SCREEN:"):
                body = r[len("SCREEN:") :]
                # NEW: keep TRS-80 semigraphics (\x8x) so SET(x,y) is visible
                self._screen = self._decode_screen(body)
                break
        # NEW: pull color plane for PhosphorScreen palette (same as PYTHON glass)
        creplies = self._cmd("COLOR?")
        for r in creplies:
            if r.startswith("COLOR:"):
                hx = r[len("COLOR:") :].strip()
                if len(hx) >= 6144:
                    try:
                        self._color_plane = bytearray.fromhex(hx[:6144])
                    except ValueError:
                        pass
                # NEW: host LINE paints survive COLOR? (plane was 0/black before)
                self._apply_host_pixel_colors()
                break
        # NEW: COLOR FG/BG for text ink (was always phosphor green on glass)
        ireplies = self._cmd("INK?")
        for r in ireplies:
            if r.startswith("INK "):
                try:
                    parts = dict(
                        p.split("=", 1) for p in r[4:].split() if "=" in p
                    )
                    self._color_fg = int(parts.get("fg", "1")) & 0xF
                    self._color_bg = int(parts.get("bg", "0")) & 0xF
                except ValueError:
                    pass
                break

    def color_plane_bytes(self) -> bytes:
        """NEW: packed 128×48×4 color plane for host glass (FPGA-SIM)."""
        return bytes(self._color_plane)

    def color_fg(self) -> int:
        """NEW: current COLOR foreground index for host text ink."""
        return int(self._color_fg) & 0xF

    def color_bg(self) -> int:
        """Current background read from the RTL INK? response."""
        return int(self._color_bg) & 0xF

    def _drain_trace(self) -> None:
        """Drain RTL TRACE into inspector heat + flight ring.

        Session log stays a bug/crash recorder: TYPE/NOTE always; µops only on
        FAULT dump (or JMR_TRACE_UOPS=1). Same shape later for BOARD UART.
        """
        replies = self._cmd("TRACE?")
        now = time.monotonic()
        names: list[str] = []
        upcs: list[int] = []
        last_upc = 0
        saw_trap = False
        full = self._trace_uops_full
        with self._trace.open("a", encoding="utf-8") as f:
            for r in replies:
                if not r.startswith("TRACE "):
                    continue
                body = r[6:]
                # Decode opcode → name for flight recorder / rare dumps
                decoded = body
                i = body.find("opcode=")
                name = None
                if i >= 0:
                    try:
                        num = int(body[i + 7:].split(None, 1)[0])
                        name = _op_name(num)
                        names.append(name)
                        decoded = re.sub(
                            r"opcode=\d+", f"op={name}", body, count=1,
                        )
                    except ValueError:
                        pass
                j = body.find("uPC=")
                upc_here = 0
                if j >= 0:
                    try:
                        upc_here = int(body[j + 4:].split(None, 1)[0], 0)
                        last_upc = upc_here
                    except ValueError:
                        pass
                if name is not None:
                    upcs.append(upc_here)
                if body.startswith("TRAP") or "bad_op=" in body:
                    saw_trap = True
                    f.write(body + "\n")
                    self._flight.append(decoded)
                elif full:
                    f.write(decoded + "\n")
                    self._flight.append(decoded)
                else:
                    self._flight.append(decoded)
        if not names and not saw_trap:
            return
        if names:
            self._last_uop = names[-1]
            self._uop_total += len(names)
            # Heartbeat so a hang still leaves breadcrumbs without GB logs
            if self._uop_total - self._uop_noted >= 100_000:
                self._note(
                    f"UOPS n={self._uop_total} last={self._last_uop} "
                    f"upc={self._last_upc:#06x}"
                )
                self._uop_noted = self._uop_total
        if last_upc:
            self._last_upc = last_upc
        # NEW: recent µop ring for open MICRO inspector
        if names:
            self._uop_ring = (self._uop_ring + names)[-16:]
            pairs = list(zip(names, upcs)) if len(upcs) == len(names) else [
                (n, last_upc) for n in names
            ]
            self._uop_upc_ring = (self._uop_upc_ring + pairs)[-16:]
            # NEW: F8 statement story — poll's arch_slowmo branch collects the
            # full (µop, µPC) list of the statement it is running
            if self._stmt_collect is not None:
                self._stmt_collect.extend(pairs)
        if saw_trap:
            self._dump_flight("TRACE_TRAP")
        # any µop = core + instruction flow + program fetch
        # NEW: under F8 one-µop pace do NOT stamp S1–S5 all at once — GUI
        # pipeline chase teaches FETCH→…→EXECUTE. Full-speed still floods heat.
        teach = bool(
            getattr(self, "arch_slowmo", False)
            or getattr(self, "arch_step_mode", False)
        )
        if teach:
            for key in ("MICRO", "PCU", "DISPATCH", "M_PROG"):
                self._activity[key] = now
        else:
            for key in ("MICRO", "PCU", "DISPATCH", "M_PROG",
                        "S1", "S2", "S3", "S4", "S5"):
                self._activity[key] = now
        # NEW: a drain batch can hold thousands of µops — stamping them all at
        # `now` lit every engine at once each frame.  Only the tail of the
        # batch gets engine stamps, back-dated so older µops start dimmer and
        # the grid shows "what the core just did", like PYTHON's one-at-a-time.
        tail = names[-24:]
        step = 0.05  # seconds of pre-fade per µop of age within the batch
        for idx, name in enumerate(tail):
            stamp = now - (len(tail) - 1 - idx) * step
            for key in _uop_arch_keys(name):
                if stamp > self._activity.get(key, 0.0):
                    self._activity[key] = stamp

    def activity(self) -> dict[str, float]:
        """NEW: wall-clock µop activity stamps for the architecture monitor."""
        return self._activity

    @property
    def last_uop(self) -> str:
        """NEW: name of the most recently traced µop (arch monitor MICRO box)."""
        return self._last_uop

    @property
    def last_upc(self) -> int:
        """NEW: last TRACE/STATUS µPC for MICRO inspector arrow."""
        return self._last_upc

    @property
    def last_host_line(self) -> str:
        """NEW: last typed/INPUT host line for TOKENIZER inspector."""
        return self._last_host_line

    def live_state(self) -> dict:
        """NEW: full snapshot for ArchitectureView open inspectors."""
        return self._live_fields()

    def screen_text(self) -> str:
        return self._screen

    def _cut_pending_story(self) -> list[tuple[str, int]] | None:
        """NEW: pop ONE statement (up to first END_STMT/NEXT_STATEMENT/HALT)
        off the leftover buffer; None if no complete statement is queued."""
        ends = ("END_STMT", "NEXT_STATEMENT", "HALT")
        for i, (n, _) in enumerate(self._stmt_pending):
            if n in ends:
                story = self._stmt_pending[: i + 1]
                self._stmt_pending = self._stmt_pending[i + 1:]
                return story
        return None

    def _run_one_statement(self) -> dict:
        """NEW: F8 statement story — hand the GUI the (µop, µPC) list of ONE
        statement per call.  One RUNCLK chunk can retire µops of several
        statements, so everything drained goes into _stmt_pending and each
        call narrates the next statement off that buffer (nothing is skipped —
        same statement-by-statement order PYTHON narrates).  Only clocks the
        core when the buffer has no complete statement queued.
        Waiting at an idle INPUT prompt it breaks after one chunk (no µops).
        Returns the final STATUS dict."""
        ends = ("END_STMT", "NEXT_STATEMENT", "HALT")
        clocks = 0
        story = self._cut_pending_story()
        if story is None:
            self._stmt_collect = self._stmt_pending  # drain appends here
            for _ in range(400):
                n0 = len(self._stmt_pending)
                # Small chunks: one RUNCLK can retire several µops,
                # so big chunks overshoot far into the next statement
                self._cmd("RUNCLK 50")
                clocks += 50
                self._drain_trace()
                st0 = self._status()
                if any(n in ends for n, _ in self._stmt_pending[n0:]):
                    break
                if st0.get("halted") or st0.get("trap"):
                    break
                if not st0.get("running") or st0.get("waiting"):
                    # NEW: stopped/INPUT wait with no µop retired this chunk —
                    # idle prompt (or reply still being consumed: next frame's
                    # poll continues it).  µops still flowing = INPUT_LINE just
                    # completed mid-chunk: keep collecting to the statement end.
                    if len(self._stmt_pending) == n0:
                        break
            self._stmt_collect = None
            story = self._cut_pending_story()
            if story is None:
                # No boundary reached (INPUT stall / halt / trap): narrate the
                # partial statement now — an INPUT wait can last forever.
                story = self._stmt_pending
                self._stmt_pending = []
        self.last_stmt_uops = story
        self.last_poll_cycles = clocks
        return self._status()

    def poll(self) -> None:
        if self._proc is None:
            self.last_poll_cycles = 0
            return
        # NEW: always clear first — F8 on→off must not reuse a huge stale budget
        self.last_poll_cycles = 0
        # NEW: F8 off — drop story leftovers; full speed runs millions of µops
        # past them, replaying them on the next F8 would narrate ancient history
        if not getattr(self, "arch_slowmo", False) and self._stmt_pending:
            self._stmt_pending = []
        try:
            # NEW: Architecture Monitor F7 µop-step — pause continuous RUNCLK
            if getattr(self, "arch_step_mode", False):
                if getattr(self, "arch_step_pending", False):
                    self.arch_step_pending = False
                    prev_uop = self._last_uop
                    prev_total = self._uop_total
                    # NEW: server-side STEPUOP — the sim stops the clock ON the
                    # µop retire, so F7 is exactly ONE µop per press like
                    # PYTHON (host-side RUNCLK chunks retired 2-4 µops/press:
                    # µops retire every ~2 clocks).  One round trip per press.
                    clocks = 0
                    for r in self._cmd("STEPUOP"):
                        m = re.search(r"clocks=(\d+)", r)
                        if m:
                            clocks = int(m.group(1))
                    self._drain_trace()
                    st = self._status()
                    self.last_poll_cycles = clocks
                    self._refresh_screen()
                    if self.sync_card():
                        self._stats_cache = None
                    self._stats_cache = None
                    # NEW: True when this F7 press actually retired a µop
                    self.arch_step_moved = self._uop_total > prev_total or (
                        bool(self._last_uop) and self._last_uop != prev_uop
                        and self._last_uop != "-"
                    )
                    self.arch_step_idle = not self.arch_step_moved
                else:
                    # Refresh STATUS/SCREEN without advancing the core
                    self._status()
                    self._refresh_screen()
                return
            st = self._status()
            if st.get("running") and not st.get("waiting") and not st.get("halted"):
                # NEW: F8 slow-mo — small RUNCLK chunks + report clocks so GUI
                # can pace like PYTHON (was always full-speed; delta stayed 0).
                if getattr(self, "arch_slowmo", False):
                    # NEW: F8 statement story — run to the END of ONE statement
                    # and hand the GUI its (µop, µPC) list; while the GUI
                    # narrates it, arch_hold parks the core (poll only refreshes
                    # STATUS/SCREEN so typing and cursor blink stay live).
                    if getattr(self, "arch_hold", False):
                        self.last_poll_cycles = 0
                    else:
                        st = self._run_one_statement()
                    if st.get("trap"):
                        self._note("poll TRAP")
                        self._dump_flight("POLL_TRAP")
                        # V1.8.4: with the RTL console the core already printed
                        # "?xx ERROR [IN n]" + READY and sits halted; RESET here
                        # rebooted the glass (banner) and wiped the program for
                        # any error that landed after type_line() returned
                        # (e.g. OPEN on a missing file, >1M clocks of SD scan).
                        if not self._rtl_console:
                            self._recover_core("TRAP")
                        self._ready_prompt()
                    elif st.get("halted"):
                        self._ready_prompt()
                    self._stats_cache = None
                else:
                    # Full-speed path — F8 off must reach here next frame
                    deadline = time.monotonic() + 0.2
                    clocks = 0
                    while True:
                        self._cmd("RUNCLK 100000")
                        clocks += 100000
                        st = self._status()
                        if (not st.get("running") or st.get("waiting")
                                or st.get("halted") or st.get("trap")):
                            break
                        if time.monotonic() >= deadline:
                            break
                    # Not used for delay when slowmo is off; still honest accounting
                    self.last_poll_cycles = clocks
                    self._drain_trace()
                    if st.get("trap"):
                        self._note("poll TRAP")
                        self._dump_flight("POLL_TRAP")
                        # V1.8.4: with the RTL console the core already printed
                        # "?xx ERROR [IN n]" + READY and sits halted; RESET here
                        # rebooted the glass (banner) and wiped the program for
                        # any error that landed after type_line() returned
                        # (e.g. OPEN on a missing file, >1M clocks of SD scan).
                        if not self._rtl_console:
                            self._recover_core("TRAP")
                        self._ready_prompt()
                    elif st.get("halted"):
                        self._ready_prompt()
                    self._stats_cache = None
            else:
                # NEW: F8 at an INPUT prompt / idle.  The old blind RUNCLK 100
                # consumed a queued INPUT reply AND ran the statements after it
                # at RTL speed, so the story never saw them (headless test:
                # 0 stories after a reply).  Under F8 use the statement
                # collector here too — idle it breaks after one 50-clock chunk
                # (same cost as before); with a reply queued it stops at the
                # first statement boundary so every statement gets narrated.
                # While the GUI narrates (arch_hold) do not clock at all.
                if getattr(self, "arch_slowmo", False):
                    if not getattr(self, "arch_hold", False):
                        self._run_one_statement()
                else:
                    self._cmd("RUNCLK 100")
                # NEW: idle / INPUT — zero budget so F8 does not stretch typing/blink
                self.last_poll_cycles = 0
            self._refresh_screen()
            if self.sync_card():
                self._stats_cache = None
        except RuntimeError:
            self.last_poll_cycles = 0

    def trace_path(self) -> Path | None:
        return self._trace

    def shutdown(self) -> None:
        if self._proc is not None:
            try:
                # Only persist sectors RTL actually wrote (SAVE / PRINT#).
                # Unconditional SD_FLUSH overwrote a newer burned card.img
                # with the stale SPI copy — DIR then missed new files.
                self.sync_card()
            except Exception:
                pass
            try:
                self._cmd("QUIT")
            except Exception:
                pass
            try:
                self._proc.terminate()
            except Exception:
                pass
            self._proc = None
        try:
            self._machine.trace.close()
        except Exception:
            pass
        # Host Fat32: same rule — do not rewrite card.img unless we dirtied it
        if getattr(self, "_card_dirty", False):
            try:
                self._sd_card.save_image(self._sd_path)
            except Exception:
                pass
