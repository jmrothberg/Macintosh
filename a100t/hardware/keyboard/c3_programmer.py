#!/usr/bin/env python3
"""C3-only onboard FT2232H programmer. No ASIC programming path exists here."""
from pathlib import Path
import argparse,hashlib,re,shutil,subprocess,sys,threading,queue
ROOT=Path(__file__).resolve().parent
IMAGE=None # Set only by the checked current firmware selector.
EXPECTED_SHA256=None
EXPECTED_ID=0x012ba043
ANSI=re.compile(r'\x1b\[[0-9;]*[A-Za-z]')
def discover(sysfs=Path('/sys/bus/usb/devices')):
 devices=[]
 for path in sorted(sysfs.iterdir()):
  try:
   if (path/'idVendor').read_text().strip()=='0403' and (path/'idProduct').read_text().strip()=='6010':
    devices.append(f"{int((path/'busnum').read_text())}:{int((path/'devnum').read_text())}")
  except (FileNotFoundError,ValueError,NotADirectoryError):pass
 return devices

def validate_detection(output):
 plain=ANSI.sub('',output)
 # Exact single-chain ID required; no fallback to the first attached FPGA.
 # openFPGALoader prints 0x12ba043, dropping the leading zero of 0x012ba043. Match the value.
 ids=re.findall(r'(?im)^\s*idcode\s*[:=]?\s*(?:0x)?([0-9a-f]{1,8})\b',plain)
 if len(ids)!=1 or int(ids[0],16)!=EXPECTED_ID:
  raise RuntimeError('Expected one LCMXO2-1200HC (012ba043). Programming was stopped.\n'+plain)

def command(busdev):
 return ['openFPGALoader','-c','ft2232','--ftdi-channel','0','--status-pin','4','--freq','1000000','--busdev-num',busdev]

def program(log=print,detect_only=False):
 if not shutil.which('openFPGALoader'):raise RuntimeError('Install openFPGALoader; see README.md.')
 if hashlib.sha256(IMAGE.read_bytes()).hexdigest()!=EXPECTED_SHA256:raise RuntimeError('Keyboard image checksum does not match the reviewed image.')
 devices=discover()
 if len(devices)!=1:raise RuntimeError('Connect the C3 micro-USB cable and disconnect other FT2232 devices. Exactly one 0403:6010 device is required.')
 args=command(devices[0])
 def run(extra):
  result=subprocess.run(args+extra,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=180)
  log(ANSI.sub('',result.stdout))
  if result.returncode:raise RuntimeError('Programmer reported a failure. See the log above. For USB access errors, see README.md.')
  return result.stdout
 log('Checking the keyboard CPLD through the onboard USB bridge…')
 validate_detection(run(['--detect']))
 if detect_only:return
 # Recheck the physical USB address immediately before the write.
 if discover()!=devices:raise RuntimeError('USB connection changed. Reconnect and try again.')
 log('Writing keyboard configuration to nonvolatile CPLD flash…')
 run(['-f',str(IMAGE)])
 log('The programmer reported success. Turn board power off and on, then test the keyboard. This message does not establish that the keyboard or ASIC works.')
