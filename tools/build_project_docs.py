"""Build the curated public documentation, without pilot records or credentials."""
from pathlib import Path
import html,re,shutil
from urllib.parse import urljoin
import markdown

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/'frontend/public/project'
PUBLIC.mkdir(parents=True,exist_ok=True)
STYLE="body{font:17px/1.7 system-ui;max-width:1000px;margin:40px auto;padding:0 20px;background:#fff9ed;color:#29241c}a{color:#694000}pre{padding:1rem;background:#f1e7d3;overflow:auto}code{overflow-wrap:anywhere}table{border-collapse:collapse;display:block;overflow:auto}td,th{padding:8px;border:1px solid #aa9268}img{max-width:100%}"
GALLERY_STYLE='.screenshot-grid{display:table;width:100%;table-layout:fixed;border-collapse:collapse;margin:24px 0}.screenshot-grid th,.screenshot-grid td{width:50%;padding:10px;border:1px solid #aa9268;vertical-align:top;overflow-wrap:anywhere}.screenshot-grid img{display:block;width:100%;max-width:100%;height:auto}.screenshot-grid a:focus-visible{outline:3px solid #694000;outline-offset:3px}@media(max-width:600px){.screenshot-grid th,.screenshot-grid td{padding:5px;font-size:12px}}'
STYLE+=GALLERY_STYLE
(PUBLIC/'gallery.css').write_text(GALLERY_STYLE+'\n',encoding='utf-8')
DOC_NAMES=['zentrale','breadboard','web-ui','installation','nutzung','release-status','demo-energie']
(PUBLIC/'screenshots').mkdir(exist_ok=True)
for name in ['overview','tracking','energy','local']:
    filename=f'readme-{name}.png'
    shutil.copyfile(ROOT/'docs/screenshots'/filename,PUBLIC/'screenshots'/filename)
shutil.copyfile(ROOT/'docs/readme-demo-data.json',PUBLIC/'readme-demo-data.json')
(PUBLIC/'images').mkdir(exist_ok=True)
for path in (ROOT/'docs/images').glob('breadboard-*.svg'):
    shutil.copyfile(path,PUBLIC/'images'/path.name)
(PUBLIC/'verdrahtung').mkdir(exist_ok=True)
for folder in ['verdrahtung','inbetriebnahme']:
    (PUBLIC/folder).mkdir(exist_ok=True)
    for path in (ROOT/'docs'/folder).iterdir():
        if path.is_file():shutil.copyfile(path,PUBLIC/folder/path.name)
for name in DOC_NAMES:
    source=ROOT/'docs/screenshots/README.md' if name=='demo-energie' else ROOT/'docs'/f'{name}.md'
    text=source.read_text(encoding='utf-8')
    shutil.copyfile(source,PUBLIC/f'{name}.md')
    body=markdown.markdown(text,extensions=['tables','fenced_code'])
    def link(match):
        value=html.unescape(match[1])
        if value.startswith(('https:','http:','#')):return match[0]
        filename=Path(value).name
        if value=='screenshots/README.md':target='demo-energie.html'
        elif not value.startswith('..') and (PUBLIC/value).is_file() and not filename.endswith('.md'):target=value
        elif (PUBLIC/filename).is_file() and not filename.endswith('.md'):target=filename
        elif filename in [n+'.md' for n in DOC_NAMES]:target=filename[:-3]+'.html'
        elif filename=='LICENSE':target='LICENSE.txt'
        else:target=urljoin('https://github.com/harzmann/goldi_v1/blob/main/docs/',value)
        return 'href="'+html.escape(target,quote=True)+'"'
    body=re.sub(r'href="([^"]+)"',link,body)
    body=re.sub(r'<table>.*?</table>',lambda match:match[0].replace('<table>','<table class="screenshot-grid">',1) if 'readme-overview.png' in match[0] else match[0],body,flags=re.S)
    if name=='web-ui':
        gallery=re.search(r'<!-- screenshot-gallery:start -->(.*?)<!-- screenshot-gallery:end -->',body,re.S)
        if not gallery:raise RuntimeError('Web UI screenshot gallery markers missing')
        index=PUBLIC/'index.html'
        homepage=index.read_text(encoding='utf-8')
        replacement='<!-- public-gallery:start --><section id="web-ui-galerie"><h2>Web-UI im Überblick</h2>'+gallery[1]+'<p><a href="web-ui.html">Web-UI-Dokumentation und Quellen</a></p></section><!-- public-gallery:end -->'
        homepage,count=re.subn(r'<!-- public-gallery:start -->.*?<!-- public-gallery:end -->',lambda _:replacement,homepage,flags=re.S)
        if count!=1:raise RuntimeError('Public project gallery markers missing or duplicated')
        index.write_text(homepage,encoding='utf-8')
    page='<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>goldi_v1 · '+name+'</title><style>'+STYLE+'</style><p><a href="./">Projektunterlagen</a> · <a href="https://github.com/harzmann/goldi_v1">Quellen (GitHub)</a></p>'+body+'</html>'
    (PUBLIC/f'{name}.html').write_text(page,encoding='utf-8')
for name in ['LICENSE','COPYRIGHT.md','THIRD_PARTY_NOTICES.md']:
    shutil.copyfile(ROOT/name,PUBLIC/('LICENSE.txt' if name=='LICENSE' else name))
print('Public project documentation refreshed')
