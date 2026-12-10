import asyncio,zipfile,os
from playwright.async_api import async_playwright
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox']);page=await b.new_page(viewport={'width':1200,'height':950});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  await page.goto(os.environ.get('MAC_WEB_URL','http://127.0.0.1:8088'));await page.wait_for_function('ready && document.querySelector("#library").options.length>1');await page.screenshot(path='/tmp/menus-beforeboot.png')
  await page.wait_for_function('running && !document.querySelector("#host-menus").hidden');await page.wait_for_timeout(500)
  await page.locator('#disks-toggle').click();await page.locator('#disks-menu').wait_for(state='visible');await page.screenshot(path='/tmp/menus-disks.png')
  buttons=page.locator('#disks-menu button');texts=await buttons.all_text_contents();print(texts)
  game=next(t for t in texts if 'Missile' in t and 'Orion' in t)
  await buttons.filter(has_text=game.strip()).click();await page.wait_for_timeout(2000)
  assert await page.evaluate('workingDisks.filter(d=>driveOf(d)>=0).length')==2
  box=await page.locator('#canvas').bounding_box()
  def pt(x,y):return(box['x']+x*box['width']/512,box['y']+y*box['height']/342)
  await page.mouse.move(*pt(53,9));await page.mouse.down();await page.wait_for_timeout(200);await page.mouse.move(*pt(70,172));await page.wait_for_timeout(200);await page.mouse.up();await page.wait_for_timeout(1500)
  assert await page.evaluate('workingDisks.filter(d=>driveOf(d)>=0).length')==1
  await page.locator('#disks-toggle').click();await page.locator('#disks-menu button').filter(has_text='Orion').click();await page.wait_for_timeout(1200)
  assert await page.evaluate('workingDisks.filter(d=>driveOf(d)>=0).length')==2
  await page.locator('#downloads-toggle').click();await page.screenshot(path='/tmp/menus-downloads.png')
  async with page.expect_download() as info:await page.locator('#saveall').click()
  await (await info.value).save_as('/tmp/menus-all.zip')
  with zipfile.ZipFile('/tmp/menus-all.zip') as z:assert len(z.namelist())==2 and z.testzip() is None
  before_keys=await page.locator('#canvas').evaluate('(c)=>c.toDataURL()');await page.locator('#disks-toggle').focus();await page.keyboard.press('ArrowDown');await page.locator('#disks-menu').wait_for(state='visible');assert await page.locator('#disks-menu').is_visible();await page.keyboard.press('Escape');assert not await page.locator('#disks-menu').is_visible();assert before_keys==await page.locator('#canvas').evaluate('(c)=>c.toDataURL()'), 'Host menu keys changed guest framebuffer'
  await page.locator('#disks-toggle').click();await page.locator('#disks-menu').wait_for(state='visible');await page.mouse.click(10,920);assert not await page.locator('#disks-menu').is_visible()
  async def added(route):
   response=await route.fetch();catalog=await response.json();catalog['disks'].append({'url':'/test-added.dsk','label':'Newly added test disk'});await route.fulfill(json=catalog)
  await page.route('**/local-library.json',added)
  await page.locator('#disks-toggle').click();await page.locator('#disks-menu').get_by_text('Newly added test disk').wait_for();await page.keyboard.press('Escape');await page.unroute('**/local-library.json',added);await page.locator('#library option[value="/test-added.dsk"]').evaluate('(el)=>el.remove()')
  await page.screenshot(path='/tmp/menus-desktop.png');await page.set_viewport_size({'width':390,'height':844});await page.locator('#disks-toggle').click();await page.locator('#disks-menu').wait_for(state='visible');await page.screenshot(path='/tmp/menus-narrow.png',full_page=True)
  assert await page.evaluate('Math.abs(document.querySelector("canvas").getBoundingClientRect().width*devicePixelRatio/512-Math.round(document.querySelector("canvas").getBoundingClientRect().width*devicePixelRatio/512))<0.001');assert not errors,errors
  print('PASS menus, second drive insert/eject/reinsert, ZIP, keyboard Escape/arrows, outside close, no page errors and integer pixels at narrow widths')
  await b.close()
asyncio.run(main())
