"""Read only the assigned pilot fields; never print API keys or other vehicles."""
import sys,asyncio,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from private_paths import PRIVATE
from backend.goldi.provider import GPSProvider
async def main():
    gps=GPSProvider('https://oldtimer.fleeton.info',(PRIVATE/'gpsserver.key').read_text().strip());imei='354017111433286'
    data=await gps.request('OBJECT_GET_LOCATIONS,'+imei);row=data[imei]
    print(json.dumps({'location':row},ensure_ascii=False))
    for cmd in ('USER_GET_OBJECTS','USER_GET_MARKERS','USER_GET_ZONES'):
        try:
            data=await gps.request(cmd)
            if cmd=='USER_GET_OBJECTS':
                result=[r for r in data if str(r.get('imei'))==imei] if isinstance(data,list) else {k:v for k,v in data.items() if k==imei}
                print(json.dumps({cmd:result},ensure_ascii=False))
            else:print(json.dumps({cmd:{'type':type(data).__name__,'count':len(data),'sample':list(data.values())[:1] if isinstance(data,dict) else data[:1]}},ensure_ascii=False))
        except Exception as e:print(cmd,type(e).__name__)
asyncio.run(main())
