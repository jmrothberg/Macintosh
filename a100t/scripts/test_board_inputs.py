#!/usr/bin/env python3
"""Digital input tests only; no synthesis or hardware access."""
from pathlib import Path
import os,shutil,subprocess
ROOT=Path(__file__).resolve().parents[1]
def main():
 build=ROOT/'build';build.mkdir(exist_ok=True)
 for top,test,params in [('mac_keyboard','test_keyboard.cpp',['-GCLK_HZ=4000000']),('ps2_kbd','test_key_bridge.cpp',['-GSTREAM_INPUT=1'])]:
  rtl=ROOT/('rtl/board' if top=='mac_keyboard' else 'rtl')/(top+'.sv')
  out=build/('test-'+top)
  with (build/(top+'-test-build.log')).open('w') as log:
   subprocess.run(['verilator','--cc','--exe','--build','-j','4','--top-module',top,'--Mdir',str(out),'-Wno-fatal',*params,str(rtl),str(ROOT/'sim'/test)],stdout=log,stderr=subprocess.STDOUT,check=True)
  subprocess.run([str(out/('V'+top))],check=True)
 tools=Path(os.environ.get('OSS_CAD_BIN','/home/jonathan/opt/oss-cad-suite/bin'))
 iv=shutil.which('iverilog') or str(tools/'iverilog');vvp=shutil.which('vvp') or str(tools/'vvp')
 for top,files in [('tb_joystick',['rtl/board/mac_joystick.sv','rtl/board/jmr_joystick_engine.sv','rtl/board/jmr_i2c_master.sv','sim/tb_joystick.sv']),('tb_keyboard_reports',['hardware/keyboard/keybaord_w_trackball/keyboard_reports.sv','hardware/keyboard/keybaord_w_trackball/tb_keyboard_reports.sv'])]:
  out=build/top
  subprocess.run([iv,'-g2012','-s',top,'-o',str(out),*[str(ROOT/f) for f in files]],check=True)
  subprocess.run([vvp,str(out)],check=True)
 subprocess.run(['python3','-m','unittest','discover','-s','tests','-v'],cwd=ROOT,check=True)
 subprocess.run(['python3','-m','unittest','discover','-s','hardware/keyboard/keybaord_w_trackball','-p','test_program_keyboard.py'],cwd=ROOT,check=True)
if __name__=='__main__':main()
