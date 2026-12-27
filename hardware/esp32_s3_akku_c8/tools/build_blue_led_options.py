"""Prepare a reviewable fallback while the requested Basic blue LED is unavailable."""
from pathlib import Path
import json,datetime
O=Path(__file__).resolve().parents[1];R=O/'references/blue_led_candidates';cat=json.loads((O/'references/jlc/detail.json').read_text());m=json.loads((O/'release/JLCPCB_Economy_5_Kosten.json').read_text())
old=next(p for p in m['lines'] if p['code']=='C2293');rows=[]
for code in ['C965817','C84259']:
 p=cat[code];q=max(5+(p.get('lossNumber') or 0),p.get('leastNumber') or 1,p.get('minPurchaseNum') or 1)
 price=max((v for v in p['prices'] if v['startNumber']<=q),key=lambda v:v['startNumber'])['productPrice'];amount=q*price;delta=amount-old['line_usd']
 subtotal=sum(v['line_usd'] for v in m['lines'])+sum(m['fees_usd'].values())+delta
 rows.append({'code':code,'MPN':p['componentModelEn'],'classification':'Extended, not Basic or Preferred','stock':p['stockCount'],'unit_USD':price,'purchase_quantity_model':q,'material_line_USD':round(amount,5),'feeder_USD':3.07,'change_to_order_USD':round(delta,5),'board_budget_5_USD':[round(subtotal+m['PCB_budget_USD'][i]+m['Xray_budget_USD'][i],2) for i in [0,1]],'datasheet_exact_MPN':True,'existing_0805_cathode1_anode2_pattern_compatible':True,'body_height_mm':.8 if code=='C965817' else 1.1})
out={'checked_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'requested_Basic_0805_blue_found':False,'production_BOM_changed':False,'production_fabrication_files_changed':False,'approval_required_for_criterion_change':'Requested Basic; available alternatives are Extended. No replacement selected yet.','options':rows}
(R/'comparison.json').write_text(json.dumps(out,indent=2))
md='# Blaue 0805-LED: geprüfte Alternativen\n\nStand '+out['checked_UTC'][:10]+'. Ein blauer Basic-Typ wurde im aktuellen JLC-Katalog nicht gefunden. Die Basic-Abfrage 0805 enthält vier LED-Typen: Rot C84256, Grün C2297, Gelb C2296 und Weiß C34499.\n\n'
md+='| Kandidat | Bestand | Kategorie | Datenblatt | Modellbudget für 5 Platinen |\n|---|---:|---|---|---|\n'+'\n'.join(f"| {p['MPN']} / {p['code']} | {p['stock']} | Extended | exakter Typname, Kathode1/Anode2, 0805 | {p['board_budget_5_USD'][0]:.2f}–{p['board_budget_5_USD'][1]:.2f} USD |" for p in rows)+'\n\n'
md+='Bevorzugte Alternative: XINGLIGHT XL-2012UBC (C965817). Das Datenblatt nennt exakt diesen Typ; Seite7 zeigt 2,0 ×1,25 mm und Höhe0,8 mm, Kathode1 und Anode2. Das vorhandene 0805-Landpattern mit 0,9-mm-Innenspalt und Pads0,975×1,4 mm ist kompatibel. Der Hersteller empfiehlt kleinere Lands mit1,0-mm-Innenspalt; die vorhandenen Standardlands werden beibehalten. 330-Ohm-Vorwiderstand kann bleiben; Leuchtstärke am Prototyp prüfen.\n\n'
md+='Die Alternative bleibt Extended: Die3,07USD Rüstkosten entfallen nicht. Das Modell spart durch C965817 nur etwa0,10USD beim gesamten Fünferauftrag. Die Zahlen halten alle übrigen Positionen und Gebühren des bisherigen Angebotsmodells konstant und sind kein verbindliches Angebot; Versand, Steuern, Handbestückungsteile und Steckmodule sind ausgeschlossen.\n\n'
md+='Stückliste und Fertigungsdaten wurden noch nicht auf einen Extended-Ersatz umgestellt. Dafür ist eine Entscheidung zur Abweichung vom ausdrücklich gewünschten Basic-Kriterium erforderlich.\n'
(R/'Vergleich.md').write_text(md,encoding='utf-8');print(json.dumps(out,indent=2))
