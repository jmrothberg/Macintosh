#!/usr/bin/env python3
"""Build the current keyboard/trackball U3 firmware. Never programs hardware."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':
 subprocess.run(['bash',str(ROOT/'hardware/keyboard/keybaord_w_trackball/build.sh')],cwd=ROOT,check=True)
 print('Built U3 locally. Package with the current Artix run using package_fpga.py.')
