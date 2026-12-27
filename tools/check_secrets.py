"""Ensure the supplied API key and device token are absent from publishable sources/builds."""
from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
from private_paths import PRIVATE
values=[(PRIVATE/'gpsserver.key').read_text().strip().encode(),json.loads((PRIVATE/'pilot-device.json').read_text())['device_token'].encode()]
values.append(json.loads((PRIVATE/'initial-access.json').read_text())['temporary_password'].encode())
hits=[];count=0
for directory in ['backend','frontend/dist','frontend/device-dist','firmware','deploy','docs','tools']:
    for path in (root/directory).rglob('*'):
        if not path.is_file() or '__pycache__' in path.parts:continue
        data=path.read_bytes();count+=1
        if any(secret in data for secret in values):hits.append(str(path.relative_to(root)))
if hits:raise SystemExit('Secret detected in publishable files: '+', '.join(hits))
print('No supplied credentials in',count,'publishable files')
