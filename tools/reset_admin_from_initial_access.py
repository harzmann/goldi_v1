"""Explicit maintenance reset: read private initial password, send only over SSH stdin."""
import json,shlex,subprocess
from pathlib import Path
from private_paths import PRIVATE
access=json.loads((PRIVATE/'initial-access.json').read_text(encoding='utf-8'))
assert access['email']=='admin@goldi.local' and len(access['temporary_password'])>=14
remote="""
import json,sys
from sqlalchemy import select,delete
from goldi.app import create_app
from goldi.models import User,Session,Challenge,Audit
from goldi.security import passwords,strong_password,password_ok
data=json.load(sys.stdin);app=create_app()
with app.state.DB() as db:
    user=db.scalar(select(User).where(User.email=='admin@goldi.local',User.role=='admin').with_for_update())
    assert user is not None
    original_totp=user.totp
    user.password=passwords.hash(strong_password(data['password']));user.change_password=True
    db.execute(delete(Session).where(Session.user_id==user.id));db.execute(delete(Challenge).where(Challenge.user_id==user.id))
    db.add(Audit(actor='maintenance',action='user.password.reset',target=user.id));db.commit()
    assert password_ok(user.password,data['password']) and user.totp==original_totp
print('Admin password restored from initial access; password change required; sessions revoked; 2FA unchanged.')
"""
config=str(Path(r'\\qnap\Entwicklung\Entwicklung\pico_notruf_datenlogger\webzentrale\runtime\bootstrap\ssh_config'))
result=subprocess.run(['ssh','-F',config,'-o','BatchMode=yes','elena-pilot',shlex.join(['docker','exec','-i','goldi-api','python','-c',remote])],input=json.dumps({'password':access['temporary_password']}),text=True,capture_output=True)
if result.returncode:raise SystemExit('Admin reset failed; private details were not printed.')
print(result.stdout.strip())
