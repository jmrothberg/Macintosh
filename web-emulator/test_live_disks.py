import asyncio,zipfile,os
# Run with Playwright installed and serve.py running; MAC_WEB_URL selects 512.html if desired.
from playwright.async_api import async_playwright
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox'])
  page=await b.new_page(viewport={'width':1200,'height':1000})
  page.on('pageerror',lambda e: print('ERROR',e))
  await page.goto(os.environ.get('MAC_WEB_URL','http://127.0.0.1:8088'))
  await page.wait_for_function('ready && document.querySelector("#library").options.length>1')
  await page.locator('#start').click();await page.wait_for_timeout(5000)
  assert not await page.locator('#start').is_visible()
  assert not await page.locator('#machine').is_visible()
  assert await page.locator('select:visible').count()==1
  opts=await page.locator('#library option').evaluate_all('(els)=>els.map(x=>({value:x.value,text:x.textContent}))')
  print(opts)
  game=next(o['value'] for o in opts if 'Orion' in o['text'] or 'games' in o['value'])
  await page.select_option('#library',game);await page.locator('#change').click();await page.wait_for_timeout(2000)
  await page.screenshot(path='/tmp/clean-ui-desktop.png',full_page=True)
  assert await page.locator('#change').inner_text()=='Already inserted'
  box=await page.locator('#canvas').bounding_box()
  def pt(x,y):return(box['x']+x*box['width']/512,box['y']+y*box['height']/342)
  await page.mouse.move(*pt(53,9));await page.mouse.down();await page.wait_for_timeout(200);await page.mouse.move(*pt(70,172));await page.wait_for_timeout(200);await page.mouse.up();await page.wait_for_timeout(2000)
  assert await page.locator('#change').inner_text()=='Reinsert'
  await page.locator('#change').click();await page.wait_for_timeout(1500)
  assert await page.locator('#change').inner_text()=='Already inserted'
  await page.locator('#custom-files summary').click()
  async with page.expect_download() as info:await page.locator('#saveall').click()
  await (await info.value).save_as('/tmp/clean-ui-disks.zip')
  with zipfile.ZipFile('/tmp/clean-ui-disks.zip') as z:assert len(z.namelist())==2 and z.testzip() is None
  await page.locator('#custom-files summary').click()
  await page.set_viewport_size({'width':390,'height':844});await page.screenshot(path='/tmp/clean-ui-narrow.png',full_page=True)
  assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  print('PASS unified picker, boot, two drives, guest eject, reinsert, ZIP, narrow no overflow')
  await b.close()
asyncio.run(main())
