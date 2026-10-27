#!/usr/bin/env python3
"""Show keys from the C3 keyboard UART. 115200 8N1, listen only.

Wire the adapter RX pin to JP1 pin 1 (KEYBOARD_TX) and adapter ground to a
board ground. Do not connect the adapter TX, 5 V, or 3.3 V pin. Board power
and the USB keyboard stay on the carrier. This is not the micro-USB console.
"""
import sys,time
import serial
from serial.tools import list_ports
BAUD=115200
NAMES={8:'Backspace',9:'Tab',13:'Enter',27:'Esc',127:'Delete',0x11:'Left',0x12:'Right',0x13:'Up',0x14:'Down'}
def ports():
 # ttyS* are motherboard UARTs, not the USB adapter.
 return [p for p in list_ports.comports() if p.device.startswith('/dev/ttyUSB') or p.device.startswith('/dev/ttyACM')]
def choose(arg):
 if arg:return arg
 found=ports()
 if len(found)==1:return found[0].device
 lines=' '.join('%s(%s)'%(p.device,p.description or p.manufacturer or '?') for p in found)
 raise SystemExit('Pass the adapter port. USB adapters: '+(lines or 'none'))
def show(byte):
 if byte in NAMES:return '<'+NAMES[byte]+'>'
 if 32<=byte<=126:return chr(byte)
 return '<%02X>'%byte
def main():
 port=choose(sys.argv[1] if len(sys.argv)>1 else None)
 link=serial.Serial(port,BAUD,timeout=0.2)
 print('Listening on %s at %d 8N1. JP1 pin 1 -> adapter RX, ground -> ground.'%(port,BAUD),flush=True)
 try:
  while True:
   data=link.read(64)
   if data:
    sys.stdout.write(''.join(show(b) for b in data))
    sys.stdout.flush()
   else:
    time.sleep(0.02)
 except KeyboardInterrupt:
  print()
 finally:
  link.close()
if __name__=='__main__':main()
