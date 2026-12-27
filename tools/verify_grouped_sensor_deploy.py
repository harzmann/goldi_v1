"""Verify deployed grouped sensors without modifying customer configuration."""
import hashlib,json,re,subprocess,urllib.request,urllib.error,urllib.parse
from pathlib import Path
ssh=['ssh','-F','../pico_notruf_datenlogger/webzentrale/runtime/bootstrap/ssh_config','-o','BatchMode=yes','elena-pilot']
script="""
import hashlib,json
from pathlib import Path
from sqlalchemy import select
from goldi.app import create_app
from goldi.models import Vehicle
from goldi.telemetry_api import definitions
app=create_app()
with app.state.DB() as db:
 v=db.scalar(select(Vehicle).where(Vehicle.imei=='354017111433286'))
 rows=definitions(app.state.telemetry,db,v)
 assert rows and all(all(r.get(k) for k in ['source_group_id','source_group_label','device_group_id','device_group_label']) for r in rows)
 print(json.dumps({'channels':len(rows),'source_groups':len(set(r['source_group_id'] for r in rows)),'device_groups':len(set((r['source_group_id'],r['device_group_id']) for r in rows)),'backend_sha256':hashlib.sha256(Path('/app/backend/goldi/telemetry_api.py').read_bytes()).hexdigest()}))
"""
r=subprocess.run(ssh+['docker exec -i goldi-api python -'],input=script,text=True,capture_output=True,check=True)
result=json.loads(r.stdout)
assert result.pop('backend_sha256')==hashlib.sha256(Path('backend/goldi/telemetry_api.py').read_bytes()).hexdigest()
base='https://goldi.fleeton.info/'
with urllib.request.urlopen(base,timeout=30) as r:html=r.read().decode();assert r.status==200
for asset in re.findall(r'(?:src|href)="([^\"]+\.(?:js|css))"',html):
 remote=urllib.request.urlopen(urllib.parse.urljoin(base,asset),timeout=30).read()
 local=(Path('frontend/dist')/asset.removeprefix('./').lstrip('/')).read_bytes()
 assert remote==local,asset
with urllib.request.urlopen(base+'api/health',timeout=30) as r:assert r.status==200
for route in ['api/vehicles','api/telemetry?vehicle_id=none','api/telemetry-templates']:
 try:urllib.request.urlopen(base+route,timeout=30);raise AssertionError('Expected 401')
 except urllib.error.HTTPError as e:assert e.code==401
with urllib.request.urlopen('https://elena.fleeton.info/',timeout=30) as r:assert r.status==200
image=subprocess.check_output(ssh+['docker inspect goldi-api --format "{{.Image}}"'],text=True).strip().removeprefix('sha256:')
p=Path('docs/build-manifest.json');m=json.loads(p.read_text(encoding='utf-8'));m['deployed_image_sha256']=image;p.write_text(json.dumps(m,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
print(json.dumps({**result,'deployed_assets_identical':True,'public_https_verified':True,'unauthenticated_api':401,'elena':200,'deployed_image_sha256':image}))
