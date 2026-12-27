"""Compare a frozen goldi build with/without real SD/RTC/OLED calls; never upload."""
import hashlib,json,os,re,shutil,subprocess,urllib.request,zipfile
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LOCAL=Path(os.environ['LOCALAPPDATA'])/'goldi-dev'
LIBRARIES=[
 {'name':'SSD1306Ascii','version':'1.3.5','url':'https://downloads.arduino.cc/libraries/github.com/greiman/SSD1306Ascii-1.3.5.zip','sha256':'774f53bc0348c88742e3fb75d2b17e869b833d5b8679011a3fad9b3ac32c77a4'},
 {'name':'Rtc by Makuna','version':'2.5.0','url':'https://downloads.arduino.cc/libraries/github.com/Makuna/Rtc_by_Makuna-2.5.0.zip','sha256':'06cd627fe9c3ecd5e16625aebe64a4b2fce76429105afffd62bf9c914c4a62bc'}]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def install_libraries(destination):
 destination.mkdir(parents=True,exist_ok=True)
 for lib in LIBRARIES:
  archive=destination.parent/lib['url'].rsplit('/',1)[1]
  if not archive.exists():
   with urllib.request.urlopen(lib['url'],timeout=60) as response:archive.write_bytes(response.read())
  if sha(archive)!=lib['sha256']:raise RuntimeError('Library checksum mismatch: '+lib['name'])
  with zipfile.ZipFile(archive) as z:
   for name in z.namelist():
    if not (destination/name).resolve().is_relative_to(destination.resolve()):raise RuntimeError('Invalid archive path')
   z.extractall(destination)
 return destination
def main():
 work=LOCAL/'hardware-footprint';libraries=install_libraries(work/'libraries');manifest=json.loads((ROOT/'docs/firmware-central-030-build.json').read_text(encoding='utf-8'))
 snapshot=work/'snapshot';snapshot.mkdir(exist_ok=True)
 for name,digest in manifest['source_files_sha256'].items():
  frozen=snapshot/name
  source=frozen if frozen.exists() and sha(frozen)==digest else LOCAL/'firmware/central'/name
  if sha(source)!=digest:raise RuntimeError('Frozen firmware source changed: '+name)
  if source!=frozen:shutil.copy2(source,frozen)
 sketch=work/'central';sketch.mkdir(exist_ok=True)
 for source in snapshot.iterdir():shutil.copy2(source,sketch/source.name)
 original=(sketch/'central.ino').read_text(encoding='utf-8-sig')
 source=original.replace('void setup(){','void hardwareFootprintSetup();\nvoid hardwareFootprintTick();\nvoid setup(){',1).replace('Serial.begin(115200);','Serial.begin(115200);hardwareFootprintSetup();',1).replace('void loop(){','void loop(){hardwareFootprintTick();',1)
 (sketch/'central.ino').write_text(source,encoding='utf-8')
 cli=Path(r'C:\Program Files\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe');results=[]
 template=(ROOT/'tests/firmware/hardware_footprint.cpp').read_text(encoding='utf-8')
 for label,enabled in [('baseline',0),('sd-rtc-oled',1)]:
  (sketch/'hardware_footprint.cpp').write_text(f'#define GOLDI_FOOTPRINT {enabled}\n'+template,encoding='utf-8')
  log=work/(label+'.log');output=work/'build'
  command=[str(cli),'compile','--jobs','4','--fqbn','esp32:esp32:esp32s3:FlashSize=16M,PartitionScheme=custom,PSRAM=opi,USBMode=hwcdc,CDCOnBoot=cdc','--libraries',str(libraries),'--build-property','upload.maximum_size=4194304','--build-path',str(output),str(sketch)]
  print('Building isolated 16-MiB footprint probe: '+label,flush=True)
  with log.open('w',encoding='utf-8') as stream:subprocess.run(command,cwd=sketch,stdout=stream,stderr=subprocess.STDOUT,check=True)
  text=log.read_text(encoding='utf-8');image=output/'central.ino.bin';copy=work/(label+'.bin');shutil.copy2(image,copy)
  result={'variant':label,'binary_bytes':image.stat().st_size,'application_bytes':int(re.search(r'Sketch uses (\d+) bytes',text)[1]),'static_global_bytes':int(re.search(r'Global variables use (\d+) bytes',text)[1]),'sha256':sha(image),'log':str(log)};results.append(result);print(json.dumps(result),flush=True)
 growth=results[1]['binary_bytes']-results[0]['binary_bytes']
 report={'measured_utc':datetime.now(timezone.utc).isoformat(),'target':'16-MiB footprint probe, not a Mini release','libraries':[{'name':'SD','version':'3.3.0','source':'Arduino-ESP32 3.3.0'},*LIBRARIES],'variants':results,'additional_binary_bytes':growth,'budget_bytes':160*1024,'fits_budget':growth<=160*1024,'frozen_source_sha256':manifest['source_files_sha256'],'probe_source_sha256':sha(ROOT/'tests/firmware/hardware_footprint.cpp')}
 (ROOT/'docs/hardware-library-footprint.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({'additional_bytes':growth,'fits_160_KiB':report['fits_budget']}),flush=True)
if __name__=='__main__':main()
