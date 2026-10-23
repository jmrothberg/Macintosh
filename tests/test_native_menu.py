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
# Real Finder About screenshot, cropped at exact2x; blank only the existing
# browser decoration so this fixture tests the RTL-generated logo itself.
about=Image.open(ROOT/'web-emulator/evidence/jmr-finder-logo.png').convert('L').crop((88,108,1112,792)).resize((512,342),Image.Resampling.NEAREST)
about=about.point(lambda p:255 if p>127 else 0)
about.paste(255,(388,0,506,19)) # Remove browser-host menus from screenshot fixture.
about.paste(255,(161,91,351,186));(OUT/'about.raw').write_bytes(about.tobytes())
logo=Image.open(ROOT/'web-emulator/assets/enterprise-native.png').convert('L')
(OUT/'logo.raw').write_bytes(logo.tobytes())
subprocess.run([str(OUT/'obj/Vmac_disk_menu'),str(raw),str(OUT/'about.raw'),str(OUT/'logo.raw')],check=True,cwd=ROOT)
