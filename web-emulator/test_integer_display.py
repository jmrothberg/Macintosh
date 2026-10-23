import asyncio,base64,io,json,os
from pathlib import Path
from PIL import Image,ImageChops
from playwright.async_api import async_playwright
async def main():
 results=[]
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox'])
  for dpr,w,h in [(1,1200,950),(1.25,1200,950),(1.5,1200,950),(2,900,700),(1,390,844)]:
   context=await browser.new_context(viewport={'width':w,'height':h},device_scale_factor=dpr);page=await context.new_page();await page.goto(os.environ.get('MAC_WEB_URL','http://127.0.0.1:8088'));await page.wait_for_function('running && !document.querySelector("#host-menus").hidden');await page.wait_for_timeout(300)
   assert await page.title()=="JMR's Macintosh in your Browser"
   metrics=await page.locator('.screen').evaluate('(e)=>({scale:+e.dataset.physicalScale,x:e.getBoundingClientRect().x,y:e.getBoundingClientRect().y,w:e.getBoundingClientRect().width,h:e.getBoundingClientRect().height})')
   native=Image.open(io.BytesIO(base64.b64decode((await page.locator('canvas').evaluate('(c)=>c.toDataURL()')).split(',')[1]))).convert('RGB')
   shot=Image.open(io.BytesIO(await page.screenshot())).convert('RGB');k=metrics['scale'];x=round(metrics['x']*dpr);y=round(metrics['y']*dpr)
   box=(100,100,180,180);expected=native.crop(box).resize((80*k,80*k),Image.Resampling.NEAREST);actual=shot.crop((x+100*k,y+100*k,x+180*k,y+180*k));diff=ImageChops.difference(expected,actual)
   
   if diff.getbbox():
    expected.save('/tmp/dither-expected.png');actual.save('/tmp/dither-actual.png');print('COLORS',actual.getcolors(10000),flush=True)
   assert diff.getbbox() is None,(dpr,metrics,diff.getbbox())
   results.append({'dpr':dpr,'viewport':[w,h],**metrics,'dither_exact':True})
   if dpr==1 and w==1200:
    await page.screenshot(path='/tmp/integer-mac-desktop.png');await page.locator('#downloads-toggle').click();await page.screenshot(path='/tmp/integer-mac-downloads.png')
    async with context.expect_page() as info:await page.locator('#instructions').click()
    new=await info.value;await new.wait_for_load_state();assert new.url.endswith('/README.md');await new.close()
    await page.set_viewport_size({'width':1600,'height':1100});await page.wait_for_timeout(100);assert await page.locator('.screen').get_attribute('data-physical-scale')=='3'
   await context.close()
  await browser.close()
 Path('/tmp/integer-display-results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results));print('PASS exact physical-pixel dither at DPR1/1.25/1.5/2, small viewport, resize and Instructions/credits new tab')
asyncio.run(main())
