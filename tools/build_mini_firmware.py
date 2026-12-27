"""Build the separate 4-MiB / 2-MiB B5 Mini development target. Never upload."""
import json,os,re,shutil,subprocess
from datetime import datetime,timezone
from pathlib import Path
from measure_hardware_libraries import install_libraries,sha,LIBRARIES

ROOT=Path(__file__).resolve().parents[1]
LOCAL=Path(os.environ['LOCALAPPDATA'])/'goldi-dev'
BUILD=LOCAL/'goldi-v1'

def main():
    libraries=install_libraries(LOCAL/'hardware-footprint/libraries')
    sketch=BUILD/'firmware/mini';sketch.mkdir(parents=True,exist_ok=True)
    for source in (ROOT/'firmware/central').iterdir():
        if source.is_file() and source.name!='partitions.csv':
            shutil.copy2(source,sketch/('mini.ino' if source.name=='central.ino' else source.name))
    for source in (ROOT/'firmware/mini').iterdir():
        if source.is_file() and source.suffix in ('.h','.cpp','.csv'):shutil.copy2(source,sketch/source.name)
    cli=Path(r'C:\Program Files\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe')
    output=BUILD/'build-mini';log=BUILD/'mini-build.log'
    fqbn='esp32:esp32:esp32s3:FlashSize=4M,PartitionScheme=custom,PSRAM=enabled,USBMode=hwcdc,CDCOnBoot=cdc'
    command=[str(cli),'compile','--jobs','4','--fqbn',fqbn,'--libraries',str(libraries),'--build-property','compiler.cpp.extra_flags=-DGOLDI_MINI=1','--build-property','upload.maximum_size=1835008','--build-path',str(output),str(sketch)]
    print('Building goldi 0.6.0-mini.1; log: '+str(log),flush=True)
    with log.open('w',encoding='utf-8') as stream:subprocess.run(command,cwd=sketch,stdout=stream,stderr=subprocess.STDOUT,check=True)
    text=log.read_text(encoding='utf-8');image=output/'mini.ino.bin';size=image.stat().st_size
    if size>0x1c0000:raise RuntimeError('Mini OTA slot exceeded')
    timestamp=datetime.now(timezone.utc);release=BUILD/'releases'/('mini-0.6.0-mini.1-dev-'+timestamp.strftime('%Y%m%dT%H%M%SZ'));release.mkdir(parents=True)
    artifacts=[]
    for name in ('mini.ino.bin','mini.ino.bootloader.bin','mini.ino.partitions.bin'):
        source=output/name;shutil.copy2(source,release/name);artifacts.append({'file':name,'bytes':source.stat().st_size,'sha256':sha(source)})
    manifest={'firmware':'0.6.0-mini.1','target':'esp32s3-mini','status':'development-not-hardware-approved','board_assumption':'B5 carrier with ESP32-S3-Zero FH4R2 pinout','flash_mib':4,'psram_mib':2,'psram_mode':'qspi','application_slot_bytes':0x1c0000,'application_binary_bytes':size,'application_slot_free_bytes':0x1c0000-size,'fqbn':fqbn,'compiler_defines':['GOLDI_MINI=1'],'built_utc':timestamp.isoformat(),'arduino_esp32':'3.3.0','libraries':[{'name':'SD','version':'3.3.0'},*LIBRARIES],'compiler_report':{'application_bytes':int(re.search(r'Sketch uses (\d+) bytes',text)[1]),'static_global_bytes':int(re.search(r'Global variables use (\d+) bytes',text)[1])},'source_files_sha256':{p.name:sha(p) for p in sorted(sketch.iterdir()) if p.is_file()},'artifacts':artifacts,'artifact_directory':str(release),'build_log':str(log),'hardware_tests_performed':False}
    (ROOT/'docs/firmware-mini-060-build.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'binary_bytes':size,'slot_free_bytes':0x1c0000-size,'artifacts':str(release)}),flush=True)

if __name__=='__main__':main()
