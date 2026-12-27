import asyncio
from datetime import datetime,timedelta
from sqlalchemy import select
import pytest
from backend.goldi.models import *
from backend.goldi.retention import *
from backend.goldi.tracking import sync_cache,route
from test_api import setup,login

def test_calendar_cutoff_and_inheritance(setup):
    app,c,secret,ids=setup;clock=datetime(2026,12,23,12)
    assert cutoff(1,clock)==datetime(2026,12,23)
    assert cutoff(365,clock)==datetime(2025,12,24)
    with app.state.DB() as db:
        v=db.get(Vehicle,ids['va']);save_rules(db,'tenant',ids['a'],{'gps_cache_days':40,'sensor_days':12});db.flush()
        save_rules(db,'vehicle',v.id,{'gps_cache_days':5,'sensor_days':None});db.flush()
        assert rules(db,v)['effective']==dict(gps_cache_days=5,teltonika_raw_days=365,sensor_days=12)

def test_rules_api_isolated_strict_and_atomic(setup):
    app,c,secret,ids=setup;login(c,secret)
    assert c.get('/api/customer/retention').json()==DEFAULTS
    for bad in (0,366,True,'20',1.5):assert c.put('/api/customer/retention',json={'sensor_days':bad}).status_code==422
    assert c.put('/api/customer/retention',json={'sensor_days':3}).status_code==200
    assert c.get(f"/api/vehicles/{ids['vb']}/tracking?start=2026-12-22&end=2026-12-23").status_code==404
    body={'name':'New','source':'gps_reference','labels':{},'retention':{'gps_cache_days':8}}
    r=c.put(f"/api/vehicles/{ids['va']}/configuration",json=body);assert r.status_code==200,r.text
    assert r.json()['retention']['effective']['gps_cache_days']==8
    assert r.json()['retention']['effective']['sensor_days']==3
    assert c.put(f"/api/vehicles/{ids['vb']}/configuration",json=body).status_code==404
    with app.state.DB() as db:assert customer_rules(db,ids['b'])==DEFAULTS

def test_cleanup_categories_receipts_and_no_resurrection(setup):
    app,c,secret,ids=setup;clock=datetime(2026,12,23,12)
    with app.state.DB() as db:
        v=db.get(Vehicle,ids['va']);d=db.get(Device,ids['da'])
        save_rules(db,'vehicle',v.id,{'gps_cache_days':2,'sensor_days':1,'teltonika_raw_days':3});db.flush()
        payload={'event_id':'old','time_valid':True,'measured_at':'2026-12-21T12:00:00Z','metrics':{'v':12},'events':[{'parameters':{'x':1}}],'status':{'source':'teltonika-direct'}}
        assert store_batch(db,d,payload,'teltonika',clock)==(False,True)
        batch=db.scalar(select(Batch));assert batch.payload['metrics']=={} and batch.payload['events']
        for days in (0,1,2,3):
            at=datetime(2026,12,23)-timedelta(days=days)
            db.add_all([TrackRecord(vehicle_id=v.id,source='gps',fingerprint=str(days),at=at,payload=['time',1,2,0,0,0,{'sensor':1}]),ProviderSensor(vehicle_id=v.id,fingerprint=str(days),at=at,metrics={'v':1}),RawPacket(vehicle_id=v.id,fingerprint=str(days),at=at,wire=b'raw'),CacheDay(vehicle_id=v.id,day=at)])
        db.commit()
    housekeeping(app.state.DB,clock)
    with app.state.DB() as db:
        assert len(list(db.scalars(select(TrackRecord))))==2
        assert len(list(db.scalars(select(ProviderSensor))))==1
        assert len(list(db.scalars(select(RawPacket))))==3
        assert len(list(db.scalars(select(CacheDay))))==2
        older=db.scalar(select(TrackRecord).where(TrackRecord.fingerprint=='1'));assert older.payload[6]=={}
    housekeeping(app.state.DB,clock+timedelta(days=3))
    with app.state.DB() as db:
        assert not db.scalar(select(Batch));d=db.get(Device,ids['da'])
        assert store_batch(db,d,payload,'teltonika',clock+timedelta(days=3))==(True,False)
        with pytest.raises(ValueError):store_batch(db,d,{**payload,'metrics':{'v':13}},'teltonika',clock+timedelta(days=3))
        assert store_batch(db,d,{**payload,'event_id':'another'},'teltonika',clock+timedelta(days=3))==(False,False)

def test_checkpointed_cache_and_gaps(setup):
    app,c,secret,ids=setup;clock=datetime(2026,12,23,12)
    class Provider:
        calls=[]
        async def messages(self,imei,start,end):
            self.calls.append((imei,start))
            if start.date()!=clock.date():return []
            return [[f'2026-12-23 {time}',48+delta,9,0,0,10,{'io10800':1100}] for time,delta in [('10:00:00',0),('10:01:00',.001),('11:00:00',.002)]]
    provider=Provider()
    result=asyncio.run(sync_cache(app.state.DB,provider,3,clock));assert result['days']==3
    # First vehicle consumes quota, including empty days; resume skips all completed days.
    result=asyncio.run(sync_cache(app.state.DB,provider,1,clock));assert result['days']==1
    assert len({start for imei,start in provider.calls if imei=='111111111111111'})==4
    with app.state.DB() as db:
        v=db.get(Vehicle,ids['va']);data=route(db,v,clock-timedelta(days=3),clock,clock)
        assert data['points']==3 and len(data['segments'])==2
        assert .1<data['distance_km']<.2
        assert data['unconfirmed_points']==3
        assert len(list(db.scalars(select(ProviderSensor).where(ProviderSensor.vehicle_id==v.id))))==3
        save_rules(db,'vehicle',v.id,{'gps_cache_days':1});db.flush()
        data=route(db,v,clock-timedelta(days=3),clock,clock);assert data['coverage']['expected_days']==1

def test_tracking_rejects_bad_ranges(setup):
    app,c,secret,ids=setup;login(c,secret);path=f"/api/vehicles/{ids['va']}/tracking"
    for params in ({'start':'bad','end':'bad'},{'start':'2020-01-01','end':'2020-01-02'},{'start':'2026-12-23','end':'2026-12-22'}):assert c.get(path,params=params).status_code==422

def test_hybrid_positions_do_not_double_count_the_same_journey(setup):
    app,c,secret,ids=setup;clock=datetime(2026,12,23,12)
    with app.state.DB() as db:
        v=db.get(Vehicle,ids['va']);v.source='hybrid'
        for source in ('gps','teltonika'):
            for i in range(2):db.add(TrackRecord(vehicle_id=v.id,source=source,fingerprint=source+str(i),at=clock-timedelta(minutes=2-i),lat=48+i*.001,lng=9,speed=7,gps_valid=True))
        db.flush();data=route(db,v,clock-timedelta(hours=1),clock,clock)
        assert data['points']==2 and len(data['segments'])==1
        assert .1<data['distance_km']<.2
        assert all(p['source']=='gps' for p in data['segments'][0])
