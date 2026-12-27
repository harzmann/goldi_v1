"""Offline signing only. The private key stays outside the server and repository."""
import argparse,base64,hashlib,json
from pathlib import Path
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import ec
p=argparse.ArgumentParser();p.add_argument('action',choices=['init','sign']);p.add_argument('--key',required=True,type=Path);p.add_argument('--image',type=Path);p.add_argument('--version');p.add_argument('--target',default='esp32s3-central');p.add_argument('--out',required=True,type=Path);a=p.parse_args()
if a.action=='init':
    if a.key.exists():raise SystemExit('Refusing to overwrite an existing signing key')
    key=ec.generate_private_key(ec.SECP256R1());a.key.parent.mkdir(parents=True,exist_ok=True)
    a.key.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));a.key.chmod(0o600)
    public=key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(public)
else:
    key=serialization.load_pem_private_key(a.key.read_bytes(),None);data=a.image.read_bytes();sha=hashlib.sha256(data).hexdigest()
    if not a.version or len(data)>3*1024*1024 or data[0]!=0xe9:raise SystemExit('Version or ESP image invalid')
    canonical=f'{a.target}\n{a.version}\n{len(data)}\n{sha}'.encode();sig=key.sign(canonical,ec.ECDSA(hashes.SHA256()))
    a.out.write_text(json.dumps(dict(target=a.target,version=a.version,image_b64=base64.b64encode(data).decode(),signature=base64.b64encode(sig).decode())),encoding='utf-8')
    print('Signed',a.target,a.version,len(data),sha)
