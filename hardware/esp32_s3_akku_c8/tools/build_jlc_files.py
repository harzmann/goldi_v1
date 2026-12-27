"""Complete JLC Economy mapping and five-board public-catalogue cost model."""
from pathlib import Path
import json,csv,collections,datetime
O=Path(__file__).resolve().parents[1];R=O/'release';d=json.loads((O/'design.json').read_text(encoding='utf-8'));cs=d['components'];cat=json.loads((O/'references/jlc/detail.json').read_text(encoding='utf-8'))
search=json.loads((O/'references/jlc/search.json').read_text(encoding='utf-8'))
exact={code:next(p for p in v['parts'] if p['componentCode']==code) for code,v in search.items() if 'checked_UTC' in v}
pref={code:p.get('preferredComponentFlag',False) for code,p in exact.items()}
N=5;groups=collections.defaultdict(list)
SMT_COUNT=sum(c['method']=='SMT' for c in cs)
for c in cs:
 if c['method']=='SMT':groups[c['jlc']].append(c)
def write(name,headers,rows):
 with (R/name).open('w',newline='',encoding='utf-8-sig') as f:w=csv.writer(f);w.writerow(headers);w.writerows(rows)
lines=[]
for code,parts in groups.items():
 p=cat[code];assert code in exact and p.get('checked_UTC'),('Refresh exact catalogue response',code)
 assert all(c['mpn']==p['componentModelEn'] for c in parts),(code,[c['mpn'] for c in parts],p['componentModelEn'])
 needed=len(parts)*N;purchase=max(needed+(p.get('lossNumber') or 0),p.get('leastNumber') or 1,p.get('minPurchaseNum') or 1)
 prices=[x for x in p['prices'] if x['startNumber']<=purchase];assert prices,code
 price=max(prices,key=lambda x:x['startNumber'])['productPrice'];assert price>0
 lines.append({'code':code,'refs':','.join(c['ref'] for c in parts),'MPN':p['componentModelEn'],'package':p['componentSpecificationEn'],'per_board':len(parts),'placed':needed,'purchase_estimate':purchase,'fixed_attrition':p.get('lossNumber',0),'minimum_assembly':p.get('leastNumber'),'minimum_purchase':p.get('minPurchaseNum'),'stock':min(p['stockCount'],exact[code]['stockCount']),'sufficient_stock':min(p['stockCount'],exact[code]['stockCount'])>=purchase,'unit_usd_at_purchase_tier':price,'line_usd':round(purchase*price,5),'library':p['componentLibraryType'],'preferred_extended':bool(pref.get(code,False)),'assemblyMode':p.get('assemblyMode'),'fixtureFlag':p.get('fixtureFlag'),'special_fee_usd_per_component':p.get('specialComponentFee') or 0,'source':'https://jlcpcb.com/partdetail/'+code})
assert all(x['sufficient_stock'] for x in lines),'Insufficient stock'
assert all(x['assemblyMode']=='smtWeld' for x in lines),'Unexpected non-SMT part'
assert all(not x['fixtureFlag'] for x in lines),'Special assembly fixture required'
write('JLCPCB_BOM_SMT.csv',['Comment','Designator','Footprint','LCSC Part #'],[[x['MPN'],x['refs'],cs0[0]['footprint'].split(':')[1],x['code']] for x in lines for cs0 in [groups[x['code']]]])
write('JLCPCB_Stock_and_Cost_5.csv',['LCSC','Designators','MPN','Package','Library','Preferred_Extended','Placed_5','Purchase_estimate','Stock','Unit_USD','Line_USD','Sufficient_stock','Source'],[[x[k] for k in ['code','refs','MPN','package','library','preferred_extended','placed','purchase_estimate','stock','unit_usd_at_purchase_tier','line_usd','sufficient_stock','source']] for x in lines])
if (R/'Standard_USB_CPL_SMT.csv').exists():
 with (R/'Standard_USB_CPL_SMT.csv').open(encoding='utf-8-sig',newline='') as f:pos=list(csv.DictReader(f))
 write('JLCPCB_CPL_SMT.csv',['Designator','Mid X','Mid Y','Layer','Rotation'],[[r['Designator'],r['Mid X (mm)'],r['Mid Y (mm)'],'top',r['Rotation (deg CCW)']] for r in pos])
 assert {r['Designator'] for r in pos}=={c['ref'] for c in cs if c['method']=='SMT'}
write('Manual_THT_BOM.csv',['Designator','MPN_or_specification','Footprint','Quantity'],[[c['ref'],c['mpn'],c['footprint'],1] for c in cs if c['method']=='THT'])
material=sum(x['line_usd'] for x in lines);extended=sum(x['library']!='base' for x in lines);preferred=sum(x['library']!='base' and x['preferred_extended'] for x in lines);paid_extended=extended-preferred
# Count physical solder lands from frozen geometry, including duplicate shell pads.
audit=R/'footprint_audit.json'
if audit.exists():
 fp=json.loads(audit.read_text())['footprints'];joints=sum(sum(bool(a['number']) for a in fp[c['footprint'].split(':')[1]]['pads']) for c in cs if c['method']=='SMT')
else:joints=None
smt=(joints or 300)*N*.0016
# Four leadless IC types; aggregate20 pieces vs four individually tiered groups of5.
fees={'setup':8.18,'stencil':1.53,'extended_feeders':paid_extended*3.07,'SMT_solder_joints':round(smt,4),'placement_confirmation':.45}
subtotal=material+sum(fees.values());pcb=[2,5];xray=[16.40,32.80]
model={'checked_UTC':min(cat[code]['checked_UTC'] for code in groups),'generated_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'catalogue_rechecked_for_C8':False,'quantity_boards':N,'currency':'USD','binding_quote':False,'order_placed':False,'all_SMT_positions_mapped':True,'SMT_positions':SMT_COUNT,'BOM_lines':len(lines),'Basic_lines':len(lines)-extended,'Extended_lines':extended,'Preferred_Extended_lines':preferred,'Paid_Extended_lines':paid_extended,'stock_reserved':False,'all_stock_sufficient_including_estimated_attrition':True,'material_usd':round(material,2),'material_includes_estimated_attrition_and_minimums':True,'attrition_rule':'max(placed + catalogue lossNumber, leastNumber, minPurchaseNum); large-order percentage rule not used for five boards','SMT_joints_per_board':joints,'fees_usd':fees,'known_model_subtotal_excluding_PCB_Xray_shipping_tax_USD':round(subtotal,2),'PCB_budget_USD':pcb,'PCB_budget_is_live_quote':False,'Xray_budget_USD':xray,'Xray_assumption':'BQ24074, TPS63802, MAX17048, RV3028:4x5=20 leadless ICs; rate0.82 aggregate or1.64 if tiered per type. Catalogue xrayFlag=false is not treated as guarantee of no inspection fee. Confirm in checkout.','budget_total_before_shipping_tax_manual_parts_USD':[round(subtotal+pcb[i]+xray[i],2) for i in [0,1]],'excluded':['Shipping','VAT/import taxes','Manual THT parts and labour','ESP module','OLED module','18650 cell','NTC and cables','microSD card','enclosure and hardware'],'price_source':'https://jlcpcb.com/help/article/pcb-assembly-price','lines':lines}
(R/'JLCPCB_Economy_5_Kosten.json').write_text(json.dumps(model,indent=2));(R/'parts_matching.json').write_text(json.dumps({'order_placed':False,'SMT_positions':SMT_COUNT,'SMT_unique_groups':len(lines),'groups_without_verified_LCSC_ID':0,'stock_sufficient':True,'checked_UTC':model['checked_UTC'],'parts':lines},indent=2))
print(json.dumps({k:v for k,v in model.items() if k!='lines'},indent=2))
