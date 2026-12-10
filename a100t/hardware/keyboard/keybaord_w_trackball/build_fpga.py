#!/usr/bin/env python3
"""Build/check a selected CSG324 board. Never programs connected hardware."""
from pathlib import Path
import argparse,os,shutil,subprocess,hashlib,json,datetime
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def main():
 p=argparse.ArgumentParser();p.add_argument('--board',choices=['jmr'],default='jmr',help='Select physical board; outputs remain separate');p.add_argument('--implement',action='store_true',help='Run place/route and timing checks after synthesis')
 p.add_argument('--bitstream',action='store_true',help='Also generate a local experimental bitstream if implementation gates pass')
 p.add_argument('--ram512',action='store_true',help='Build the separate 512K image. Does not replace fpga/Macintosh.bit')
 a=p.parse_args()
 vivado=shutil.which('vivado') or '/tools/Xilinx/2026.1/Vivado/bin/vivado'
 if not Path(vivado).exists():p.error('Vivado is required')
 base=HERE/'build/fpga'
 stage='bitstream' if a.bitstream else 'implementation' if a.implement else 'synthesis'
 run_id=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
 out=base/'runs'/stage/run_id;out.mkdir(parents=True,exist_ok=False)
 src=ROOT/'source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a/rtl'
 rom=(ROOT/'roms/Macintosh-128K-28BA61CE.rom').read_bytes()
 if len(rom)!=65536:p.error('Expected original 64 KiB ROM')
 (out/'mac-rom.hex').write_text(''.join(rom[i:i+2].hex()+'\n' for i in range(0,len(rom),2)))
 for name in ['microrom.mem','nanorom.mem']:shutil.copy(src/'fx68k'/name,out/name)
 env={**os.environ,'TRACKBALL_DIR':str(HERE),'MAC_ROOT':str(ROOT),'MAC_BOARD':a.board,'MAC_IMPLEMENT':str(int(a.implement or a.bitstream)),'MAC_BITSTREAM':str(int(a.bitstream)),'MAC_RAM512':str(int(a.ram512))}
 compat=Path(vivado).resolve().parents[1]/'lib/lnx64.o/Ubuntu/24'
 if compat.exists():env['LD_LIBRARY_PATH']=str(compat)+os.pathsep+env.get('LD_LIBRARY_PATH','')
 def hashes():
  paths=[*ROOT.glob('rtl/**/*.sv'),*ROOT.glob('rtl/**/*.v'),*ROOT.glob('rtl/**/*.vh'),*ROOT.glob('constraints/*.xdc'),*HERE.glob('*.sv'),HERE/'build_fpga.py',HERE/'build_fpga.tcl',*src.rglob('*')]
  return {str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(set(paths)) if f.is_file()}
 before=hashes()
 marker=out/'build-success.txt' 
 # Every invocation has a fresh directory; prior bits/reports/manifests survive.
 with (out/'build.log').open('w') as log:
  result=subprocess.run([vivado,'-mode','batch','-nojournal','-nolog','-source',str(HERE/'build_fpga.tcl')],cwd=out,env=env,stdout=log,stderr=subprocess.STDOUT)
 print('Vivado log:',out/'build.log')
 code=result.returncode or (0 if marker.exists() else 1)
 if hashes()!=before:
  print('Sources changed during build; output is stale. Rebuild before use.')
  code=1
 if code==0:
  bit=out/'Macintosh-JMR-A100T-D3-Trackball.bit'
  record={'input_variant':'keybaord_w_trackball','board':a.board,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'part':'xc7a100tcsg324-1','implemented':a.implement or a.bitstream,'bitstream':a.bitstream,'ram512':a.ram512,'hardware_tested':False,'sources':before,'rom_sha256':hashlib.sha256(rom).hexdigest()}
  if bit.exists():record['bitstream_sha256']=hashlib.sha256(bit.read_bytes()).hexdigest()
  # The 512K file is a second image. The load command still reads Macintosh.bit.
  # Macintosh-512k.bit stays as the earlier image. This build writes a new file.
  if a.ram512 and a.bitstream and bit.exists():
   dest=ROOT/'fpga'/'Macintosh-512k-4.bit'
   shutil.copyfile(bit,dest)
   print('512K bitstream:',dest)
  (out/'manifest.json').write_text(json.dumps(record,indent=2)+'\n')
 else:marker.unlink(missing_ok=True)
 raise SystemExit(code)
if __name__=='__main__':main()
