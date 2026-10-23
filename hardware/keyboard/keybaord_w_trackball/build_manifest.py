#!/usr/bin/env python3
"""Record the exact U3 candidate; no device access."""
from pathlib import Path
import hashlib,json
here=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
files=['keyboard_reports.sv','keyboard_reports.lpf','tb_keyboard_reports.sv','mac_keyboard_trackball.sv','tb_mac_keyboard_trackball.sv','test_keyboard.cpp','build.sh','build_manifest.py']
record={'firmware':'keybaord_w_trackball','target_id':'012ba043','device':'LCMXO2-1200HC-4SG32I','image':'keybaord_w_trackball.bit','sha256':sha(here/'build/keybaord_w_trackball.bit'),'hardware_tested':False,'sources':{name:sha(here/name) for name in files}}
(here/'build/manifest.json').write_text(json.dumps(record,indent=2)+'\n')
