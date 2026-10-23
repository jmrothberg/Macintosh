"""Mock transport integration only; does not claim RTL boot/application acceptance."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
inputs=[];media=[];state={'running':True,'busy':False,'inserted':[True,False],'disks':[{'index':0,'name':'Boot','drive':0},{'index':1,'name':'Game','drive':None}]}
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox']);page=b.new_page(viewport={'width':1100,'height':800});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  path=r.request.url.split('/rtl/')[-1]
  if path=='status':r.fulfill(json=state)
  elif path=='frame.png':r.fulfill(path=str(root/'web-emulator/evidence/screen-only-finder.png'),content_type='image/png')
  elif path=='input':inputs.append(r.request.post_data_json);r.fulfill(json={'accepted':True})
  elif path=='media':
   data=r.request.post_data_json;media.append(data)
   if data['action']=='insert':state['disks'][1]['drive']=1;state['inserted'][1]=True
   r.fulfill(json={'accepted':True})
  elif path.startswith('download?'):r.fulfill(body=(root/'disks/MacWrite-1.0-MacPaint-1.0.dsk').read_bytes(),content_type='application/octet-stream')
  else:r.abort()
 page.route('**/rtl/**',route);page.goto(__import__('os').environ.get('MAC_WEB_URL','http://127.0.0.1:8088').rstrip('/')+'/rtl.html');page.wait_for_function('running && workingDisks.length===2')
 # Mock frame fixture is a full screenshot; force visibility only for transport/menu unit checks.
 page.evaluate("document.getElementById('host-menus').hidden=false;buildDiskMenu()")
 page.evaluate("document.getElementById('library').value='rtl:1';document.getElementById('change').onclick()")
 page.wait_for_function('rtlBackend.driveOf(1)===1')
 canvas=page.locator('#canvas');canvas.click(position={'x':300,'y':240});page.keyboard.press('a');page.mouse.move(350,300);page.mouse.move(370,310);page.wait_for_timeout(300)
 assert any(v.get('type')=='key' and v['code']==0x1c and v['down']==1 for v in inputs),inputs
 assert any(v.get('type')=='mouse' for v in inputs)
 with page.expect_download() as download:page.evaluate("document.getElementById('save').onclick()")
 assert Path(download.value.path()).stat().st_size==409600
 assert media[0]=={'action':'insert','index':1,'drive':1},media
 state['core_menu']=True;page.wait_for_timeout(2200);assert page.locator('#host-menus').is_hidden();assert page.locator('#finder-logo').is_hidden()
 assert not errors,errors
 print('PASS RTL mock transport: shared startup, catalogue, insertion, keyboard/mouse, disk download; no page errors')
 b.close()
