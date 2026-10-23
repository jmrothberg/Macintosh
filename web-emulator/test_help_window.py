import asyncio,io,os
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
  await page.locator('#downloads-toggle').click();await page.locator('#instructions').click();await page.locator('#help-window').wait_for(state='visible');assert len(page.context.pages)==1
  before=await page.locator('#canvas').evaluate('(c)=>c.toDataURL()')
  for i in range(5):
   assert await page.locator('#help-position').inner_text()==f'{i+1} of 5'
   assert await page.locator('#help-page').evaluate('(e)=>e.scrollHeight<=e.clientHeight'),f'Page {i+1} overflows'
   await page.screenshot(path=f'/tmp/mac-help-page-{i+1}.png')
   if i<4:await page.locator('#help-next').click()
  await page.locator('#help-prev').click();assert '4 of 5'==await page.locator('#help-position').inner_text()
  assert before==await page.locator('#canvas').evaluate('(c)=>c.toDataURL()'),'Help input reached guest'
  await page.keyboard.press('Escape');assert not await page.locator('#help-window').is_visible();assert not errors,errors
  print('PASS symmetric corners, five readable pages, previous/next/Escape, no new tab, guest input isolation')
  await b.close()
asyncio.run(main())
