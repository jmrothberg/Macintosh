import asyncio,os
from playwright.async_api import async_playwright
async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox'])
  for suffix in ['', '/512.html']:
   page=await browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   await page.goto(os.environ.get('MAC_WEB_URL','http://127.0.0.1:8088').rstrip('/')+suffix)
   await page.wait_for_function('startupHoldState==="holding"',timeout=15000)
   await page.wait_for_timeout(200)
   frame=await page.locator('#canvas').evaluate('(c)=>c.toDataURL()')
   await page.wait_for_timeout(2000)
   assert await page.evaluate('startupHoldState')=='holding'
   assert frame==await page.locator('#canvas').evaluate('(c)=>c.toDataURL()')
   assert not await page.locator('#host-menus').is_visible()
   await page.wait_for_function('startupHoldState==="finished"')
   elapsed=await page.evaluate('startupHoldEnded-startupHoldStarted');assert elapsed>=3950,elapsed
   await page.locator('#host-menus').wait_for(state='visible',timeout=30000)
   assert not errors,errors
   print(suffix or '128K','PASS real stable startup frame held',round(elapsed),'ms then Finder')
   await page.close()
  await browser.close()
asyncio.run(main())
