"""Create the first administrator, without pilot customers or vehicles."""
import argparse,json,secrets
from pathlib import Path
from sqlalchemy import select
from goldi.app import create_app
from goldi.models import User
from goldi.security import passwords
p=argparse.ArgumentParser();p.add_argument('--email',required=True);a=p.parse_args()
email=a.email.strip().lower()
if '@' not in email or len(email)>200:raise SystemExit('Valid email required')
app=create_app()
with app.state.DB() as db:
    if db.scalar(select(User).where(User.role=='admin')):raise SystemExit('Administrator exists; refusing to replace access')
    password=secrets.token_urlsafe(24)
    db.add(User(email=email,password=passwords.hash(password),role='admin'));db.commit()
    path=Path(app.state.settings.data_dir)/'initial-access.json'
    with path.open('x',encoding='utf-8') as f:json.dump({'email':email,'temporary_password':password,'totp_enrollment_required':True},f)
    path.chmod(0o600)
print('Administrator created; credentials in /data/initial-access.json')
