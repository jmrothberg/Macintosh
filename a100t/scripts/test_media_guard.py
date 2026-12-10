#!/usr/bin/env python3
"""Check target-specific media safety without emulating the Macintosh boot."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'build/media-guard';out.mkdir(parents=True,exist_ok=True)
with (out/'build.log').open('w') as log:
 subprocess.run(['verilator','--cc','--exe','--build','-j','4','--top-module','mac_media_guard','--Mdir',str(out),'-Wno-fatal',str(ROOT/'rtl/mac_media_guard.sv'),str(ROOT/'sim/test_media_guard.cpp')],stdout=log,stderr=subprocess.STDOUT,check=True)
subprocess.run([str(out/'Vmac_media_guard')],check=True)
