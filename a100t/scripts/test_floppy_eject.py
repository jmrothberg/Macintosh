#!/usr/bin/env python3
"""Validate real floppy eject while a checksum-valid sector drains."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
UP=ROOT/'source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a/rtl'
out=ROOT/'build/floppy-eject';out.mkdir(parents=True,exist_ok=True)
files=[ROOT/'sim/floppy_eject_test.sv',ROOT/'rtl/floppy.v']+[UP/n for n in ('floppy_track_encoder.v','floppy_track_decoder.v','floppy_write_committer.v')]
with (out/'build.log').open('w') as log:
 subprocess.run(['verilator','--cc','--exe','--build','-j','4','--top-module','floppy_eject_test','--Mdir',str(out),'-Wno-fatal',*map(str,files),str(ROOT/'sim/test_floppy_eject.cpp')],stdout=log,stderr=subprocess.STDOUT,check=True)
subprocess.run([str(out/'Vfloppy_eject_test')],check=True)
