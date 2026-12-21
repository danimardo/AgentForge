"""Optional browser regression. Run python tests/panel_browser.py with Playwright and Edge."""
from pathlib import Path
import re
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True)
 p=b.new_page(viewport={'width':1280,'height':920},timezone_id='Europe/Madrid')
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.set_default_timeout(6000)
 added=[]
 def api(route):
  if route.request.url.endswith('/settings'):
   assert route.request.post_data_json=={'action':'monitor','path':'F:/Apps/Prueba'}
   added.append(1)
   return route.fulfill(status=204)
  points=[dict(at=1797762062+i*11,cpu=v,ram=40.5,own=0,mb=5,cargo=0,rust=0,io=0) for i,v in enumerate([10,30.5,99.9])]
  data=dict(latest=points[-1],series=points,projects={k:dict(tokens={},recent=[]) for k in ['Documentalia','Otro']+(['Prueba'] if added else [])},sampling=True,settings=dict(roots=[],candidates=[] if added else ['F:/Apps/Prueba','F:/Apps/Otro'],ignored=[],startup=False))
  route.fulfill(json=data)
 p.route('**/data/*',api)
 p.route('**/settings',api)
 page=Path(__file__).resolve().parents[1]/'audit/resources.html'
 p.route('http://127.0.0.1:18743/',lambda route:route.fulfill(path=page,content_type='text/html'))
 p.goto('http://127.0.0.1:18743/')
 chart=p.locator('canvas')
 chart.wait_for()
 tip=p.locator('#sample-tip')
 for width in [1280,390]:
  p.set_viewport_size({'width':width,'height':900})
  chart.scroll_into_view_if_needed()
  box=chart.bounding_box()
  for f,value,stamp in [(.001,'10 %','11:21:02'),(.5,'30,5 %','11:21:13'),(.999,'99,9 %','11:21:24')]:
   chart.click(position={'x':box['width']*f,'y':10})
   print(width,tip.inner_text())
   assert tip.is_visible() and value in tip.inner_text() and stamp in tip.inner_text()
   pos=tip.bounding_box()
   assert pos['x']>=0 and pos['x']+pos['width']<=width
  p.evaluate('update()')
  assert tip.is_visible() and '99,9 %' in tip.inner_text()
  chart.press('Home')
  assert '10 %' in tip.inner_text()
  chart.press('Escape')
  assert tip.is_hidden()
  p.locator('progress').last.click()
  assert 'RAM 40,5 %' in tip.inner_text()
 p.locator('#settings-toggle').click()
 p.locator('#filter-paths').fill('prueba')
 p.get_by_role('button',name=re.compile('Monitorizar .*Prueba')).click()
 p.get_by_role('tab',name=re.compile('Prueba')).click()
 assert p.locator('#settings-panel').is_hidden() and p.locator('#project-panel').is_visible()
 assert p.locator('#settings-toggle').get_attribute('aria-expanded')=='false'
 p.locator('#settings-toggle').click()
 p.get_by_role('tab',name=re.compile('Documentalia')).click()
 assert p.locator('#settings-panel').is_hidden()
 assert not errors,errors
 print('Navigation OK')
 b.close()
