"""Create private USB provisioning. Never sends secrets to an external QR service."""
import argparse,json,os,secrets,hashlib,ipaddress
from datetime import datetime,timedelta,timezone
from pathlib import Path
import pyotp
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
p=argparse.ArgumentParser();p.add_argument('--access',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--ca',type=Path,required=True);p.add_argument('--history-mib',type=int,default=1024);a=p.parse_args()
if not 16<=a.history_mib<=8192:p.error('--history-mib must be between 16 and 8192')
if a.out.exists():raise SystemExit('Existing provisioning will not be overwritten')
d=json.loads(a.access.read_text());hostname='goldi-'+d['device_id'][:8];now=datetime.now(timezone.utc)
caKey=ec.generate_private_key(ec.SECP256R1());name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'goldi Local Pilot CA')])
ca=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(caKey.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(days=1)).not_valid_after(now+timedelta(days=3650)).add_extension(x509.BasicConstraints(ca=True,path_length=0),True).add_extension(x509.KeyUsage(False,False,False,False,False,True,True,False,False),True).sign(caKey,hashes.SHA256()))
key=ec.generate_private_key(ec.SECP256R1());subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,hostname+'.local')])
certificate=(x509.CertificateBuilder().subject_name(subject).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(days=1)).not_valid_after(now+timedelta(days=365)).add_extension(x509.BasicConstraints(ca=False,path_length=None),True).add_extension(x509.SubjectAlternativeName([x509.DNSName(hostname+'.local'),x509.IPAddress(ipaddress.ip_address('192.168.4.1'))]),False).add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),False).sign(caKey,hashes.SHA256()))
salt=secrets.token_bytes(16);password=secrets.token_urlsafe(20);totp=pyotp.random_base32();ap_password='goldi_service#1205'
config={**d,'sd_history_mib':a.history_mib,'server_url':'https://goldi.fleeton.info','wifi_ssid':'EINTRAGEN','wifi_password':'EINTRAGEN','server_ca':(Path(__file__).resolve().parents[1]/'firmware/certs/isrgrootx1.pem').read_text(encoding='ascii'),'hostname':hostname,
        'ap_ssid':hostname+'-Setup','ap_password':ap_password,
        'local_salt':salt.hex(),'local_password_hash':hashlib.pbkdf2_hmac('sha256',password.encode(),salt,100000).hex(),'local_totp':totp,
        'local_certificate':certificate.public_bytes(serialization.Encoding.PEM).decode(),
        'local_private_key':key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()).decode()}
a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(config,indent=2));a.out.chmod(0o600)
access=a.out.with_suffix('.local-access.json');access.write_text(json.dumps({'url':'https://'+hostname+'.local','fallback_url':'https://192.168.4.1','ap_ssid':hostname+'-Setup','ap_password':ap_password,'password':password,'totp_secret':totp,'totp_uri':pyotp.TOTP(totp).provisioning_uri(hostname,issuer_name='goldi lokal')},indent=2));access.chmod(0o600)
a.ca.parent.mkdir(parents=True,exist_ok=True);a.ca.write_bytes(ca.public_bytes(serialization.Encoding.PEM))
private=a.out.with_suffix('.ca-key.pem');private.write_bytes(caKey.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));private.chmod(0o600)
print('Created private provisioning, local access and public CA certificate. Fill Wi-Fi and server root CA before USB provisioning.')
