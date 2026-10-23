#!/usr/bin/env python3
"""Explicit U3 candidate/recovery selection using the proven C3 programmer checks."""
from pathlib import Path
import argparse,hashlib,importlib.util,json
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('c3_programmer',HERE.parent/'c3_programmer.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def select_firmware(name):
 if name=='recovery':
  p.IMAGE=HERE.parents[2]/'archive/basic-recovery/keyboard/keyboard_bridge.bit'
  original='/home/jonathan/JMR-BASIC-FPGA-COMPUTER/pcb/asic_carrier_m2_c3/programming/usb_keyboard/keyboard_bridge.bit'
  p.EXPECTED_SHA256=json.loads((HERE/'originals.json').read_text())[original]
 else:
  m=json.loads((HERE.parents[2]/'fpga/keyboard-manifest.json').read_text())
  if (m['firmware'],m['target_id'],m['image'])!=('keybaord_w_trackball','012ba043','keybaord_w_trackball.bit'):raise ValueError('Wrong U3 manifest')
  for name,digest in m['sources'].items():
   source=(HERE/name).resolve()
   if not source.is_relative_to(HERE) or sha(source)!=digest:raise ValueError('Candidate source changed; rebuild: '+name)
  p.IMAGE=HERE.parents[2]/'fpga/keyboard-trackball.bit';p.EXPECTED_SHA256=m['sha256']
 if sha(p.IMAGE)!=p.EXPECTED_SHA256:raise ValueError('Image checksum mismatch')
 return p.IMAGE

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--firmware',choices=['trackball','recovery'],required=True)
 action=ap.add_mutually_exclusive_group(required=True)
 action.add_argument('--check',action='store_true',help='Verify files only; no USB access')
 action.add_argument('--detect-only',action='store_true')
 action.add_argument('--flash',action='store_true',help='Deliberately program carrier U3, with FPGA card removed')
 a=ap.parse_args()
 try:
  print('Verified:',select_firmware(a.firmware))
  if not a.check:p.program(detect_only=a.detect_only)
 except Exception as error:ap.exit(1,'STOPPED: '+str(error)+'\n')
if __name__=='__main__':main()
