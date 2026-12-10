"""Touch-style text entry, attached keys, save/download/cold-reopen in real MacPaint.
Uses current auto-boot and Downloads menus, with guest coordinates relative to canvas.
"""
import asyncio,hashlib,os
from pathlib import Path
from PIL import Image
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parent
ROM=Path(os.environ.get('MAC_ROM',ROOT.parents[1]/'roms/Macintosh-128K-28BA61CE.rom'))
DISK=Path(os.environ.get('MAC_DISK',ROOT.parents[1]/'disks/Write Paint.dsk'))
OUTPUT=Path(os.environ.get('MAC_TEST_OUTPUT','/tmp/mac-touch-test'));OUTPUT.mkdir(parents=True,exist_ok=True)
URL=os.environ.get('MAC_URL','http://127.0.0.1:8088')
async def main():
 original=hashlib.sha256(DISK.read_bytes()).hexdigest();errors=[]
 async with async_playwright() as p:
  async def boot(disk):
   browser=await p.chromium.launch(executable_path=os.environ.get('CHROME','/usr/bin/google-chrome'),headless=True,args=['--no-sandbox'])
   page=await browser.new_page(has_touch=True,viewport={'width':1024,'height':684});page.on('pageerror',lambda e:errors.append(str(e)))
   await page.route('**/local-default.rom',lambda r:r.fulfill(body=ROM.read_bytes(),content_type='application/octet-stream'))
   await page.route('**/local-library.json',lambda r:r.fulfill(json={'default':'acceptance','disks':[{'id':'acceptance','label':'Write/Paint acceptance','url':'acceptance.dsk'}]}))
   await page.route('**/acceptance.dsk',lambda r:r.fulfill(body=disk.read_bytes(),content_type='application/octet-stream'))
   await page.goto(URL);await page.wait_for_function('running && !document.querySelector("#host-menus").hidden',timeout=30000);await page.wait_for_timeout(2000)
   assert await page.locator("#touch-keyboard-input").evaluate("e=>document.activeElement!==e"), "Keyboard focused automatically"
   assert await page.locator("#mac-keyboard-keys").is_visible(), "On-screen keyboard must be visible by default"
   assert await page.locator("#mac-keyboard-toggle").get_attribute("aria-expanded") == "true"
   return browser,page
  async def point(page,x,y):
   box=await page.locator('#canvas').bounding_box();return(box['x']+x*box['width']/512,box['y']+y*box['height']/342)
  async def click(page,x,y):
   await page.mouse.move(*await point(page,x,y));await page.wait_for_timeout(150);await page.mouse.down();await page.wait_for_timeout(150);await page.mouse.up();await page.wait_for_timeout(200)
  async def file_menu(page,y):
   await page.mouse.move(*await point(page,53,9));await page.wait_for_timeout(150);await page.mouse.down();await page.wait_for_timeout(150);await page.mouse.move(*await point(page,60,y));await page.wait_for_timeout(150);await page.mouse.up();await page.wait_for_timeout(1500)
  async def open_item(page,x,y):await click(page,x,y);await file_menu(page,28)
  async def shot(page,name):await page.locator('#canvas').screenshot(path=str(OUTPUT/name))
  browser,page=await boot(DISK);await shot(page,'boot.png');await open_item(page,470,67);await shot(page,'disk.png');await open_item(page,109,110);await page.wait_for_timeout(1500);await shot(page,'macpaint.png')
  await page.mouse.move(*await point(page,261,135));await page.mouse.down();await page.mouse.move(*await point(page,371,205),steps=30);await page.mouse.up();await shot(page,'painting.png')
  await file_menu(page,75);await shot(page,'save-dialog.png');await page.locator('#downloads-toggle').click();await page.locator('#touch-keyboard-toggle').click()
  assert await page.locator('#touch-keyboard-input').evaluate('(e)=>document.activeElement===e')
  await page.keyboard.insert_text('Touch Test!?')
  await page.locator('#touch-keyboard-input').evaluate("e=>e.dispatchEvent(new InputEvent('beforeinput',{inputType:'deleteContentBackward',bubbles:true,cancelable:true}))")
  await page.keyboard.type('1')
  # Immediately Return: it must not overtake queued text or deletion.
  await page.keyboard.press('Enter',delay=150);await page.wait_for_timeout(1500);await shot(page,'saved.png')
  await file_menu(page,155);await page.wait_for_timeout(1000);await shot(page,'quit.png');await page.locator('#downloads-toggle').click()
  async with page.expect_download() as info:await page.locator('#save').click()
  saved_path=OUTPUT/'saved.dsk';await (await info.value).save_as(str(saved_path));saved=saved_path.read_bytes();assert len(saved)==409600 and b'Touch Test!1' in saved,'Saved document missing';assert hashlib.sha256(saved).hexdigest()!=original;assert hashlib.sha256(DISK.read_bytes()).hexdigest()==original,'Original disk changed';await browser.close()
  browser,page=await boot(saved_path);await open_item(page,470,67);await shot(page,'reopen-disk.png');await open_item(page,301,110);await page.wait_for_timeout(1800);await shot(page,'reopened.png')
  im=Image.open(OUTPUT/'reopened.png').convert('RGB');sx=im.width/512;sy=im.height/342
  dark=sum(max(im.getpixel((x,y)))<80 for x in range(round(261*sx),round(371*sx)) for y in range(round(135*sy),round(205*sy)))
  assert dark>400,f'Drawing did not survive reload ({dark} dark pixels)';assert not errors,errors
  await browser.close();print('PASS touch input, deletion, attached keyboard and  auto-boot, mouse drawing, keyboard filename, save, quit, download, cold-boot/reopen; original unchanged')
asyncio.run(main())
