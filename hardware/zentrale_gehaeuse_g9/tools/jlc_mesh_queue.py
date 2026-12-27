"""Anonymous quotation UI controlled through local JSON command files; no ordering."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,time
O=Path(__file__).resolve().parents[1]/'references/jlc3dp_mesh';Q=O/'queue';Q.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--enable-webgl','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=b.new_page(viewport={'width':1450,'height':1000})
 page.set_default_timeout(12000)
 page.goto('https://jlc3dp.com/3d-printing-quote',wait_until='domcontentloaded',timeout=60000);page.wait_for_timeout(4500)
 (Q/'ready.json').write_text(json.dumps({'ready':True}));print('Quotation browser ready',flush=True)
 stop=False
 while not stop:
  for f in sorted(Q.glob('cmd_*.json')):
   out=f.with_name(f.name.replace('cmd_','result_'))
   if out.exists():continue
   try:
    c=json.loads(f.read_text());a=c['action'];extra={}
    if a=='click':
     loc=page.locator(c['selector']) if 'selector' in c else page.get_by_text(c['text'],exact=c.get('exact',True));loc.nth(c.get('index',0)).click();page.wait_for_timeout(1500)
    elif a=='fill':loc=page.locator(c['selector']).nth(c.get('index',0));loc.fill(c['value']);loc.press('Tab');page.wait_for_timeout(1500)
    elif a=='upload':page.locator('input[type=file]').set_input_files(c['files']);page.wait_for_timeout(c.get('wait_ms',18000))
    elif a=='tabs':extra['tabs']=[{'index':i,'title':t.title(),'url_path':t.url.split('?')[0]} for i,t in enumerate(b.contexts[0].pages)]
    elif a=='tab':page=b.contexts[0].pages[c['index']];page.wait_for_timeout(3000)
    elif a=='dom':extra['html']=page.locator(c['selector']).nth(c.get('index',0)).evaluate('(e)=>e.outerHTML')
    elif a=='wait':page.wait_for_timeout(min(c.get('ms',2000),45000))
    elif a=='quit':stop=True
    name=c.get('name',f.stem);(O/(name+'.txt')).write_text(page.locator('body').inner_text(),encoding='utf-8');(O/(name+'.html')).write_text(page.content(),encoding='utf-8');page.screenshot(path=str(O/(name+'.png')),full_page=True)
    extra['inputs']=page.locator('input').evaluate_all('(xs)=>xs.map(e=>({type:e.type,value:e.value,placeholder:e.placeholder,cls:e.className}))')
    out.write_text(json.dumps({'ok':True,**extra},indent=2));print(f.name,'done',flush=True)
   except Exception as e:out.write_text(json.dumps({'ok':False,'error':str(e)},indent=2));print(f.name,'error',flush=True)
  time.sleep(.2)
 b.close()
