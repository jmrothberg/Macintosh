#!/usr/bin/env python3
"""Build native menu unit simulation on a saved real guest raster (not full-system acceptance)."""
from pathlib import Path
import subprocess
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'build/native-menu-test';OUT.mkdir(parents=True,exist_ok=True)
raw=OUT/'guest.raw'
raw.write_bytes(Image.open(ROOT/'web-emulator/evidence/native-menu-guest.png').convert('L').tobytes())
subprocess.run(['verilator','--cc','--exe','--build','-Wno-fatal','-I'+str(ROOT/'rtl/board'),'--top-module','mac_disk_menu','--Mdir',str(OUT/'obj'),str(ROOT/'rtl/board/mac_disk_menu.sv'),str(ROOT/'sim/test_disk_menu.cpp')],check=True,cwd=ROOT)
subprocess.run([str(OUT/'obj/Vmac_disk_menu'),str(raw)],check=True,cwd=ROOT)
