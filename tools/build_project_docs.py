"""Build the curated public documentation, without pilot records or credentials."""
from pathlib import Path
import html,re,shutil
from urllib.parse import urljoin
import markdown

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/'frontend/public/project'
PUBLIC.mkdir(parents=True,exist_ok=True)
STYLE="body{font:17px/1.7 system-ui;max-width:1000px;margin:40px auto;padding:0 20px;background:#fff9ed;color:#29241c}a{color:#694000}pre{padding:1rem;background:#f1e7d3;overflow:auto}code{overflow-wrap:anywhere}table{border-collapse:collapse;display:block;overflow:auto}td,th{padding:8px;border:1px solid #aa9268}img{max-width:100%}"
for name in ['zentrale','web-ui','installation','nutzung','release-status']:
    text=(ROOT/'docs'/f'{name}.md').read_text(encoding='utf-8')
    body=markdown.markdown(text,extensions=['tables','fenced_code'])
    def link(match):
        value=html.unescape(match[1])
        if value.startswith(('https:','http:','#')):return match[0]
        filename=Path(value).name
        if (PUBLIC/filename).is_file() and not filename.endswith('.md'):target=filename
        elif filename in ['zentrale.md','web-ui.md','installation.md','nutzung.md','release-status.md']:target=filename[:-3]+'.html'
        elif filename=='LICENSE':target='LICENSE.txt'
        else:target=urljoin('https://github.com/harzmann/goldi_v1/blob/main/docs/',value)
        return 'href="'+html.escape(target,quote=True)+'"'
    body=re.sub(r'href="([^"]+)"',link,body)
    page='<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>goldi_v1 · '+name+'</title><style>'+STYLE+'</style><p><a href="./">Projektunterlagen</a> · <a href="https://github.com/harzmann/goldi_v1">Quellen (privat)</a></p>'+body+'</html>'
    (PUBLIC/f'{name}.html').write_text(page,encoding='utf-8')
for name in ['LICENSE','COPYRIGHT.md','THIRD_PARTY_NOTICES.md']:
    shutil.copyfile(ROOT/name,PUBLIC/('LICENSE.txt' if name=='LICENSE' else name))
print('Public project documentation refreshed')
