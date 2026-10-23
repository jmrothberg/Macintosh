import asyncio,json
from pathlib import Path
from playwright.async_api import async_playwright
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox']);page=await b.new_page(viewport={'width':1024,'height':684});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  await page.goto('http://127.0.0.1:8088');seen=[]
  for i in range(22):
   await page.screenshot(path=f'/tmp/mac-auto-boot-{i:02}.png');seen.append(await page.locator('#host-menus').is_visible());await page.wait_for_timeout(100)
  await page.wait_for_function('running && !document.querySelector("#host-menus").hidden');assert not await page.locator('#start').is_visible();assert not await page.locator('#error-panel').is_visible()
  print('menus over boot frames',seen,'errors',errors,flush=True)
  await page.screenshot(path='/tmp/mac-only-finder.png')
  await page.locator('#disks-toggle').click();await page.locator('#disks-menu').get_by_text('Alice & Amazing',exact=False).click();await page.wait_for_timeout(1500)
  await page.screenshot(path='/tmp/mac-only-alice-insert.png')
  box=await page.locator('#canvas').bounding_box()
  def pt(x,y):return(box['x']+x*box['width']/512,box['y']+y*box['height']/342)
  async def click(x,y):
   await page.mouse.move(*pt(x,y));await page.wait_for_timeout(180);await page.mouse.down();await page.wait_for_timeout(180);await page.mouse.up();await page.wait_for_timeout(200)
  async def openapp(x,y):
   await click(x,y);await page.mouse.move(*pt(53,9));await page.wait_for_timeout(180);await page.mouse.down();await page.wait_for_timeout(180);await page.mouse.move(*pt(60,28));await page.wait_for_timeout(180);await page.mouse.up();await page.wait_for_timeout(1800)
  await openapp(470,135);await page.screenshot(path='/tmp/mac-only-alice-window.png')
  await openapp(70,175);await page.wait_for_timeout(500)
  assert not await page.locator('#host-menus').is_visible()
  await page.screenshot(path='/tmp/mac-only-alice-help.png')
  await page.keyboard.press('Space');await page.wait_for_timeout(500);await click(120,310);await page.wait_for_timeout(500)
  assert not await page.locator('#host-menus').is_visible();await page.screenshot(path='/tmp/mac-only-alice-game.png')
  await page.mouse.move(*pt(255,20));await page.wait_for_timeout(200);await page.mouse.down();await page.wait_for_timeout(300);await page.mouse.move(*pt(310,230));await page.wait_for_timeout(300);await page.mouse.up()
  await page.wait_for_function('!document.querySelector("#host-menus").hidden');await page.screenshot(path='/tmp/mac-only-return-finder.png')
  assert not errors,errors
  print('PASS auto real ROM boot, screen only, Finder menus visible, Alice menus hidden, Finder return menus restored')
  await b.close()
asyncio.run(main())
