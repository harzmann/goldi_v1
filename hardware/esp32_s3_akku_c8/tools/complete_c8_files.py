"""Add the selected J8 THT part to the existing SMT BOM/CPL and frozen cost model."""
from pathlib import Path
import json,csv
O=Path(__file__).resolve().parents[1];R=O/'release';d=json.loads((O/'design.json').read_text());j=next(c for c in d['components'] if c['ref']=='J8');assert j['jlc']=='C475133'
def read(name):
 with (R/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.reader(f))
def write(path,rows):
 with path.open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
bom=read('JLCPCB_BOM_SMT.csv');bom.append([j['mpn'],'J8','KF141R_12',j['jlc']]);write(R/'JLCPCB_BOM.csv',bom)
cpl=read('JLCPCB_CPL_SMT.csv');cpl.append(['J8',f"{j['x']+15.56:.4f}",f"{90-j['y']-3.78:.4f}",'top','0']);write(R/'JLCPCB_CPL.csv',cpl)
manual=read('Manual_THT_BOM.csv');manual=[manual[0]]+[x for x in manual[1:] if x[0]!='J8'];write(R/'Manual_THT_BOM.csv',manual);assert len(manual)==13 and len(cpl)==93
write(O/'BOM.csv',[['Designator','Value','MPN','Footprint','Assembly','LCSC']]+[[c['ref'],c['value'],c['mpn'],c['footprint'],'JLC THT' if c['ref']=='J8' else c['method'],c.get('jlc','')] for c in d['components']])
m=json.loads((R/'JLCPCB_Economy_5_Kosten.json').read_text());base=m.get('SMT_base_budget_USD',m['budget_total_before_shipping_tax_manual_parts_USD']);m['SMT_base_budget_USD']=base
m['J8_THT']={'part':'C475133','quantity':5,'stock':100,'unit_USD':1.0411,'material_USD':5.2055,'joints':60,'solder_labor_USD':4.564,'additional_type_fee_budget_USD':[0,3.07],'binding_quote':False,'fixtureFlag_catalogue':False,'source':'https://jlcpcb.com/partdetail/Cixi_KefaElec-KF141R_2_5412P/C475133'}
m['budget_total_before_shipping_tax_manual_parts_USD']=[round(base[0]+5.2055+4.564,2),round(base[1]+5.2055+4.564+3.07,2)];m['JLC_assembled_positions']=92;m['manual_THT_positions']=12
(R/'JLCPCB_Economy_5_Kosten.json').write_text(json.dumps(m,indent=2));print('JLC combined placements92; manual positions12; five-board budget',m['budget_total_before_shipping_tax_manual_parts_USD'])
