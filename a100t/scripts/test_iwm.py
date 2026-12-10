#!/usr/bin/env python3
"""Check drive selection at the real IWM/floppy boundary."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
UP=ROOT/'source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a/rtl'
out=ROOT/'build/iwm';out.mkdir(parents=True,exist_ok=True)
files=[ROOT/'rtl/iwm.v',ROOT/'rtl/floppy.v']+[UP/n for n in ('floppy_track_encoder.v','floppy_track_decoder.v','floppy_write_committer.v')]
with (out/'build.log').open('w') as log:
 subprocess.run(['verilator','--cc','--exe','--build','-j','4','--top-module','iwm','--Mdir',str(out),'-Wno-fatal',*map(str,files),str(ROOT/'sim/test_iwm.cpp')],stdout=log,stderr=subprocess.STDOUT,check=True)
subprocess.run([str(out/'Viwm')],check=True)
