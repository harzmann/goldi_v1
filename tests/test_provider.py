from backend.goldi.provider import metrics

def test_eye_scaling_and_sentinels():
    result=metrics({'io10800':'1080','io10801':'25000','io10804':'57','io66':'12492'})
    assert result['eye.temperature.1']['value']==10.8
    assert result['eye.temperature.2']['value'] is None
    assert result['eye.humidity.1']['value']==57
    assert result['tracker.supply']['value']==12.492
    assert result['eye.humidity.2']['value'] is None

def test_location_validity_is_distinct_from_reported_coordinates():
    from backend.goldi.provider import location_from_row
    row=location_from_row({'lat':'48.007772','lng':'9.196907','loc_valid':'0','dt_tracker':'2026-12-23 01:00:00'})
    assert row['available'] is True and row['valid'] is False
    assert row['at']=='2026-12-23 01:00:00' and row['time_basis']=='tracker_record'
    assert location_from_row({'lat':'48','lng':'9','loc_valid':'1'})['valid'] is True
    for lat,lng in [('0','0'),('nan','9'),('91','9'),('48','181'),(None,'9'),('48','inf')]:
        bad=location_from_row({'lat':lat,'lng':lng,'loc_valid':'1'})
        assert bad['available'] is False and bad['lat'] is None and bad['valid'] is False

def test_batched_positions_ignore_unrequested_provider_objects():
    import asyncio
    from backend.goldi.provider import GPSProvider
    p=GPSProvider('https://example.test','test-key');commands=[]
    async def request(cmd):
        commands.append(cmd)
        return {'111111111111111':{'lat':'48','lng':'9','loc_valid':'1'},'999999999999999':{'lat':'50','lng':'10','loc_valid':'1'}}
    p.request=request
    r=asyncio.run(p.locations(['111111111111111']))
    assert commands==['OBJECT_GET_LOCATIONS,111111111111111'] and list(r)==['111111111111111']
