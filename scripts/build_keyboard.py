#!/usr/bin/env python3
"""Build the C3 Mac report-forwarder image. Does not access hardware."""
from pathlib import Path
import hashlib,json,os,subprocess
ROOT=Path(__file__).resolve().parents[1]
def main():
 tools=Path(os.environ.get('OSS_CAD_BIN','/home/jonathan/opt/oss-cad-suite/bin'))
 src=ROOT/'hardware/keyboard/c3-mac-reports';out=ROOT/'build/keyboard-image';out.mkdir(parents=True,exist_ok=True)
 def run(name,*args):subprocess.run([str(tools/name),*map(str,args)],cwd=out,check=True)
 run('iverilog','-g2012','-s','tb_keyboard_reports','-o','test',src/'keyboard_reports.sv',src/'tb_keyboard_reports.sv')
 run('vvp','test')
 run('yosys','-Q','-T','-p',f'read_verilog -sv {src}/keyboard_reports.sv; synth_lattice -family xo2 -top keyboard_reports -json keyboard_reports.json')
 run('nextpnr-machxo2','--device','LCMXO2-1200HC-4SG32I','--json','keyboard_reports.json','--lpf',src/'keyboard_reports.lpf','--textcfg','keyboard_reports.config','--freq','25')
 run('ecppack','--compress','keyboard_reports.config','keyboard_reports.bit')
 image=out/'keyboard_reports.bit'
 (out/'manifest.json').write_text(json.dumps({'firmware':'mac-reports','target_id':'012ba043','image':image.name,'sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'source_sha256':hashlib.sha256((src/'keyboard_reports.sv').read_bytes()).hexdigest(),'hardware_tested':False},indent=2)+'\n')
 print('Built experimental Mac report image:',image)
if __name__=='__main__':main()
