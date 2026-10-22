#!/usr/bin/env python3
"""Build the PC RTL simulator only. Never invokes FPGA synthesis or programming."""
from pathlib import Path
import os,shutil,subprocess,argparse
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a'
BUILD=ROOT/'build'
def main():
 p=argparse.ArgumentParser();p.add_argument('--test-cache',action='store_true');a=p.parse_args();BUILD.mkdir(exist_ok=True)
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
 local=['mac128_top.sv','track_cache.sv','sd_spi_master.sv','dataController_top.sv','iwm.v','floppy.v','ps2_kbd.sv','fx68k.sv']
 upstream=['addrController_top.v','addrDecoder.v','videoTimer.v','videoShifter.v','ps2_mouse.v','rtc.v','scc.v','uart/txuart.v','uart/rxuart.v','floppy_track_encoder.v','floppy_track_decoder.v','floppy_write_committer.v','disk_pwm_duty.v','fx68k/fx68kAlu.sv','fx68k/uaddrPla.sv']
 files=[ROOT/'rtl'/n for n in local]+[SRC/'rtl'/n for n in upstream]+[BUILD/'via6522.v']
 cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','mac128_top','--Mdir',str(BUILD/'core'),'-Wno-fatal','-I'+str(SRC/'rtl'),'-CFLAGS','-O3','-MAKEFLAGS','OPT_FAST=-O3']+list(map(str,files))+[str(ROOT/'sim/main.cpp')]
 with (BUILD/'core-build.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
 print('Built build/core/Vmac128_top; launch python3 GUI.py')
 if a.test_cache:
  cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','track_cache','--Mdir',str(BUILD/'cache'),'-Wno-fatal',str(ROOT/'rtl/track_cache.sv'),str(ROOT/'rtl/sd_spi_master.sv'),str(ROOT/'sim/test_cache.cpp')]
  with (BUILD/'cache-build.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
  exe=str(BUILD/'cache/Vtrack_cache')
  subprocess.run([exe],check=True)
  for fault in ['JMR_SD_BAD_R7','JMR_SD_BAD_OCR','JMR_SD_DROP_FIRST_READ_TOKEN','MAC_SD_REJECT_WRITE']:subprocess.run([exe],env={**os.environ,fault:'1'},check=True)
  gcr_files=[ROOT/'sim/gcr_test.sv',ROOT/'rtl/track_cache.sv',ROOT/'rtl/sd_spi_master.sv',ROOT/'rtl/floppy.v']+[SRC/'rtl'/n for n in ['floppy_track_encoder.v','floppy_track_decoder.v','floppy_write_committer.v']]
  cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','gcr_test','--Mdir',str(BUILD/'gcr'),'-Wno-fatal']+list(map(str,gcr_files))+[str(ROOT/'sim/test_gcr.cpp')]
  with (BUILD/'gcr-build.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
  subprocess.run([str(BUILD/'gcr/Vgcr_test')],check=True)
  write_files=[ROOT/'sim/gcr_write_test.sv']+gcr_files[1:]
  cmd=['verilator','--cc','--exe','--build','-j','4','--top-module','gcr_write_test','--Mdir',str(BUILD/'gcr_write'),'-Wno-fatal']+list(map(str,write_files))+[str(ROOT/'sim/test_gcr_write.cpp')]
  with (BUILD/'gcr-write-build.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
  subprocess.run([str(BUILD/'gcr_write/Vgcr_write_test')],check=True)
if __name__=='__main__':main()
