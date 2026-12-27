import struct,pytest
from backend.goldi.teltonika import decode,crc16

def packet(extended=True):
    width=2 if extended else 1
    u=lambda v:v.to_bytes(width,'big')
    record=(1735689600000).to_bytes(8,'big')+b'\x00'+struct.pack('>iihHBH',130000000,520000000,100,90,8,0)
    record+=u(0)+u(1)+u(0)+u(1)+u(10800 if extended else 66)+(1234).to_bytes(2,'big')+u(0)+u(0)
    if extended:record+=u(0)
    body=bytes([0x8e if extended else 8,1])+record+b'\x01'
    return bytes(4)+len(body).to_bytes(4,'big')+body+crc16(body).to_bytes(4,'big')

@pytest.mark.parametrize('extended',[True,False])
def test_record_decode_and_stable_identifier(extended):
    raw=packet(extended);a=decode(raw);b=decode(raw)
    assert a==b and len(a)==1
    assert a[0]['events'][0]['position']['lat']==52
    assert a[0]['events'][0]['parameters']['io10800' if extended else 'io66']==1234

def test_crc_length_and_truncation_rejected():
    raw=packet()
    for data in [raw[:-1],bytes([1])+raw[1:],raw[:-1]+bytes([raw[-1]^1])]:
        with pytest.raises(ValueError):decode(data)

def test_standard_crc_check():assert crc16(b'123456789')==0xbb3d
