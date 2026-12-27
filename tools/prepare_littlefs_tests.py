"""Pin the LittleFS submodule used by esp_littlefs v1.20.1 (installed SDK)."""
import hashlib,json,os,urllib.request
from pathlib import Path
COMMIT='8e251dd675da00342d45dac78b6f627f119aed03'
FILES={'lfs.c':'11b13e3d47847f2dcef45bb2572d9944a20d3edf97c8c7da40d2fc5829db072f','lfs.h':'51c8215142691c2c177ef757ad09c95d96d75e5260eb403368d59ed14d5f11c0','lfs_util.c':'f2fbde533670560434bd9f5a547174cc7c5a4670a02c47b4bd85180dced8b2ec','lfs_util.h':'548d46aa524dc7449e16739286c1a422a52f9de727ff0be0c2ffc5593f5ca981','LICENSE.md':'0cb4ff1daf5fdc1359c6a6ee3116092f08fc100c9d58b1b77ab17bfd801f856d'}
def main():
    work=Path(os.environ['LOCALAPPDATA'])/'goldi-dev/littlefs-tests';work.mkdir(parents=True,exist_ok=True)
    for name,digest in FILES.items():
        p=work/name
        if not p.exists():p.write_bytes(urllib.request.urlopen(f'https://raw.githubusercontent.com/littlefs-project/littlefs/{COMMIT}/{name}',timeout=30).read())
        if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise RuntimeError('LittleFS test source checksum mismatch: '+name)
    (work/'provenance.json').write_text(json.dumps({'esp_littlefs':'1.20.1','littlefs':'2.11','commit':COMMIT,'sha256':FILES},indent=2)+'\n')
if __name__=='__main__':main()
