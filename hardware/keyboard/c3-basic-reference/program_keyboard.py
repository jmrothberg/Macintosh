#!/usr/bin/env python3
"""C3-only onboard FT2232H programmer. No ASIC programming path exists here."""
from pathlib import Path
import argparse,hashlib,re,shutil,subprocess,sys,threading,queue
ROOT=Path(__file__).resolve().parent
IMAGE=ROOT/'usb_keyboard'/'keyboard_bridge.bit'
EXPECTED_SHA256='0ba8623d4808f1a20703581c207cdb18aa74f0dfc50362b8f1cb2a101a345c12'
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

def gui():
 import tkinter as tk
 from tkinter import ttk,scrolledtext
 window=tk.Tk();window.title('JMR C3 — Program keyboard');window.geometry('780x510')
 ttk.Label(window,text='Leave the ASIC card out. Connect USB-C power, switch ON,\nand connect a data cable to CONSOLE + PROGRAM (micro-USB).',padding=14).pack(anchor='w')
 output=scrolledtext.ScrolledText(window,wrap='word',height=20);output.pack(fill='both',expand=True,padx=14,pady=8)
 events=queue.Queue();busy=False
 def worker():
  try:program(lambda s:events.put(s))
  except Exception as error:events.put('STOPPED: '+str(error))
  finally:events.put(None)
 def start():
  nonlocal busy
  if busy:return
  busy=True;button.configure(state='disabled');output.delete('1.0','end');threading.Thread(target=worker,daemon=True).start()
 button=ttk.Button(window,text='Program keyboard bridge',command=start);button.pack(pady=12)
 def poll():
  nonlocal busy
  while not events.empty():
   s=events.get()
   if s is None:busy=False;button.configure(state='normal')
   else:output.insert('end',s+'\n');output.see('end')
  window.after(100,poll)
 def close():
  if not busy:window.destroy()
 window.protocol('WM_DELETE_WINDOW',close);poll();window.mainloop()
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--cli',action='store_true');ap.add_argument('--detect-only',action='store_true');args=ap.parse_args()
 if args.cli or args.detect_only:
  try:program(detect_only=args.detect_only)
  except Exception as e:print('STOPPED:',e,file=sys.stderr);sys.exit(1)
 else:gui()
