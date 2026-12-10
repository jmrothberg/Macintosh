#!/usr/bin/env python3
"""Exercise sector write ownership independently of read-drive switching."""
from pathlib import Path
import subprocess
ROOT = Path(__file__).resolve().parents[1]
out = ROOT / 'build/disk-write-mux'
out.mkdir(parents=True, exist_ok=True)
with (out / 'build.log').open('w') as log:
    subprocess.run(['verilator', '--cc', '--exe', '--build', '-j', '4',
                    '--top-module', 'mac_disk_write_mux', '--Mdir', str(out),
                    '-Wno-fatal', str(ROOT / 'rtl/mac_disk_write_mux.sv'),
                    str(ROOT / 'sim/test_disk_write_mux.cpp')],
                   stdout=log, stderr=subprocess.STDOUT, check=True)
subprocess.run([str(out / 'Vmac_disk_write_mux')], check=True)
