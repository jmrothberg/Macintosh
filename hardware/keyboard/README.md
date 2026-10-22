# Keyboard source preparation

Start with [the keyboard and board guide](../../docs/KEYBOARD_AND_BOARDS.md).

- `c3-basic-reference/`: exact copies of the existing BASIC programmer, HDL, tests and instructions. The local ignored `.bit` is the original BASIC image, **not Macintosh firmware**.
- `c3-mac-reports/`: new unsynthesized report-forwarding HDL and a self-checking digital test. No new `.bit` or programming recipe yet.
- `provenance.json`: original paths, source HEAD and exact copied-file hashes.

The BASIC source README has historical status and links relative to its original repository. The project guide above explains relocation and current scope. Neither the BASIC program nor the live Macintosh GUI was modified.

Simulation-only checks on this PC (do not run the archived synthesis script):

```bash
cd /home/jonathan/Macintosh
python3 -m unittest discover -s hardware/keyboard/c3-basic-reference -p test_program_keyboard.py
/home/jonathan/opt/oss-cad-suite/bin/iverilog -g2012 -s tb_keyboard_reports -o /tmp/mac-keyboard-reports-test hardware/keyboard/c3-mac-reports/keyboard_reports.sv hardware/keyboard/c3-mac-reports/tb_keyboard_reports.sv
/home/jonathan/opt/oss-cad-suite/bin/vvp /tmp/mac-keyboard-reports-test
```

The five mocked programmer tests and forwarding test passed October 22, 2026. No synthesis or device access was used. The copied BASIC HDL test is a historical output-printing fixture, not a new Macintosh acceptance test.
