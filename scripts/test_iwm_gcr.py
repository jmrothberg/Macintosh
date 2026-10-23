#!/usr/bin/env python3
"""Decode and compare complete tracks through both real IWM drives and FAT32/SPI."""
from pathlib import Path
import subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.make_sim_card import make_card
UP=ROOT/'source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a/rtl'
out=ROOT/'build/iwm-gcr';out.mkdir(parents=True,exist_ok=True)
files=[ROOT/p for p in ('sim/iwm_gcr_test.sv','rtl/iwm.v','rtl/floppy.v','rtl/track_cache.sv','rtl/fat32_image.sv','rtl/sd_spi_master.sv')]+[UP/n for n in ('floppy_track_encoder.v','floppy_track_decoder.v','floppy_write_committer.v')]
with (out/'build.log').open('w') as log:
 subprocess.run(['verilator','--cc','--exe','--build','-j','4','--top-module','iwm_gcr_test','--Mdir',str(out),'-Wno-fatal',*map(str,files),str(ROOT/'sim/test_iwm_gcr.cpp')],stdout=log,stderr=subprocess.STDOUT,check=True)
with tempfile.TemporaryDirectory(prefix='mac-iwm-gcr-') as tmp:
 # Deterministic distinct payloads exercise every byte value without relying
 # on the user's installed games or mutable working disks.
 boot=Path(tmp)/'boot.dsk';game=Path(tmp)/'game.dsk'
 for path,seed,label in ((boot,17,b'Test BOOT'),(game,113,b'Test GAME')):
  data=bytearray(((i*37+(i>>8)*13+seed)^(i>>16))&255 for i in range(409600))
  data[:2]=b'LK';data[1024:1026]=b'\xd2\xd7'
  data[1060]=len(label);data[1061:1061+len(label)]=label
  path.write_bytes(data)
 card=Path(tmp)/'card.img';make_card(boot,card,[game])
 subprocess.run([str(out/'Viwm_gcr_test'),str(card),str(boot),str(game)],check=True)
