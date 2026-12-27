"""Read-only smoke test inside the deployed container. Output contains no coordinates or keys."""
import asyncio
from goldi.app import Settings
from goldi.provider import GPSProvider,DEFAULT_MAPPING
async def main():
    settings=Settings.environment();p=GPSProvider(settings.gps_url,settings.gps_key)
    row=await p.latest('354017111433286',DEFAULT_MAPPING)
    rows=await p.history('354017111433286',DEFAULT_MAPPING,6)
    print({'provider_name':row['provider_name'],'metric_count':len(row['metrics']),'valid_metrics':sum(m['quality']=='valid' for m in row['metrics'].values()),'history_points':len(rows)})
asyncio.run(main())
