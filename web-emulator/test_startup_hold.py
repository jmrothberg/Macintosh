"""Check both genuine startup pauses; requires installed ROM/default disk."""
import asyncio,json,os
from pathlib import Path
from playwright.async_api import async_playwright
async def main():
 results=[]
 output=Path(os.environ.get('MAC_TEST_OUTPUT','/tmp/mac-startup-hold'));output.mkdir(parents=True,exist_ok=True)
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path=os.environ.get('CHROME','/usr/bin/google-chrome'),headless=True,args=['--no-sandbox'])
  for model,suffix in [('128K','/?ram=128'),('512K','/')]:
   page=await browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   await page.goto(os.environ.get('MAC_WEB_URL','http://127.0.0.1:8088').rstrip('/')+suffix)
   for screen in ['happy-mac','welcome']:
    await page.wait_for_function('(id)=>startupHolds.find(s=>s.id===id).state==="holding"',arg=screen,timeout=15000)
    await page.wait_for_timeout(150)
    frame=await page.locator('#canvas').evaluate('(c)=>c.toDataURL()')
    await page.locator('#canvas').screenshot(path=str(output/f'{model}-{screen}.png'))
    await page.wait_for_timeout(1800)
    assert await page.evaluate('(id)=>startupHolds.find(s=>s.id===id).state',screen)=='holding'
    assert frame==await page.locator('#canvas').evaluate('(c)=>c.toDataURL()')
    assert not await page.locator('#host-menus').is_visible()
    await page.wait_for_function('(id)=>startupHolds.find(s=>s.id===id).state==="finished"',arg=screen)
    result=await page.evaluate('(id)=>{const s=startupHolds.find(s=>s.id===id);return {screen:s.id,started_ms:s.started,ended_ms:s.ended,hold_ms:s.ended-s.started}}',screen)
    assert result['hold_ms']>=3950,result
    results.append({'model':model,**result});print(model,screen,'PASS stable real frame',round(result['hold_ms']),'ms',flush=True)
   await page.wait_for_function('startupHoldState==="finished"')
   await page.locator('#host-menus').wait_for(state='visible',timeout=30000)
   assert not errors,errors
   await page.close()
  await browser.close()
 (output/'results.json').write_text(json.dumps(results,indent=2)+'\n')
 print('PASS both startup screens, both models, automatic resume to Finder')
asyncio.run(main())
