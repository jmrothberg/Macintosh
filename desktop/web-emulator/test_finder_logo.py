import asyncio
from pathlib import Path
import os
from playwright.async_api import async_playwright
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox']);page=await b.new_page(viewport={'width':1200,'height':900});await page.goto(os.environ.get('MAC_WEB_URL','http://127.0.0.1:8088'));await page.locator('#host-menus').wait_for(state='visible');await page.wait_for_timeout(1500)
  box=await page.locator('#canvas').bounding_box()
  def pt(x,y):return(box['x']+x*box['width']/512,box['y']+y*box['height']/342)
  await page.mouse.move(*pt(24,10));await page.mouse.down();await page.wait_for_timeout(200);await page.mouse.move(*pt(70,31));await page.wait_for_timeout(200);await page.mouse.up();await page.wait_for_timeout(1200);await page.screenshot(path='/tmp/jmr-finder-logo-space.png')
  await page.locator('#finder-logo').wait_for(state='visible')
  await page.screenshot(path='/tmp/jmr-finder-logo.png')
  await page.mouse.click(*pt(250,130));await page.locator('#finder-logo').wait_for(state='hidden');await page.wait_for_timeout(300)
  assert await page.locator('#host-menus').is_visible()
  print('PASS actual About, logo visible between text, click-through dismiss, logo hidden in Finder')
  await b.close()
asyncio.run(main())
