"""Refresh selected components with dated, exact-code public catalogue responses."""
from pathlib import Path
import json,concurrent.futures,datetime
import jlc_catalogue as api
O=Path(__file__).resolve().parents[1];R=O/'references/jlc'
d=json.loads((O/'design.json').read_text(encoding='utf-8'))
codes=sorted({c['jlc'] for c in d['components'] if c.get('jlc') and (c['method']=='SMT' or c['ref'].startswith('SW'))})
details=json.loads((R/'detail.json').read_text());searches=json.loads((R/'search.json').read_text());checks={}
def get(code):
 k,p=api.detail(code);_,s=api.search(code)
 matches=[q for q in s['parts'] if q['componentCode']==code];assert len(matches)==1,(code,'no exact search match')
 now=datetime.datetime.now(datetime.timezone.utc).isoformat();s['checked_UTC']=now;p['checked_UTC']=now
 return code,p,s
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
 for code,p,s in ex.map(get,codes):
  details[code]=p;searches[code]=s;checks[code]={'checked_UTC':p['checked_UTC'],'stock':p['stockCount'],'MPN':p['componentModelEn']}
  (R/'detail.json').write_text(json.dumps(details,indent=2));(R/'search.json').write_text(json.dumps(searches,indent=2))
  print(code,p['componentModelEn'],p['stockCount'],flush=True)
(R/'refresh_manifest.json').write_text(json.dumps(checks,indent=2))
print('Refreshed',len(codes),'exact code pairs')
