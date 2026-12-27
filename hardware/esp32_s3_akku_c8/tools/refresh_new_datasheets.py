"""Read public JLC-linked documents for the seven new component codes."""
from pathlib import Path
import requests,json,hashlib,time,concurrent.futures,datetime,sys
import pymupdf as fitz
O=Path(__file__).resolve().parents[1];R=O/'references/recheck_2026-12-25';R.mkdir(exist_ok=True)
def get(code):
 for attempt in range(3):
  try:
   d=requests.get('https://jlcpcb.com/api/overseas-pcb-order/v1/smtComponentShopCart/getComponentDetail',params={'componentCode':code},timeout=30).json()['data'];break
  except (ValueError,requests.RequestException):
   if attempt==2:raise
   time.sleep(1)
 for key in ['dataManualFileAccessIdUrl','dataManualUrl','dataManualOfficialLink']:
  url=d.get(key)
  if not url:continue
  try:
   response=requests.get(url,timeout=35)
   if not response.ok or not response.content.startswith(b'%PDF'):continue
   path=R/(code+'.pdf');path.write_bytes(response.content);doc=fitz.open(path)
   text='\n'.join(p.get_text() for p in doc);(R/(code+'.txt')).write_text(text,encoding='utf-8')
   for i in range(min(2,len(doc))):doc[i].get_pixmap(matrix=fitz.Matrix(1.3,1.3)).save(R/(code+f'_{i}.png'))
   return {'code':code,'catalogue_MPN':d['componentModelEn'],'checked_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source':'https://jlcpcb.com/partdetail/'+d['urlSuffix'],'document_source_field':key,'file':path.name,'sha256':hashlib.sha256(response.content).hexdigest(),'pages':len(doc),'title_excerpt':text[:170]}
  except requests.RequestException:pass
 raise RuntimeError('No downloadable PDF: '+code)
if __name__=='__main__':
 codes=sys.argv[1:] or ['C2845278','C2848954','C84256','C2297','C2296','C34499','C2293']
 if sys.argv[1:]:R=O/'references/blue_led_candidates';R.mkdir(exist_ok=True)
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:rows=list(ex.map(get,codes))
 (R/'sources.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows,indent=2))
