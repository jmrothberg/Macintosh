#!/usr/bin/env python3
"""Verify two-drive cache write isolation through real FAT32/SPI transactions."""
from pathlib import Path
import subprocess
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.make_sim_card import make_card

def main():
    out=ROOT/'build/multidisk-cache';out.mkdir(parents=True,exist_ok=True)
    command=['verilator','--cc','--exe','--build','-j','4','--top-module','track_cache','--Mdir',str(out),'-Wno-fatal','-GFAT32_CARD=1','-GMULTIDISK=1']
    command += [str(ROOT/p) for p in ['rtl/track_cache.sv','rtl/fat32_image.sv','rtl/sd_spi_master.sv','sim/test_multidisk.cpp']]
    with (out/'build.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
    boot=ROOT/'disks/library/write-paint-missile.dsk';game=ROOT/'games/05-Missile-and-Orion.dsk'
    with tempfile.TemporaryDirectory(prefix='mac-cache-test-') as tmp:
        card=Path(tmp)/'card.img';make_card(boot,card,[game])
        subprocess.run([str(out/'Vtrack_cache'),str(card),str(boot),str(game)],check=True)
if __name__=='__main__':main()
