#pragma once
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

// Storage-independent journal. Records are immutable; ACKs live in a separate log.
// Store operations must be durable before returning true. Callers serialize access.
namespace goldiJournal {
inline uint32_t checksum(const uint8_t* p, size_t n,uint32_t previous=0) {
  uint32_t crc=~previous;
  while(n--){crc^=*p++;for(int bit=0;bit<8;++bit)crc=(crc>>1)^(0xedb88320u&uint32_t(-int32_t(crc&1)));}
  return ~crc;
}
inline void put(uint8_t* p,uint64_t value,unsigned n){for(unsigned i=0;i<n;++i){p[i]=uint8_t(value);value>>=8;}}
inline uint64_t get(const uint8_t* p,unsigned n){uint64_t value=0;for(unsigned i=0;i<n;++i)value|=uint64_t(p[i])<<(8*i);return value;}
struct Entry{uint64_t sequence,segment;uint32_t offset,length;bool acknowledged=false;};
struct State{uint64_t evicted=0,lost=0,nextSequence=1;};
template<class Store> class Journal {
  Store& disk;
  uint32_t segmentBytes,maxSegments,maxRecord,maxEntries;
  uint64_t active=0,nextSequence=1;
  bool sealed=false,ready=false;
  State state;
  std::vector<uint64_t> segments;
  std::vector<Entry> entries;
  uint32_t corruptions=0;
  static constexpr uint32_t headerBytes=20,magic=0x314a4447;
  bool rotate(){
    while(segments.size()>=maxSegments||(maxEntries&&entries.size()>=maxEntries)){
      uint64_t oldest=segments.front(),lost=0;
      for(const auto& e:entries)if(e.segment==oldest&&!e.acknowledged)++lost;
      State next{oldest,state.lost+lost,nextSequence};
      // Commit eviction BEFORE deletion: a reset cannot double-count or resurrect it.
      if(!disk.saveState(next))return false;
      state=next;
      segments.erase(segments.begin());
      entries.erase(std::remove_if(entries.begin(),entries.end(),[&](const Entry&e){return e.segment==oldest;}),entries.end());
      if(!disk.remove(oldest)){ready=false;return false;}
    }
    uint64_t id=std::max(active,state.evicted)+1;
    if(!id||!disk.create(id))return false;
    active=id;sealed=false;segments.push_back(id);return true;
  }
public:
  Journal(Store& store,uint32_t bytes=32768,uint32_t count=192,uint32_t recordLimit=8192,uint32_t entryLimit=0):disk(store),segmentBytes(bytes),maxSegments(count),maxRecord(recordLimit),maxEntries(entryLimit){}
  bool begin(){
    ready=false;segments.clear();entries.clear();corruptions=0;active=0;sealed=false;
    if(!maxSegments||segmentBytes<headerBytes+maxRecord||!disk.loadState(state))return false;
    nextSequence=1;
    auto ids=disk.list();std::sort(ids.begin(),ids.end());
    for(uint64_t id:ids){
      active=std::max(active,id);
      if(id<=state.evicted){if(!disk.remove(id))return false;continue;}
      segments.push_back(id);uint32_t offset=0,size=disk.size(id);bool broken=false;
      if(segments.size()>maxSegments)return false;
      while(offset<size){
        uint8_t header[headerBytes];
        if(size-offset<headerBytes||!disk.read(id,offset,header,headerBytes)){broken=true;break;}
        uint32_t length=uint32_t(get(header+4,4));uint64_t seq=get(header+8,8);
        if(get(header,4)!=magic||!length||length>maxRecord||length>size-offset-headerBytes||seq<nextSequence){broken=true;break;}
        std::string body(length,'\0');
        if(!disk.read(id,offset+headerBytes,reinterpret_cast<uint8_t*>(&body[0]),length)||checksum(reinterpret_cast<const uint8_t*>(body.data()),length,checksum(header,16))!=get(header+16,4)){broken=true;break;}
        if(maxEntries&&entries.size()>=maxEntries)return false;
        entries.push_back({seq,id,offset,length,false});nextSequence=seq+1;offset+=headerBytes+length;
      }
      if(broken)++corruptions;
      sealed=broken||size>segmentBytes;
      // Invalid/torn ACK tails are ignored. Never infer an ACK from missing data.
      uint32_t ackSize=disk.ackSize(id);
      for(uint32_t pos=0;pos+12<=ackSize;pos+=12){
        uint8_t ack[12];if(!disk.readAck(id,pos,ack,12)||checksum(ack,8)!=get(ack+8,4))break;
        uint64_t seq=get(ack,8);
        for(auto& e:entries)if(e.segment==id&&e.sequence==seq){e.acknowledged=true;break;}
      }
      // A torn ACK tail must be truncated before appending, or later ACKs vanish.
      uint32_t good=0;for(;good+12<=ackSize;good+=12){uint8_t a[12];if(!disk.readAck(id,good,a,12)||checksum(a,8)!=get(a+8,4))break;}
      if(good!=ackSize&&!disk.truncateAck(id,good))return false;
    }
    if(segments.size()>maxSegments)return false;
    nextSequence=std::max(nextSequence,state.nextSequence);ready=true;return true;
  }
  bool append(const std::string& body,uint64_t* sequence=nullptr){
    if(!ready||body.empty()||body.size()>maxRecord)return false;
    if(!segments.empty()&&segments.front()<=state.evicted){ready=false;return false;}
    if(segments.empty()||sealed||(maxEntries&&entries.size()>=maxEntries)||disk.size(active)+headerBytes+body.size()>segmentBytes){if(!rotate())return false;}
    uint8_t header[headerBytes];put(header,magic,4);put(header+4,body.size(),4);put(header+8,nextSequence,8);put(header+16,checksum(reinterpret_cast<const uint8_t*>(body.data()),body.size(),checksum(header,16)),4);
    uint32_t offset=disk.size(active);
    if(!disk.append(active,header,headerBytes)||!disk.append(active,reinterpret_cast<const uint8_t*>(body.data()),body.size())){sealed=true;return false;}
    entries.push_back({nextSequence,active,offset,uint32_t(body.size()),false});if(sequence)*sequence=nextSequence;++nextSequence;return true;
  }
  bool read(uint64_t sequence,std::string& body)const{
    for(const auto& e:entries)if(e.sequence==sequence){
      body.assign(e.length,'\0');if(!disk.read(e.segment,e.offset+headerBytes,reinterpret_cast<uint8_t*>(&body[0]),e.length))return false;
      uint8_t h[headerBytes];return disk.read(e.segment,e.offset,h,headerBytes)&&checksum(reinterpret_cast<const uint8_t*>(body.data()),body.size(),checksum(h,16))==get(h+16,4);
    }return false;
  }
  bool acknowledge(uint64_t sequence){
    if(!ready)return false;
    for(auto& e:entries){
      if(e.sequence!=sequence)continue;
      if(e.acknowledged)return true;
      uint8_t ack[12];put(ack,sequence,8);put(ack+8,checksum(ack,8),4);
      uint32_t before=disk.ackSize(e.segment);
      if(!disk.appendAck(e.segment,ack,12)){
        if(!disk.truncateAck(e.segment,before))ready=false;
        return false;
      }
      e.acknowledged=true;return true;
    }
    return false;
  }
  bool contains(const std::string& body)const{std::string stored;for(const auto&e:entries)if(e.length==body.size()&&read(e.sequence,stored)&&stored==body)return true;return false;}
  const std::vector<Entry>& records()const{return entries;}
  uint64_t lost()const{return state.lost;}
  uint32_t corrupt()const{return corruptions;}
  size_t pending()const{size_t count=0;for(const auto&e:entries)if(!e.acknowledged)++count;return count;}
};
}
