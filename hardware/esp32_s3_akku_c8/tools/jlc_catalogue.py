"""Read-only public JLC component search and detail snapshots. No account data."""
from pathlib import Path
import requests,json,concurrent.futures,datetime,sys,time
O=Path(__file__).resolve().parents[1];R=O/'references/jlc';R.mkdir(exist_ok=True)
BASE='https://jlcpcb.com/api/overseas-pcb-order/v1/'
FIELDS=['componentCode','componentBrandEn','componentModelEn','componentSpecificationEn','describe','attributes','stockCount','overseasStockCount','prices','componentPrices','componentLibraryType','preferredComponentFlag','lossNumber','largeUsageLossRatio','leastNumber','minPurchaseNum','assemblyMode','assemblyModeBatch','assemblyProcess','xrayFlag','fixtureFlag','specialComponentFee','isBuyComponent','noBuyReason','leastPatchNumber','allowPostFlag','initialPrice','canPresaleNumber']
def clean(d):return {k:d.get(k) for k in FIELDS if k in d}
def search(term):
 for i in range(3):
  try:
   data=requests.post(BASE+'shoppingCart/smtGood/selectSmtComponentList/v2',json={'keyword':term,'currentPage':1,'pageSize':100},timeout=30).json()['data']['componentPageInfo'];return term,{'total':data['total'],'parts':[clean(d) for d in data.get('list') or []]}
  except Exception:
   if i==2:raise
   time.sleep(1)
def detail(code):
 for i in range(3):
  try:
   data=requests.get(BASE+'smtComponentShopCart/getComponentDetail',params={'componentCode':code},timeout=20).json()['data'];assert data['componentCode']==code;return code,clean(data)
  except Exception:
   if i==2:raise
   time.sleep(1)
if __name__=='__main__':
 mode=sys.argv[1];items=sys.argv[2:];f=search if mode=='search' else detail
 p=R/(mode+'.json');old=json.loads(p.read_text(encoding='utf-8')) if p.exists() and p.stat().st_size else {}
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
  futures=[ex.submit(f,item) for item in items]
  for future in concurrent.futures.as_completed(futures):
   key,v=future.result();old[key]=v;p.write_text(json.dumps(old,ensure_ascii=True,indent=2),encoding='utf-8')
   if mode=='search':print(key,[(x.get('componentCode'),x.get('componentModelEn'),x.get('stockCount'),x.get('componentLibraryType'),x.get('initialPrice')) for x in v['parts']][:15],flush=True)
   else:print(key,v['componentModelEn'],v.get('stockCount'),v.get('initialPrice'),v.get('componentLibraryType'),flush=True)
