#!/usr/bin/env python3
"""Actual browser mouse/keyboard against a running RTL server; never changes RAM.
Needs Playwright, Chrome and Pillow. Start serve_rtl.py on a disposable card first.
Commands: shot/name, move/x/y, delta/dx/dy, down, up, click/x/y, key/key,
type/text, status, wait/seconds, quit. Native positions use observed guest cursor;
Mac acceleration is corrected by half-error feedback. Use screenshots to verify
application state before each menu action. This is an acceptance aid, not an
automated claim that arbitrary guest states passed. Actions/results are logged.
"""
import json,sys,time,urllib.request,io,base64
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
import argparse
parser=argparse.ArgumentParser(description='Interactive genuine RTL GUI acceptance; JSON commands on stdin.')
parser.add_argument('--url',default='http://127.0.0.1:8090');parser.add_argument('--output',type=Path,default=Path('/tmp/mac-rtl-acceptance'))
args=parser.parse_args();BASE=args.url.rstrip('/');OUT=args.output;OUT.mkdir(parents=True,exist_ok=True)
ROOT=Path(__file__).resolve().parents[1]
arrow=json.load(open(ROOT/'web-emulator/assets/mac-arrow.json'))
def get(path):return urllib.request.urlopen(BASE+path,timeout=10).read()
def status():return json.loads(get('/rtl/status'))
def frame():return Image.open(io.BytesIO(get('/rtl/frame.png'))).convert('L')
def cursor(im):
 data=im.tobytes(); points=[(x,y,0 if arrow['data'][y]&(1<<(15-x)) else 255) for y in range(16) for x in range(16) if arrow['mask'][y]&(1<<(15-x))]
 # Distinct black/white arrow pixels first, then every opaque pixel.
 points.sort(key=lambda p: (p[2],p[1]))
 matches=[]
 for y in range(327):
  for x in range(497):
   if all(data[(y+dy)*512+x+dx]==v for dx,dy,v in points):matches.append((x+1,y+1))
 return matches
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox']);page=b.new_page(viewport={'width':1100,'height':800});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(BASE+'/rtl.html');page.wait_for_function('running');print('READY',flush=True)
 def idle(limit=90):
  page.wait_for_timeout(3000)
  deadline=time.monotonic()+limit
  while time.monotonic()<deadline:
   s=status()
   if s.get('error'):raise RuntimeError(s['error'])
   if not s.get('inputBusy'):
    page.wait_for_timeout(2000)
    s=status()
    if not s.get('inputBusy'):return s
   page.wait_for_timeout(500)
  raise RuntimeError('Input queue did not drain')
 last_guest_position=None
 def move(x,y):
  global last_guest_position
  for attempt in range(24):
   observed=status().get('cursor')
   positions=[(observed['x'],observed['y'])] if observed else cursor(frame())
   if len(positions)==1:last_guest_position=positions[0]
   elif last_guest_position is None:raise RuntimeError('No visible cursor anchor: '+str(positions))
   cx,cy=last_guest_position;dx=x-cx;dy=y-cy
   if abs(dx)<=1 and abs(dy)<=1:return
   dx=round(dx/2);dy=round(dy/2);dx=max(-100,min(100,dx));dy=max(-70,min(70,dy));rect=page.locator('#canvas').bounding_box()
   def point(px,py):return rect['x']+px*rect['width']/512,rect['y']+py*rect['height']/342
   page.mouse.move(1099,799);page.mouse.move(*point(256,171));page.wait_for_timeout(60);page.mouse.move(*point(256+dx,171+dy));idle();last_guest_position=(cx+dx,cy+dy)
  raise RuntimeError('Cursor did not reach target')
 for line in sys.stdin:
  try:
   cmd=json.loads(line);action=cmd['action']
   with (OUT/'actions.jsonl').open('a') as log:log.write(json.dumps({'utc':time.time(),'command':cmd})+'\n')
   if action=='status':result=status()
   elif action=='shot':
    name=cmd.get('name','current');im=frame();im.save(OUT/(name+'.png'));page.screenshot(path=str(OUT/(name+'-browser.png')));result={'image':str(OUT/(name+'.png')),'cursor':cursor(im),'status':status(),'errors':errors}
   elif action=='move':move(cmd['x'],cmd['y']);result={'cursor':cursor(frame()),'status':status()}
   elif action=='click':move(cmd['x'],cmd['y']);page.mouse.down();idle();page.mouse.up();result=idle()
   elif action=='delta':
    rect=page.locator('#canvas').bounding_box();page.mouse.move(1099,799);page.mouse.move(rect['x']+256*rect['width']/512,rect['y']+171*rect['height']/342);page.wait_for_timeout(100);page.mouse.move(rect['x']+(256+cmd['dx'])*rect['width']/512,rect['y']+(171+cmd['dy'])*rect['height']/342);result=idle()
   elif action=='down':page.mouse.down();result=idle()
   elif action=='up':page.mouse.up();result=idle()
   elif action=='key':page.locator('#canvas').focus();page.keyboard.press(cmd['key'],delay=100);result=idle()
   elif action=='type':page.locator('#canvas').focus();page.keyboard.type(cmd['text'],delay=100);result=idle(120)
   elif action=='wait':page.wait_for_timeout(min(cmd.get('seconds',10),50)*1000);result=status()
   elif action=='quit':break
   else:raise ValueError(action)
   with (OUT/'actions.jsonl').open('a') as log:log.write(json.dumps({'utc':time.time(),'result':result})+'\n')
   print(json.dumps(result),flush=True)
  except Exception as error:print(json.dumps({'error':str(error)}),flush=True)
 b.close()
