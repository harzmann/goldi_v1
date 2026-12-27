"""Explicit synthetic pilot telemetry generator; no automatic production execution."""
import argparse,json,time,uuid,ssl,urllib.request
from datetime import datetime,timezone
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--access',type=Path,required=True);p.add_argument('--samples',type=int,default=5);p.add_argument('--interval',type=int,default=60);a=p.parse_args()
d=json.loads(a.access.read_text());base=d['server_url'].rstrip('/')
if not base.startswith('https://'):raise SystemExit('HTTPS required')
for i in range(a.samples):
    body={'event_id':uuid.uuid4().hex,'version':1,'measured_at':datetime.now(timezone.utc).isoformat(),'time_valid':True,'uptime_ms':i*a.interval*1000,'metrics':{'synthetic:demo':{'name':'Synthetischer Pilottest','source':'test-generator','data_type':0x7f01,'value':i%100,'synthetic':True}},'events':[],'status':{'synthetic':True}}
    data=json.dumps(body).encode();request=urllib.request.Request(base+'/api/device/batches',data=data,headers={'Content-Type':'application/json','Authorization':'Bearer '+d['device_token'],'X-Goldi-Device-Id':d['device_id']})
    # Retry the same immutable bytes/event ID; never generate a fresh ID for a retry.
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request,timeout=30,context=ssl.create_default_context()) as r:ack=json.load(r)
            if ack.get('ack')!=body['event_id']:raise RuntimeError('No matching ACK')
            print('ACK sample',i,'duplicate',ack.get('duplicate'));break
        except Exception:
            if attempt==4:raise SystemExit('Transfer failed; no success assumed. Use firmware outbox for persistent delivery.') from None
            time.sleep(3)
    if i+1<a.samples:time.sleep(max(1,a.interval))
