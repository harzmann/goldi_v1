from pathlib import Path
import json,urllib.request
O=Path(__file__).resolve().parents[1]
fragment=(O/'viewer/interactive.template.html').read_text(encoding='utf-8').replace('__SCENE__',(O/'viewer/scene.json').read_text(encoding='utf-8'))
dst=Path('C:/Users/harzmann.EH-SYSTEMHAUS/.codex/visualizations/2026/12/24/01a2a8de-c2ee-7681-a382-43195ae2eb18/goldi-zentrale-g9.html')
dst.parent.mkdir(parents=True,exist_ok=True);dst.write_text(fragment,encoding='utf-8')
lib=O/'viewer/three-0.158.0.min.js'
if not lib.exists():
 with urllib.request.urlopen('https://cdn.jsdelivr.net/npm/three@0.158.0/build/three.min.js',timeout=35) as r:lib.write_bytes(r.read())
fragment=fragment.replace('<script src="https://cdn.jsdelivr.net/npm/three@0.158.0/build/three.min.js"></script>','<script>'+lib.read_text(encoding='utf-8')+'</script>')
style='''<style>:root{--background:#f4f6f8;--foreground:#243344;--muted-foreground:#526275;--border:#c8d0d9;color-scheme:light}*{box-sizing:border-box}body{margin:0;padding:24px;font:14px/1.5 system-ui,sans-serif;background:var(--background);color:var(--foreground)}main{max-width:1100px;margin:auto}h2{font-size:24px;line-height:1.2;margin:0}.text-small{font-size:12px}.text-muted{color:var(--muted-foreground)}.form-label{display:block;font-size:13px;font-weight:500}.form-range{display:block;width:100%;accent-color:#287e9f}.form-select{display:block;width:100%;padding:8px;border:1px solid var(--border);border-radius:6px;color:var(--foreground);background:var(--background);font:inherit;margin-top:4px}.form-check{display:flex!important;gap:8px;align-items:center}.form-check-input{accent-color:#287e9f}.tabular-nums{font-variant-numeric:tabular-nums}@media(max-width:500px){body{padding:14px}}@media(prefers-color-scheme:dark){:root{--background:#1b222d;--foreground:#e3eaf1;--muted-foreground:#aebdcb;--border:#465767;color-scheme:dark}}</style>'''
license_text=(O/'viewer/THREE_LICENSE.txt').read_text(encoding='utf-8')
out='<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>GOLDI Zentrale G9 - interaktive 3D-Ansicht</title><!-- Three.js 0.158.0\n'+license_text+'\n-->'+style+'</head><body><main>'+fragment+'</main></body></html>'
(O/'release/GOLDI_Zentrale_G9_Interaktiv.html').write_text(out,encoding='utf-8')
assert '__SCENE__' not in out and '\\"' not in fragment[:2500]
print('Inline bytes',dst.stat().st_size,'Offline HTML bytes',len(out.encode()),'Inline limit OK',dst.stat().st_size<1048576)
