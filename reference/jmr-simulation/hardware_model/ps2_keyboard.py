"""Phase-2 PS/2 keyboard front-end → Keyboard Engine FIFO.

Nexys A7-100T: onboard PIC24 USB HID host emulates a PS/2 keyboard toward
the FPGA (scan code set 2, 11-bit frames). This module is the Python Hardware
Model of that FPGA front-end: scancode stream → ASCII → keyboard.push().

The Console never sees PS/2; it only reads the Keyboard Engine (same contract
as usb_hid.py and the UART path).
"""

from __future__ import annotations

from functional_model import memory_map as mm
from functional_model.memory import Memory

# Set-2 make codes → ASCII (unshifted / shifted). Extended keys use E0 prefix.
_SET2_ASCII: dict[int, tuple[str | None, str | None]] = {
    0x1C: ("a", "A"),
    0x32: ("b", "B"),
    0x21: ("c", "C"),
    0x23: ("d", "D"),
    0x24: ("e", "E"),
    0x2B: ("f", "F"),
    0x34: ("g", "G"),
    0x33: ("h", "H"),
    0x43: ("i", "I"),
    0x3B: ("j", "J"),
    0x42: ("k", "K"),
    0x4B: ("l", "L"),
    0x3A: ("m", "M"),
    0x31: ("n", "N"),
    0x44: ("o", "O"),
    0x4D: ("p", "P"),
    0x15: ("q", "Q"),
    0x2D: ("r", "R"),
    0x1B: ("s", "S"),
    0x2C: ("t", "T"),
    0x3C: ("u", "U"),
    0x2A: ("v", "V"),
    0x1D: ("w", "W"),
    0x22: ("x", "X"),
    0x35: ("y", "Y"),
    0x1A: ("z", "Z"),
    0x16: ("1", "!"),
    0x1E: ("2", "@"),
    0x26: ("3", "#"),
    0x25: ("4", "$"),
    0x2E: ("5", "%"),
    0x36: ("6", "^"),
    0x3D: ("7", "&"),
    0x3E: ("8", "*"),
    0x46: ("9", "("),
    0x45: ("0", ")"),
    0x5A: ("\r", "\r"),  # Enter
    0x76: ("\x1b", "\x1b"),  # Escape
    0x66: ("\x08", "\x08"),  # Backspace
    0x0D: ("\t", "\t"),
    0x29: (" ", " "),
    0x4E: ("-", "_"),
    0x55: ("=", "+"),
    0x54: ("[", "{"),
    0x5B: ("]", "}"),
    0x5D: ("\\", "|"),
    0x4C: (";", ":"),
    0x52: ("'", '"'),
    0x0E: ("`", "~"),
    0x41: (",", "<"),
    0x49: (".", ">"),
    0x4A: ("/", "?"),
}

# Extended (E0-prefixed) make codes.
# NEW V1.6: arrows match rtl/ps2_decode + functional_model.console
# (EDIT left/right; INKEY$/PEEK 17/18/19/20 while RUN).
_SET2_EXT: dict[int, str | None] = {
    0x75: "\x13",  # Up
    0x72: "\x14",  # Down
    0x6B: "\x11",  # Left
    0x74: "\x12",  # Right
}

BREAK_CODE = 0xF0
EXTEND_CODE = 0xE0

# Match UsbHidKeyboard typematic cadence (frame-driven poll).
TYPEMATIC_DELAY_TICKS = 30
TYPEMATIC_REPEAT_TICKS = 6


class Ps2Keyboard:
    """PS/2 set-2 scancode decoder feeding the Keyboard Engine FIFO."""

    def __init__(self, memory: Memory, keyboard) -> None:
        self.memory = memory
        self.keyboard = keyboard
        self.shift = False
        self.ctrl = False
        self._break = False
        self._extend = False
        self.device_cycles = 0
        self._held_code: int | None = None
        self._held_extend = False
        self._hold_ticks = 0
        self._break_callback = None

    def set_break_handler(self, callback) -> None:
        """Called when Pause/Break or Ctrl+C is pressed (sticky BREAK)."""
        self._break_callback = callback

    def inject_scancode(self, code: int) -> None:
        """One set-2 byte (as the PS/2 receiver would deliver)."""
        code &= 0xFF
        if code == EXTEND_CODE:
            self._extend = True
            return
        if code == BREAK_CODE:
            self._break = True
            return

        is_break = self._break
        is_ext = self._extend
        self._break = False
        self._extend = False

        # Shift / Ctrl tracking (left or right).
        if code in (0x12, 0x59):  # left/right shift
            self.shift = not is_break
            return
        if code == 0x14 and not is_ext:  # left Ctrl
            self.ctrl = not is_break
            return
        if code == 0x14 and is_ext:  # right Ctrl
            self.ctrl = not is_break
            return

        if is_break:
            if self._held_code == code and self._held_extend == is_ext:
                self._held_code = None
                self._hold_ticks = 0
            return

        # Ctrl+C → BREAK (same as USB HID path).
        if self.ctrl and code == 0x21:  # 'c'
            if self._break_callback is not None:
                self._break_callback()
            else:
                self.keyboard.push(0x03)
            return

        self._held_code = code
        self._held_extend = is_ext
        self._hold_ticks = 0
        self._emit(code, is_ext)

    def poll_typematic(self) -> None:
        """Advance typematic; call once per video frame (parity with USB HID)."""
        if self._held_code is None:
            return
        self._hold_ticks += 1
        if self._hold_ticks == TYPEMATIC_DELAY_TICKS or (
            self._hold_ticks > TYPEMATIC_DELAY_TICKS
            and (self._hold_ticks - TYPEMATIC_DELAY_TICKS) % TYPEMATIC_REPEAT_TICKS == 0
        ):
            self._emit(self._held_code, self._held_extend)

    def _emit(self, code: int, is_ext: bool) -> None:
        if is_ext:
            ch = _SET2_EXT.get(code)
            if ch:
                self.keyboard.push(ord(ch))
            return
        pair = _SET2_ASCII.get(code)
        if pair is None:
            return
        unshifted, shifted = pair
        glyph = shifted if self.shift else unshifted
        if glyph is None:
            return
        self.keyboard.push(ord(glyph))

    def inject_text_as_scancodes(self, text: str) -> None:
        """Test helper: approximate make codes for ASCII (letters/digits/CR)."""
        reverse: dict[str, int] = {}
        for code, (u, s) in _SET2_ASCII.items():
            if u:
                reverse[u] = code
            if s and s not in reverse:
                reverse[s] = code
        for ch in text:
            low = ch.lower()
            code = reverse.get(ch) or reverse.get(low)
            if code is None:
                continue
            need_shift = ch.isupper() or (ch in '!@#$%^&*()_+{}|:"<>?~')
            if need_shift:
                self.inject_scancode(0x12)  # shift make
            self.inject_scancode(code)
            self.inject_scancode(BREAK_CODE)
            self.inject_scancode(code)
            if need_shift:
                self.inject_scancode(BREAK_CODE)
                self.inject_scancode(0x12)
            # Clear typematic hold after scripted make/break.
            self._held_code = None
            self._hold_ticks = 0
