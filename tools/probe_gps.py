"""Read-only provider smoke test; never print request URLs or API keys."""
import json
import urllib.request
import urllib.parse
from pathlib import Path
from datetime import datetime, timedelta, timezone

from private_paths import PRIVATE
key = (PRIVATE/'gpsserver.key').read_text().strip()
def get(cmd):
    query = urllib.parse.urlencode(dict(api='user', key=key, cmd=cmd))
    try:
        with urllib.request.urlopen('https://oldtimer.fleeton.info/api/api.php?' + query, timeout=30) as r:
            return json.load(r)
    except Exception as exc:
        raise RuntimeError('GPS provider request failed: ' + type(exc).__name__) from None

objects = get('USER_GET_OBJECTS')
locations = get('OBJECT_GET_LOCATIONS,354017111433286')
now = datetime.now(timezone.utc)
history = get('OBJECT_GET_MESSAGES,354017111433286,' + (now-timedelta(hours=6)).strftime('%Y-%m-%d %H:%M:%S') + ',' + now.strftime('%Y-%m-%d %H:%M:%S'))
(PRIVATE/'gps-probe.json').write_text(json.dumps(dict(objects=objects,locations=locations,history=history),indent=2),encoding='utf-8')
print('Objects response:',type(objects).__name__,'count',len(objects) if hasattr(objects,'__len__') else '?')
print('Locations:',json.dumps(locations)[:3200])
print('History shape:',type(history).__name__, 'count',len(history) if hasattr(history,'__len__') else '?')
print('History sample:',json.dumps(history)[:2000])
