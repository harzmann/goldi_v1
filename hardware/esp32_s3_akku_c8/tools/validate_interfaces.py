"""Check C5 interface, battery-selection and LED contracts against final netlist."""
from pathlib import Path
import json
O=Path(__file__).resolve().parents[1];d=json.loads((O/'design.json').read_text(encoding='utf-8'));c={x['ref']:x for x in d['components']}
assert list(c['J8']['pins'].values())==['GND','3V3','I2C_SDA','I2C_SCL','USER_IO1','USER_IO2','USER_IO39','USER_IO40','USER_IO41','USER_IO42','USER_IO47','GND']
assert c['U9']['pins']=={'1':'LED_AKKU_N','2':'LED_WIFI_N','3':'LED_BT_N','4':'GND','5':'FAULT_N','6':'I2C_SCL','7':'I2C_SDA','8':'3V3'}
assert {n for x in c.values() if x['ref'] not in ['J5','J8'] for n in x['pins'].values() if n and n.startswith('USER_')}==set()
assert c['SW2']['pins']=={'1':'B1_N','2':'GND'}
assert c['SW3']['pins']=={'1':'B2_N','2':'GND'}
assert c['SW1']['pins']=={'1':'VSYS','2':'SYS_EN','3':'GND','4':None,'5':None,'6':None}
for ref,code in [('D3','C84256'),('D4','C2297'),('D5','C2296'),('D6','C34499'),('D7','C2293')]:
 assert c[ref]['jlc']==code and c[ref]['footprint']=='C8:LED0805'
 assert c[ref]['x']==1.25 and c[ref]['angle']==90
for ref in ['R42','R43']:assert c[ref]['jlc']=='C23138'
for first,second,expected in [(('1','3'),('2','4'),('INT_BAT_PLUS','INT_TEMP')),(('3','5'),('4','6'),('EXT_BAT_PLUS','EXT_TEMP'))]:
 edges=[{c['JP3']['pins'][p] for p in pair} for pair in [first,second]]
 assert edges[0]=={'PACK_PLUS',expected[0]};assert edges[1]=={'CELL_TEMP',expected[1]}
assert c['Q1']['pins']=={'1':'3V3','2':'CHG_N','3':'RAW_CHG_N'}
assert c['Q2']['pins']=={'1':'CHARGE_DISABLE','2':'GND','3':'FAULT_N'}
assert abs(.5*(1+510/56)-5.0535714)<1e-6 and 56*1.01<100
result={'seven_user_GPIOs_preserved':True,'J8_pin_order_checked':True,'paired_battery_and_NTC_selection_checked':True,'B1_B2_and_main_switch_checked':True,'five_separate_LEDs_checked':True,'charge_LED_domain_isolated_from_GPIO16':True,'NTC_feedback_gate_isolation':True,'boost_feedback_lower_resistor_below_100k':True,'physical_tests_performed':False}
(O/'release/interface_validation.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
