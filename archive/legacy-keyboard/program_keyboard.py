#!/usr/bin/env python3
"""Reuse the tested C3 programmer checks for BASIC or separately built Mac reports."""
from pathlib import Path
import argparse,hashlib,importlib.util,json
ROOT=Path(__file__).resolve().parents[2]
BASE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('c3_programmer',BASE/'c3-basic-reference/program_keyboard.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
def select_firmware(name):
 if name=='basic':return
 folder=ROOT/'build/keyboard-image';m=json.loads((folder/'manifest.json').read_text())
 if m['firmware']!='mac-reports' or m['target_id']!='012ba043' or m['image']!='keyboard_reports.bit':
  raise ValueError('Unexpected firmware manifest')
 source=BASE/'c3-mac-reports/keyboard_reports.sv'
 if hashlib.sha256(source.read_bytes()).hexdigest()!=m['source_sha256']:raise ValueError('Source changed: rebuild and retest before programming')
 p.IMAGE=folder/m['image'];p.EXPECTED_SHA256=m['sha256']
def main():
 ap=argparse.ArgumentParser(description='C3 U3 only. Keep computer card out; use carrier micro-USB data and USB-C power.')
 ap.add_argument('--firmware',choices=['basic','mac-reports'],required=True)
 group=ap.add_mutually_exclusive_group(required=True);group.add_argument('--detect-only',action='store_true');group.add_argument('--flash',action='store_true')
 a=ap.parse_args()
 try:
  select_firmware(a.firmware)
  print('Selected firmware:',a.firmware,'(Mac reports will not type BASIC characters)')
  p.program(detect_only=a.detect_only)
 except Exception as error:ap.exit(1,'STOPPED: '+str(error)+'\n')
if __name__=='__main__':main()
