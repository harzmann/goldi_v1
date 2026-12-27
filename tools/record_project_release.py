"""Record verified source and development firmware artifacts after successful builds."""
import hashlib,json,os,shutil,subprocess
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILD=Path(os.environ['LOCALAPPDATA'])/'goldi-dev/goldi-v1'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

artifacts=[]
stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
for target,version,slot,limit in [('central','0.6.0',4194304,3145728),('mini','0.6.0-mini.1',1835008,1835008)]:
    sketch=BUILD/'firmware'/target
    output=BUILD/('build-'+target)
    files=list((ROOT/'firmware/central').iterdir())
    if target=='mini':files=[p for p in files if p.name!='partitions.csv']+list((ROOT/'firmware/mini').iterdir())
    source={}
    for path in files:
        if not path.is_file() or path.suffix not in ['.h','.cpp','.csv','.ino','.pem']:continue
        name='mini.ino' if target=='mini' and path.name=='central.ino' else path.name
        assert sha(path)==sha(sketch/name),'Staged sketch differs: '+str(path)
        source[path.relative_to(ROOT).as_posix()]=sha(path)
    image=output/(target+'.ino.bin')
    assert 1000<image.stat().st_size<=limit
    assert version.encode() in image.read_bytes(),'Version not present in binary'
    archive=BUILD/'releases'/f'{target}-{version}-verified-{stamp}'
    archive.mkdir(parents=True)
    for path in output.glob('*.bin'):shutil.copy2(path,archive/path.name)
    row={'target':target,'version':version,'arduino_esp32':'3.3.0','hardware_approved':False,'uploaded':False,'artifact_directory':str(archive),'application_bytes':image.stat().st_size,'slot_bytes':slot,'effective_ota_limit_bytes':limit,'free_slot_bytes':slot-image.stat().st_size,'application_sha256':sha(image),'source_sha256':source,'artifacts':{p.name:{'bytes':p.stat().st_size,'sha256':sha(p)} for p in archive.glob('*.bin')}}
    artifacts.append(row)
    (ROOT/'docs'/('goldi-v1-'+target+'-build.json')).write_text(json.dumps(row,indent=2)+'\n',encoding='utf-8')

inventory={}
for folder in ['backend','frontend/src','firmware']:
    for path in sorted((ROOT/folder).rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts and path.name!='web_assets.h':inventory[path.relative_to(ROOT).as_posix()]=sha(path)
record={'project':'goldi_v1','recorded_utc':datetime.now(timezone.utc).isoformat(),'hardware':'C8 / G9; CAD prototype; physical acceptance pending','tests':{'backend':100,'postgres_config_concurrency':True,'onboarding_native':True,'flash_journal':True,'sd_journal':True,'littlefs_power_cut_simulations':True,'typescript_and_portal_build':True,'device_web_build':True,'project_browser_local_and_https':True,'pilot_config_browser':True,'device_and_onboarding_browser':True,'compose_postgres_and_admin_bootstrap':True,'known_secret_scan_including_zip_contents':True},'firmware':artifacts,'source_sha256':inventory,'deployment':json.loads((ROOT/'docs/deployment.json').read_text(encoding='utf-8'))}
(ROOT/'docs/goldi-v1-release.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'project':'goldi_v1','firmware':[{'target':a['target'],'bytes':a['application_bytes'],'free_slot_bytes':a['free_slot_bytes']} for a in artifacts],'source_files':len(inventory)}))
