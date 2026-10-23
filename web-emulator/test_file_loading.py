import asyncio
from playwright.async_api import async_playwright
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox']);page=await b.new_page()
  await page.route('**/local-default.rom',lambda r:r.fulfill(status=404,body=''))
  await page.goto('http://127.0.0.1:8088');await page.locator('#error-panel').wait_for(state='visible');assert not await page.locator('#host-menus').is_visible()
  async with page.expect_file_chooser() as info:await page.locator('#error-rom').click()
  await (await info.value).set_files('/home/jonathan/Macintosh/roms/Macintosh-128K-28BA61CE.rom')
  await page.wait_for_function('running && !document.querySelector("#host-menus").hidden')
  await page.locator('#disks-toggle').click()
  async with page.expect_file_chooser() as info:await page.locator('#disks-menu').get_by_text('Load disk file…',exact=True).click()
  await (await info.value).set_files('/home/jonathan/Macintosh/games/05-Missile-and-Orion.dsk')
  await page.wait_for_function('workingDisks.filter(d=>driveOf(d)>=0).length===2')
  assert not await page.locator('#error-panel').is_visible()
  print('PASS missing-ROM in-screen recovery and Disks Load disk file automatic live insertion')
  await b.close()
asyncio.run(main())
