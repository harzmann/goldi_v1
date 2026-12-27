"""Create a local Compose environment without printing secrets or replacing files."""
from pathlib import Path
import base64, os, secrets
root=Path(__file__).resolve().parents[1]
path=root/'.env'
with path.open('x',encoding='utf-8') as f:
    f.write('POSTGRES_PASSWORD='+secrets.token_hex(32)+'\n')
    f.write('GOLDI_SECRET='+base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()+'\n')
    f.write('GOLDI_ENV=development\nGOLDI_PUBLIC_URL=http://127.0.0.1:8097\n')
os.chmod(path,0o600)
print('Created private .env; keep it outside version control and back it up securely.')
