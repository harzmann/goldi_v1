"""Optional Codec8/8E ingress. Not enabled or published in the GPS-reference pilot.
Bind to loopback/private VPN only; an IMEI is an identifier, not authentication.
"""
import asyncio,hashlib,ipaddress,os,struct
from datetime import datetime,timezone
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from .app import create_app
from .models import Device,Vehicle,Batch,now
from .provider import metrics

def crc16(data):
    value=0
    for byte in data:
        value^=byte
        for _ in range(8):value=(value>>1)^0xA001 if value&1 else value>>1
    return value

class Cursor:
    def __init__(self,data):self.data=data;self.pos=0
    def take(self,n):
        if n<0 or self.pos+n>len(self.data):raise ValueError('Truncated AVL')
        value=self.data[self.pos:self.pos+n];self.pos+=n;return value
    def uint(self,n):return int.from_bytes(self.take(n),'big')

def decode(packet):
    if len(packet)<15 or packet[:4]!=bytes(4):raise ValueError('Invalid preamble')
    size=int.from_bytes(packet[4:8],'big')
    if size>65536 or size!=len(packet)-12:raise ValueError('Invalid length')
    body=packet[8:-4]
    if int.from_bytes(packet[-4:],'big')!=crc16(body):raise ValueError('Invalid CRC')
    c=Cursor(body);codec=c.uint(1)
    if codec not in (8,0x8e):raise ValueError('Unsupported codec')
    count=c.uint(1)
    if not 1<=count<=128:raise ValueError('Invalid count')
    width=2 if codec==0x8e else 1;records=[]
    for _ in range(count):
        start=c.pos;timestamp=c.uint(8);priority=c.uint(1)
        lng,lat,alt,angle,sat,speed=struct.unpack('>iihHBH',c.take(15))
        if abs(lng)>1800000000 or abs(lat)>900000000:raise ValueError('Invalid coordinates')
        event=c.uint(width);total=c.uint(width);params={}
        for size in (1,2,4,8):
            n=c.uint(width)
            if n>256:raise ValueError('Too many IO elements')
            for _ in range(n):
                identifier=c.uint(width);value=c.uint(size)
                if identifier in params:raise ValueError('Duplicate IO element')
                params[identifier]=value
        if codec==0x8e:
            n=c.uint(2)
            if n>256:raise ValueError('Too many variable IO elements')
            for _ in range(n):
                identifier=c.uint(2);length=c.uint(2)
                if identifier in params or length>4096:raise ValueError('Invalid variable IO')
                params[identifier]=c.take(length).hex()
        if len(params)!=total:raise ValueError('IO count mismatch')
        # Native EYE temperature fields are signed int16, unlike generic IO values.
        for key in range(10800,10804):
            if key in params and params[key]&0x8000:params[key]-=65536
        records.append(dict(event_id='avl-'+hashlib.sha256(body[start:c.pos]).hexdigest(),version=1,
            measured_at=datetime.fromtimestamp(timestamp/1000,timezone.utc).isoformat(),time_valid=True,uptime_ms=0,
            metrics={},events=[{'type':'tracker','event_io':event,'priority':priority,'parameters':{'io'+str(k):v for k,v in params.items()},
                'position':{'lat':lat/1e7,'lng':lng/1e7,'altitude':alt,'angle':angle,'satellites':sat,'speed':speed,'valid':sat>0}}],status={'source':'teltonika-direct','codec':codec}))
    if c.uint(1)!=count or c.pos!=len(body):raise ValueError('Final count mismatch')
    return records

async def serve():
    app=create_app();DB=app.state.DB
    host=os.getenv('GOLDI_TRACKER_BIND','127.0.0.1');port=int(os.getenv('GOLDI_TRACKER_PORT','5027'))
    allowed=[ipaddress.ip_network(x.strip()) for x in os.getenv('GOLDI_TRACKER_ALLOWED_NETWORKS','127.0.0.1/32,::1/128').split(',')]
    # Refuse public interface bindings; the service is intended behind a private VPN gateway.
    if not ipaddress.ip_address(host).is_private:raise RuntimeError('Use a private VPN interface')
    async def client(reader,writer):
        try:
            remote=ipaddress.ip_address(writer.get_extra_info('peername')[0])
            if not any(remote in network for network in allowed):return
            async def read(n):return await asyncio.wait_for(reader.readexactly(n),60)
            if int.from_bytes(await read(2),'big')!=15:return
            imei=(await read(15)).decode('ascii')
            if not imei.isdecimal():return
            with DB() as db:
                vehicle=db.scalar(select(Vehicle).where(Vehicle.imei==imei,Vehicle.source.in_(['direct','hybrid'])))
                device=db.scalar(select(Device).where(Device.vehicle_id==vehicle.id,Device.name=='Teltonika direct')) if vehicle else None
                if not device:return
                device_id=device.id;mapping=vehicle.mapping
            writer.write(b'\x01');await writer.drain()
            while True:
                header=await read(8);size=int.from_bytes(header[4:],'big')
                if header[:4]!=bytes(4) or not 1<=size<=65536:return
                wire=header+await read(size+4);records=decode(wire)
                with DB() as db:
                    from .retention import store_batch,rules,cutoff,batch_at,fingerprint
                    from .tracking import coordinates
                    from .models import RawPacket,TrackRecord
                    d=db.get(Device,device_id);v=db.get(Vehicle,d.vehicle_id);policy=rules(db,v)['effective']
                    for record in records:
                        record['metrics']=metrics(record['events'][0]['parameters'],mapping)
                        store_batch(db,d,record,'teltonika')
                        at=batch_at(record,now());fp=fingerprint(record)
                        if at>=cutoff(policy['teltonika_raw_days']) and not db.scalar(select(TrackRecord.id).where(TrackRecord.vehicle_id==v.id,TrackRecord.source=='teltonika',TrackRecord.fingerprint==fp)):
                            pos=record['events'][0]['position'];lat,lng=coordinates(pos['lat'],pos['lng'])
                            db.add(TrackRecord(vehicle_id=v.id,source='teltonika',fingerprint=fp,at=at,lat=lat,lng=lng,speed=pos['speed'],gps_valid=pos['valid'],payload=[]))
                    # A wire frame is indivisible: do not archive frames containing expired records.
                    stamp=min(batch_at(r,now()) for r in records);wirehash=hashlib.sha256(wire).hexdigest()
                    if stamp>=cutoff(policy['teltonika_raw_days']) and not db.scalar(select(RawPacket.id).where(RawPacket.vehicle_id==v.id,RawPacket.fingerprint==wirehash)):
                        db.add(RawPacket(vehicle_id=v.id,at=stamp,fingerprint=wirehash,wire=wire))
                    d=db.get(Device,device_id);d.last_seen=now();db.commit()
                writer.write(len(records).to_bytes(4,'big'));await writer.drain()
        except (ValueError,UnicodeError,asyncio.TimeoutError,asyncio.IncompleteReadError,IntegrityError):pass
        finally:
            writer.close()
            try:await writer.wait_closed()
            except ConnectionError:pass
    server=await asyncio.start_server(client,host,port,limit=65548)
    async with server:await server.serve_forever()

if __name__=='__main__':asyncio.run(serve())
