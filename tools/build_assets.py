"""Embed the local React build as deterministic gzip resources in the OTA application."""
import gzip
from pathlib import Path
root=Path(__file__).resolve().parents[1]
files=sorted((root/'frontend/device-dist').rglob('*'))
out=['#pragma once\n#include <Arduino.h>\nstruct WebAsset{const char* path;const char* mime;const uint8_t* data;size_t size;};']
entries=[]
for path in files:
    if not path.is_file(): continue
    name='/'+path.relative_to(root/'frontend/device-dist').as_posix()
    mime={'.html':'text/html; charset=utf-8','.js':'application/javascript','.css':'text/css'}[path.suffix]
    data=gzip.compress(path.read_bytes(),mtime=0); identifier=f'asset_{len(entries)}'
    out.append(f'const uint8_t {identifier}[] PROGMEM={{'+','.join(map(str,data))+'};')
    entries.append((name,mime,identifier,len(data)))
out.append('const WebAsset WEB_ASSETS[]={')
for name,mime,identifier,size in entries:
    out.append(f'{{"{name}","{mime}",{identifier},{size}}},')
    if name=='/device.html':out.append(f'{{"/","{mime}",{identifier},{size}}},')
out.append('};')
(root/'firmware/central/web_assets.h').write_text('\n'.join(out),encoding='utf-8')
print('Embedded',len(entries),'resources')
