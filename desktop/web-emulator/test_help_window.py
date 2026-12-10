import asyncio,io,os
from pathlib import Path
from PIL import Image,ImageChops
from playwright.async_api import async_playwright
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox']);page=await b.new_page(viewport={'width':1200,'height':950});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  await page.goto(os.environ.get('MAC_WEB_URL','http://127.0.0.1:8088'));await page.locator('#host-menus').wait_for(state='visible');await page.mouse.move(10,10);await page.wait_for_timeout(1200)
  im=Image.open(io.BytesIO(await page.locator('.screen').screenshot())).convert('RGB');w,h=im.size;k=w//512
  for y in [0,h-8*k]:
   left=im.crop((0,y,8*k,y+8*k));right=im.crop((w-8*k,y,w,y+8*k)).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
   assert ImageChops.difference(left,right).getbbox() is None,'Corners differ'
  await page.screenshot(path='/tmp/mac-matched-corners.png')
  for selector in ['#disks-toggle','#downloads-toggle']:
   await page.locator(selector).hover();assert await page.locator(selector).evaluate('(e)=>getComputedStyle(e).cursor')=='none'
  await page.locator('#host-cursor').wait_for(state='visible');await page.screenshot(path='/tmp/mac-menu-rom-cursor.png')
  await page.mouse.move(5,5);assert not await page.locator('#host-cursor').is_visible()
  await page.locator('#downloads-toggle').click();await page.locator('#instructions').click();await page.locator('#help-window').wait_for(state='visible');assert len(page.context.pages)==1
  await page.locator('.help-title').hover();await page.wait_for_timeout(150)
  before=await page.locator('#canvas').evaluate('(c)=>c.toDataURL()')
  for i in range(5):
   assert await page.locator('#help-position').inner_text()==f'{i+1} of 5'
   assert await page.locator('#help-page').evaluate('(e)=>e.scrollHeight<=e.clientHeight'),f'Page {i+1} overflows'
   await page.screenshot(path=f'/tmp/mac-help-page-{i+1}.png')
   if i<4:await page.locator('#help-next').click()
  for label,source in [('Full GPL license','LICENSE'),('Full third-party notices','THIRD_PARTY.md')]:
   link=page.get_by_role('link',name=label,exact=True);await link.hover();assert await link.evaluate('(e)=>getComputedStyle(e).cursor')=='none'
   async with page.expect_download() as info:await link.click()
   download=await info.value;path=await download.path();assert Path(path).read_bytes()==(Path(__file__).parent/source).read_bytes()
   assert len(page.context.pages)==1
  await page.locator('#help-prev').click();assert 'Personalized wording' not in await page.locator('#help-page').inner_text();assert '4 of 5'==await page.locator('#help-position').inner_text()
  await page.locator('.help-title').hover();await page.wait_for_timeout(150)
  assert before==await page.locator('#canvas').evaluate('(c)=>c.toDataURL()'),'Help input reached guest'
  await page.keyboard.press('Escape');assert not await page.locator('#help-window').is_visible();assert not errors,errors
  print('PASS symmetric corners, five readable pages, previous/next/Escape, no new tab, guest input isolation, arrow cursors and exact notice downloads')
  await b.close()
asyncio.run(main())
