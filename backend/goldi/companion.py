"""Vehicle-only status projection; provider places are explicitly scoped per vehicle."""
import math
from datetime import datetime
from .models import now
from .retention import utc
from .provider import ProviderError,location_from_row
def number(value):
    try:
        value=float(value)
        return value if math.isfinite(value) else None
    except (ValueError,TypeError):return None
def distance(lat,lng,lat2,lng2):
    p,p2=math.radians(lat),math.radians(lat2);a=math.sin((p2-p)/2)**2+math.cos(p)*math.cos(p2)*math.sin(math.radians(lng2-lng)/2)**2
    return 6371*2*math.asin(min(1,math.sqrt(a)))
def zone_distance(lat,lng,vertices):
    try:
        raw=[float(v) for v in vertices.split(',')]
        if len(raw)<6 or len(raw)>10000 or len(raw)%2:return None
        points=[]
        for i in range(0,len(raw),2):
            y,x=raw[i],raw[i+1]
            if not math.isfinite(x+y) or abs(y)>90 or abs(x)>180:return None
            points.append((((x-lng+180)%360-180)*111.195*math.cos(math.radians(lat)),(y-lat)*111.195))
        inside=False;minimum=float('inf')
        for i,(x,y) in enumerate(points):
            x2,y2=points[(i+1)%len(points)]
            if (y>0)!=(y2>0) and 0<(x2-x)*(-y)/(y2-y)+x:inside=not inside
            dx,dy=x2-x,y2-y;t=max(0,min(1,-(x*dx+y*dy)/(dx*dx+dy*dy))) if dx or dy else 0
            minimum=min(minimum,math.hypot(x+t*dx,y+t*dy))
        return 0 if inside else minimum
    except (ValueError,TypeError,AttributeError):return None
def items(data):
    return {str(k):v for k,v in data.items() if isinstance(v,dict)} if isinstance(data,dict) else {str(v.get('id',i)):v for i,v in enumerate(data) if isinstance(v,dict)}
def direct_latest(devices):
    candidates=[]
    for device in devices:
        payload=device.get('latest') or {}
        for event in payload.get('events',[]):
            pos=event.get('position')
            if not isinstance(pos,dict):continue
            measured=payload.get('measured_at') if payload.get('time_valid') else None
            location=location_from_row({'lat':pos.get('lat'),'lng':pos.get('lng'),'loc_valid':'1' if pos.get('valid') else '0','dt_tracker':measured})
            location.update(source='direct',time_basis='device_measurement')
            candidates.append({'at':measured,'received_at':device.get('last_seen').isoformat()+'Z' if device.get('last_seen') else None,'location':location,'parameters':event.get('parameters',{}),'details':{'altitude':pos.get('altitude'),'angle':pos.get('angle')},'speed':pos.get('speed')})
    return max(candidates,key=lambda v:utc(v.get('at')) or utc(v.get('received_at')) or datetime.min,default=None)
async def context_options(gps):
    markers=items(await gps.request('USER_GET_MARKERS',300));zones=items(await gps.request('USER_GET_ZONES',300))
    return {'markers':[{'id':k,'name':v.get('name','')} for k,v in markers.items()],'zones':[{'id':k,'name':v.get('name','')} for k,v in zones.items()]}
async def summary(gps,data,settings):
    if not data:return None
    details=data.get('details',{});location=data.get('location') or {};received=utc(data.get('received_at'));age=max(0,int((now()-received).total_seconds())) if received else None
    result={'vin':str(details.get('vin') or '')[:32] or None,'plate':details.get('plate_number') or None,'odometer_km':number(details.get('odometer')),'speed_kmh':number(data.get('speed')),'altitude_m':number(details.get('altitude')),'angle_deg':number(details.get('angle')),'position_at':data.get('at'),'server_at':data.get('received_at'),'location':location,'online':age is not None and age<=300,'age_seconds':age,'address':None,'nearest_marker':None,'nearest_zone':None,'context_error':False}
    if result['odometer_km'] is None:
        value=number(data.get('parameters',{}).get('io16'));result['odometer_km']=value/1000 if value is not None else None
    if not location.get('available') or not hasattr(gps,'request'):return result
    lat,lng=location.get('lat'),location.get('lng')
    try:
        address=await gps.request(f'GET_ADDRESS,{lat:.6f},{lng:.6f}',86400)
        if isinstance(address,dict):address=address.get('address') or address.get('display_name')
        if isinstance(address,str):result['address']=address[:500]
    except ProviderError:result['context_error']=True
    for kind,command in [('marker','USER_GET_MARKERS'),('zone','USER_GET_ZONES')]:
        allowed=set(settings.get(kind+'_ids',[]))
        if not allowed:continue
        try:
            candidates=[]
            for key,row in items(await gps.request(command,300)).items():
                if key not in allowed:continue
                if kind=='marker':
                    y,x=number(row.get('lat')),number(row.get('lng'));km=distance(lat,lng,y,x) if y is not None and x is not None and abs(y)<=90 and abs(x)<=180 else None
                else:km=zone_distance(lat,lng,row.get('vertices'))
                if km is not None:candidates.append({'name':settings.get(kind+'_labels',{}).get(key) or str(row.get('name',''))[:150],'distance_km':round(km,3)})
            result['nearest_'+kind]=min(candidates,key=lambda v:v['distance_km']) if candidates else None
        except ProviderError:result['context_error']=True
    return result
