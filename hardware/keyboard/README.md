# C3 keyboard firmware and programmer

Start with the [keyboard and board guide](../../docs/KEYBOARD_AND_BOARDS.md) for power, card removal, adapter selection and programming commands.

- `c3-basic-reference/`: unchanged BASIC programmer, HDL, tests and historical instructions. Its preserved local image restores BASIC ASCII operation.
- `c3-mac-reports/`: Mac full-report forwarder and exhaustive byte-forwarding test. Built image is local under `build/keyboard-image/`.
- `program_keyboard.py`: new explicit `basic` / `mac-reports` image selector around the original checked programmer backend.
- `provenance.json`: original copied-file hashes and source commit.

```bash
python3 scripts/test_board_inputs.py
python3 scripts/build_keyboard.py
python3 hardware/keyboard/program_keyboard.py --firmware mac-reports --detect-only
```

Run these from the repository root. The build uses Yosys, nextpnr-machxo2 and ecppack, and does not access USB. Detection is read-only; `--flash` deliberately programs U3 and is described in the linked guide. Preserve the original target-ID, image-hash and status-pin checks. The Mac selector additionally checks the generated manifest and source hash.

Eighteen project Python tests and five preserved programmer tests pass, with USB mocked. UART/report, Mac-key-protocol, joystick and U3 digital fixtures pass. The forwarding image builds, but real Macintosh keyboard operation has not yet been accepted. The BASIC project and working BASIC firmware files are unchanged.
