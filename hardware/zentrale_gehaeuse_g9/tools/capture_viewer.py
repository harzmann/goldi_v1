from pathlib import Path
import json,base64,hashlib
from playwright.sync_api import sync_playwright
O=Path(__file__).resolve().parents[1]
url=(O/'release/GOLDI_Zentrale_G9_Interaktiv.html').resolve().as_uri()
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,args=['--enable-webgl','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
 page=browser.new_page(viewport={'width':1200,'height':1000},device_scale_factor=1)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(url);page.wait_for_function("document.getElementById('goldi-g9-view').dataset.ready==='true'",timeout=60000)
 page.eval_on_selector('#g9-canvas',"e=>e.style.height='850px'")
 page.wait_for_timeout(300)
 def capture(name,state):
  page.evaluate('(s)=>window.goldiView.set(s)',state)
  page.wait_for_timeout(120)
  img=page.evaluate('window.goldiView.image()').split(',')[1]
  (O/'output'/name).write_bytes(base64.b64decode(img))
 capture('Zentrale_G9_Zusammenbau.png',{'explode':0,'cover':False,'angle':'iso'})
 capture('Zentrale_G9_Explosionsansicht.png',{'explode':100,'cover':False,'angle':'iso','az':-.67,'el':.37})
 anchors=[('Deckelschrauben',[107.5,104.5,199.5]),('Oberteil einteilig',[103.,60.,165.4]),('ESP32-S3',[23.,56.,63.4]),('OLED-Modul',[58.,49.,72.]),('18650-Akku',[93.5,55.,74.6]),('Trägerplatine C8',[97.,90.,27.6]),('Unterschale',[107.,55.,15.]),('Seitentaster / Hauptschalter',[-.2,73.5,31.6]),('SMD-LEDs links',[4.25,40.,28.4]),('GPIO-Federklemme KF141R',[64.56,96.38,34.])]
 projected=[dict(number=i+1,label=n,**page.evaluate('v=>window.goldiView.project(v)',v)) for i,(n,v) in enumerate(anchors)]
 (O/'output/explosion_anchors.json').write_text(json.dumps(projected,indent=2))
 capture('Zentrale_G9_Offen.png',{'explode':0,'cover':True,'angle':'iso'})
 capture('Zentrale_G9_Obere_Stirnseite.png',{'explode':0,'cover':False,'angle':'back'})
 capture('Zentrale_G9_Front.png',{'explode':0,'cover':False,'angle':'front'})
 capture('Zentrale_G9_LED_Seite.png',{'explode':0,'cover':False,'angle':'left'})
 capture('Zentrale_G9_Draufsicht.png',{'explode':0,'cover':False,'angle':'top'})
 capture('Zentrale_G9_Unterseite.png',{'explode':0,'cover':False,'angle':'bottom'})
 capture('Zentrale_G9_Unterschale_Innen.png',{'explode':0,'cover':True,'electronics':True,'angle':'iso','az':-.7,'el':1.1})
 page.uncheck('#g9-electronics');page.check('#g9-electronics');assert page.evaluate('window.goldiView.get().electronics')
 page.evaluate('window.goldiView.set({electronics:false,cover:false})')
 page.select_option('#g9-angle','bottom');assert page.evaluate('window.goldiView.get().angle')=='bottom'
 page.locator('#g9-explode').fill('65');page.locator('#g9-explode').dispatch_event('input')
 page.wait_for_timeout(150);assert page.locator('#g9-amount').inner_text()=='65 %'
 page.select_option('#g9-part',label='18650 Akku');assert '3000 mAh' in page.locator('#g9-detail').inner_text()
 assert hashlib.sha256((O/'output/Zentrale_G9_Zusammenbau.png').read_bytes()).digest()!=hashlib.sha256((O/'output/Zentrale_G9_Explosionsansicht.png').read_bytes()).digest()
 page.eval_on_selector('#g9-canvas',"e=>e.style.height=''")
 states=[]
 for width,theme in [(736,'light'),(360,'light'),(360,'dark'),(320,'light'),(320,'dark')]:
  page.set_viewport_size({'width':width,'height':1350});page.emulate_media(color_scheme=theme);page.evaluate("window.goldiView.set({explode:55,cover:false,angle:'iso'})");page.wait_for_timeout(200)
  assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),str(width)
  page.screenshot(path=str(O/'output'/f'Viewer_{width}_{theme}.png'),full_page=True)
  states.append({'width':width,'theme':theme,'horizontal_overflow':False,**page.evaluate('window.goldiView.get()')})
 assert not errors,errors
 (O/'viewer_validation.json').write_text(json.dumps({'offline_file_loaded':True,'page_errors':errors,'explosion_slider_checked':True,'part_selection_checked':True,'different_renderings_checked':True,'responsive_states':states},indent=2))
 browser.close()
print('3D captures and interaction checks passed')
