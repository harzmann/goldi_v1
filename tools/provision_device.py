"""Explicit serial port only. Requires pyserial. No automatic port selection or flashing."""
import argparse,json,time
from pathlib import Path
import serial
p=argparse.ArgumentParser();p.add_argument('--port',required=True);p.add_argument('--config',required=True,type=Path);p.add_argument('--format',action='store_true');a=p.parse_args()
config=json.loads(a.config.read_text())
for key in ('wifi_ssid','wifi_password','server_ca'):
    if key in config and ('EINTRAGEN' in config[key] or not config[key]):raise SystemExit('Complete private configuration first: '+key)
with serial.Serial(a.port,115200,timeout=2) as port:
    time.sleep(2);port.reset_input_buffer()
    if a.format:
        port.write(b'{"op":"format"}\n');time.sleep(3)
    port.write((json.dumps({'op':'provision','config':config},separators=(',',':'))+'\n').encode());port.flush()
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        line=port.readline()
        if b'"ok":true' in line:print('USB provisioning acknowledged. Device restarts.');break
    else:raise SystemExit('No acknowledgement. Check port/USB CDC mode; no success assumed.')
