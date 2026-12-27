"""Install a verified central release without creating any OTA job (deployment operator only)."""
import sys,json,base64,hashlib
from pathlib import Path
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import select
from goldi.app import Settings,create_app,manifest_text
from goldi.models import Release,Audit,uid
cfg=Settings.environment();data=json.loads(Path(sys.argv[1]).read_text());assert data['target']=='esp32s3-central'
image=base64.b64decode(data['image_b64'],validate=True);assert 1000<len(image)<=3*1024*1024 and image[0]==0xe9
sha=hashlib.sha256(image).hexdigest();key=serialization.load_pem_public_key(cfg.ota_public_key.encode());key.verify(base64.b64decode(data['signature'],validate=True),manifest_text(data['target'],data['version'],len(image),sha),ec.ECDSA(hashes.SHA256()))
app=create_app(cfg)
with app.state.DB() as db:
    old=db.scalar(select(Release).where(Release.target==data['target'],Release.version==data['version'],Release.sha256==sha))
    if not old:
        identifier=uid();directory=Path(cfg.data_dir)/'releases';directory.mkdir(exist_ok=True);target=directory/(identifier+'.bin');target.write_bytes(image)
        db.add(Release(id=identifier,target=data['target'],version=data['version'],sha256=sha,size=len(image),signature=data['signature'],path=str(target),approved=True))
        db.add(Audit(actor='deployment-operator',action='release.approve',target=identifier));db.commit()
print(json.dumps({'version':data['version'],'target':data['target'],'bytes':len(image),'sha256':sha,'ota_jobs_created':0}))
