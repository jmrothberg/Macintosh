#!/usr/bin/env python3
"""Build the PC RTL simulator only. Never invokes FPGA synthesis or programming."""
from pathlib import Path
import os,shutil,subprocess,argparse
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a'
BUILD=ROOT/'build'
def main():
 p=argparse.ArgumentParser();p.add_argument('--test-paired-return',action='store_true',help='Test the 512K native menu and repeated ejects through FAT32/SPI');p.add_argument('--test-cache',action='store_true');p.add_argument('--fat32',action='store_true',help='Build separate FAT32 BOOT.DSK backend');p.add_argument('--test-fat32',action='store_true');p.add_argument('--test-video',action='store_true');p.add_argument('--test-mouse',action='store_true');p.add_argument('--test-audio',action='store_true');a=p.parse_args();BUILD.mkdir(exist_ok=True)
 gh=shutil.which('ghdl');env=os.environ.copy()
 if not gh:
  tool=ROOT/'.tools/ghdl';gh=str(tool/'usr/bin/ghdl-mcode')
  env['LD_LIBRARY_PATH']=str(tool/'usr/lib/x86_64-linux-gnu')
  env['GHDL_PREFIX']=str(tool/'usr/lib/ghdl/mcode/vhdl')
  if not Path(gh).exists():raise SystemExit('Install GHDL (with Verilog output support), or run scripts/bootstrap_ghdl.sh first.')
 with (BUILD/'via6522.v').open('w') as f:subprocess.run([gh,'--synth','--std=08','-fsynopsys','--out=verilog',str(SRC/'rtl/via6522.vhd'),'-e','via6522'],env=env,stdout=f,check=True)
 rom=ROOT/'roms/Macintosh-128K-28BA61CE.rom'
 b=rom.read_bytes()
 if len(b)!=65536:raise SystemExit('Expected original 64KiB ROM')
 (BUILD/'mac-rom.hex').write_text(''.join(b[i:i+2].hex()+'\n' for i in range(0,len(b),2)))
 for n in ['microrom.mem','nanorom.mem']:shutil.copy(SRC/'rtl/fx68k'/n,BUILD/n)
 local=['mac128_top.sv','mac_media_guard.sv','mac_disk_write_mux.sv','track_cache.sv','fat32_image.sv','sd_spi_master.sv','scc.v','scc_tx.sv','dataController_top.sv','iwm.v','floppy.v','ps2_kbd.sv','fx68k.sv']
 upstream=['addrController_top.v','addrDecoder.v','videoTimer.v','videoShifter.v','ps2_mouse.v','rtc.v','uart/txuart.v','uart/rxuart.v','floppy_track_encoder.v','floppy_track_decoder.v','floppy_write_committer.v','disk_pwm_duty.v','fx68k/fx68kAlu.sv','fx68k/uaddrPla.sv']
 files=[ROOT/'rtl/board/mac_disk_menu.sv']+[ROOT/'rtl'/n for n in local]+[SRC/'rtl'/n for n in upstream]+[BUILD/'via6522.v']
 if a.test_paired_return:
  from scripts.test_paired_return import run
  run(files,SRC/'rtl')
  return
 cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','mac128_top','--Mdir',str(BUILD/('core-fat32' if a.fat32 else 'core')),'-GFAT32_CARD='+str(int(a.fat32)),'-Wno-fatal','-I'+str(SRC/'rtl'),'-I'+str(ROOT/'rtl/board'),'-CFLAGS','-O3'+(' -DMAC_FAT32_CARD' if a.fat32 else ''),'-MAKEFLAGS','OPT_FAST=-O3']+list(map(str,files))+[str(ROOT/'sim/main.cpp')]
 with (BUILD/('core-fat32-build.log' if a.fat32 else 'core-build.log')).open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
 print('Built '+str(BUILD/('core-fat32' if a.fat32 else 'core')/'Vmac128_top'))
 if a.test_audio:
  cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','mac_audio','--Mdir',str(BUILD/'audio'),'-Wno-fatal',str(ROOT/'rtl/board/mac_audio.sv'),str(ROOT/'sim/test_audio.cpp')]
  with (BUILD/'audio-build.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
  subprocess.run([str(BUILD/'audio/Vmac_audio')],check=True)
 if a.test_mouse:
  cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','ps2_mouse_host','--Mdir',str(BUILD/'mouse'),'-Wno-fatal','-GCLK_HZ=100000','-GPOWER_CYCLES=500','-GINHIBIT_CYCLES=100','-GSETUP_CYCLES=10','-GTIMEOUT_CYCLES=10000','-GFRAME_TIMEOUT_CYCLES=200',str(ROOT/'rtl/board/ps2_mouse_host.sv'),str(ROOT/'sim/test_mouse.cpp')]
  with (BUILD/'mouse-build.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
  subprocess.run([str(BUILD/'mouse/Vps2_mouse_host')],check=True)
 if a.test_video:
  cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','mac_vga','--Mdir',str(BUILD/'vga'),'-Wno-fatal',str(ROOT/'rtl/board/mac_vga.sv'),str(ROOT/'sim/test_vga.cpp')]
  with (BUILD/'vga-build.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
  subprocess.run([str(BUILD/'vga/Vmac_vga')],check=True)
 if a.test_fat32:
  cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','fat32_image','--Mdir',str(BUILD/'fat32'),'-Wno-fatal',str(ROOT/'rtl/fat32_image.sv'),str(ROOT/'rtl/sd_spi_master.sv'),str(ROOT/'sim/test_fat32.cpp')]
  with (BUILD/'fat32-build.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
  subprocess.run([str(BUILD/'fat32/Vfat32_image')],check=True)
 if a.test_cache:
  cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','track_cache','--Mdir',str(BUILD/'cache'),'-Wno-fatal',str(ROOT/'rtl/track_cache.sv'),str(ROOT/'rtl/fat32_image.sv'),str(ROOT/'rtl/sd_spi_master.sv'),str(ROOT/'sim/test_cache.cpp')]
  with (BUILD/'cache-build.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
  exe=str(BUILD/'cache/Vtrack_cache')
  subprocess.run([exe],check=True)
  for fault in ['JMR_SD_BAD_R7','JMR_SD_BAD_OCR','JMR_SD_DROP_FIRST_READ_TOKEN','MAC_SD_REJECT_WRITE']:subprocess.run([exe],env={**os.environ,fault:'1'},check=True)
  gcr_files=[ROOT/'sim/gcr_test.sv',ROOT/'rtl/track_cache.sv',ROOT/'rtl/fat32_image.sv',ROOT/'rtl/sd_spi_master.sv',ROOT/'rtl/floppy.v']+[SRC/'rtl'/n for n in ['floppy_track_encoder.v','floppy_track_decoder.v','floppy_write_committer.v']]
  cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','gcr_test','--Mdir',str(BUILD/'gcr'),'-Wno-fatal']+list(map(str,gcr_files))+[str(ROOT/'sim/test_gcr.cpp')]
  with (BUILD/'gcr-build.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
  subprocess.run([str(BUILD/'gcr/Vgcr_test')],check=True)
  write_files=[ROOT/'sim/gcr_write_test.sv']+gcr_files[1:]
  cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','gcr_write_test','--Mdir',str(BUILD/'gcr_write'),'-Wno-fatal']+list(map(str,write_files))+[str(ROOT/'sim/test_gcr_write.cpp')]
  with (BUILD/'gcr-write-build.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
  subprocess.run([str(BUILD/'gcr_write/Vgcr_write_test')],check=True)
if __name__=='__main__':main()
