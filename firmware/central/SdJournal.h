#pragma once
#include "SegmentJournal.h"
#include <limits>

// V2: fixed-size checkpoints and a paged index on SD. No per-record RAM directory.
// Store operations are serialized by the caller and must fsync before success.
namespace goldiSD {
using goldiJournal::get;using goldiJournal::put;using goldiJournal::checksum;
constexpr uint32_t MetaBytes=128,FileHeader=32,RecordHeader=24,IndexBytes=32,MaxRecord=8192;
enum class Error {None,IO,Full,Corrupt};
struct Entry {uint64_t sequence=0,segment=0;uint32_t offset=0,length=0,flags=0;};
struct State {
 uint64_t serial=0,head=1,next=1,firstSegment=1,lastSegment=1,ack=0,pending=0,lost=0,deleting=0;
 uint64_t transferEpoch=0,transferSequence=0,transferDestination=0;
 uint32_t tailBytes=FileHeader,segments=1024,indexCapacity=1048576,segmentBytes=1048576;
};
inline void encode(const State&s,uint8_t*b){
 memset(b,0,MetaBytes);put(b,0x324a4447,4);put(b+4,2,4);put(b+8,s.serial,8);
 put(b+16,s.segments,4);put(b+20,s.indexCapacity,4);put(b+24,s.segmentBytes,4);
 put(b+32,s.head,8);put(b+40,s.next,8);put(b+48,s.firstSegment,8);put(b+56,s.lastSegment,8);
 put(b+64,s.tailBytes,4);put(b+72,s.ack,8);put(b+80,s.pending,8);put(b+88,s.lost,8);put(b+96,s.deleting,8);
 put(b+104,s.transferEpoch,8);put(b+112,s.transferSequence,8);put(b+28,s.transferDestination,4);put(b+120,s.transferDestination>>32,4);put(b+124,checksum(b,124),4);
}
inline bool decode(const uint8_t*b,State&s){
 if(get(b,4)!=0x324a4447||get(b+4,4)!=2||get(b+124,4)!=checksum(b,124))return false;
 s.serial=get(b+8,8);s.segments=get(b+16,4);s.indexCapacity=get(b+20,4);s.segmentBytes=get(b+24,4);
 s.head=get(b+32,8);s.next=get(b+40,8);s.firstSegment=get(b+48,8);s.lastSegment=get(b+56,8);
 s.tailBytes=get(b+64,4);s.ack=get(b+72,8);s.pending=get(b+80,8);s.lost=get(b+88,8);s.deleting=get(b+96,8);
 s.transferEpoch=get(b+104,8);s.transferSequence=get(b+112,8);s.transferDestination=get(b+28,4)|(get(b+120,4)<<32);
 if(s.transferEpoch?(!s.transferSequence||!s.transferDestination||s.transferDestination>=s.next):(s.transferSequence||s.transferDestination))return false;
 return s.serial&&s.segments&&s.segments<=8192&&s.indexCapacity&&s.indexCapacity<=1048576&&s.segmentBytes>=FileHeader+RecordHeader+1&&s.segmentBytes<=1048576&&s.head&&s.head<=s.next&&s.next-s.head<=s.indexCapacity&&s.firstSegment&&s.firstSegment<=s.lastSegment&&s.tailBytes>=FileHeader&&s.tailBytes<=s.segmentBytes&&s.ack>=s.head-1&&s.ack<s.next&&s.pending<=s.next-s.head&&(!s.deleting||s.deleting<s.firstSegment);
}
inline void encodeIndex(const Entry&e,uint8_t*b){put(b,e.sequence,8);put(b+8,e.segment,8);put(b+16,e.offset,4);put(b+20,e.length,4);put(b+24,e.flags,4);put(b+28,checksum(b,28),4);}
inline bool decodeIndex(const uint8_t*b,Entry&e){
 if(get(b+28,4)!=checksum(b,28))return false;e={get(b,8),get(b+8,8),uint32_t(get(b+16,4)),uint32_t(get(b+20,4)),uint32_t(get(b+24,4))};
 return e.sequence&&e.segment&&e.offset>=FileHeader&&e.length&&e.length<=MaxRecord&&!(e.flags&~1u);
}
template<class Store> class Journal {
 Store& disk;State state;bool ready=false;Error problem=Error::None;uint64_t reserve=1048576;
 bool fail(Error e){problem=e;ready=false;return false;}
 bool io(){return fail(disk.full()?Error::Full:Error::IO);}
 bool commit(State next){
  if(state.serial==UINT64_MAX)return fail(Error::Corrupt);next.serial=state.serial+1;uint8_t b[MetaBytes];encode(next,b);
  if(!disk.writeMeta(unsigned(next.serial&1),b))return io();state=next;return true;
 }
 bool header(uint64_t gen,uint64_t& first){
  uint8_t b[FileHeader];if(!disk.readData(gen,0,b,sizeof b))return io();
  if(get(b,4)!=0x32464447||get(b+4,4)!=2||get(b+8,8)!=gen||get(b+28,4)!=checksum(b,28))return fail(Error::Corrupt);
  first=get(b+16,8);if(!first||first>state.next)return fail(Error::Corrupt);return true;
 }
 bool prepareTail(){
  if(state.tailBytes==FileHeader){
   uint8_t b[FileHeader]={};put(b,0x32464447,4);put(b+4,2,4);put(b+8,state.lastSegment,8);put(b+16,state.next,8);put(b+28,checksum(b,28),4);
   if(!disk.resetData(state.lastSegment,b,sizeof b))return io();return true;
  }
  uint64_t first;if(!header(state.lastSegment,first))return false;uint32_t size=disk.dataSize(state.lastSegment);
  if(size==UINT32_MAX)return io();if(size<state.tailBytes)return fail(Error::Corrupt);
  if(size>state.tailBytes&&!disk.truncateData(state.lastSegment,state.tailBytes))return io();return true;
 }
 bool finishDelete(){
  if(!state.deleting)return true;if(!disk.removeData(state.deleting))return io();State next=state;next.deleting=0;return commit(next);
 }
 bool repair(uint64_t gen){
  disk.beginIndexRepair();
  uint64_t seq;if(!header(gen,seq))return false;uint32_t end=gen==state.lastSegment?state.tailBytes:disk.dataSize(gen);
  if(end==UINT32_MAX)return io();if(end<FileHeader||end>state.segmentBytes)return fail(Error::Corrupt);
  uint32_t pos=FileHeader;uint8_t h[RecordHeader],chunk[256],idx[IndexBytes];
  while(pos<end){
   if(end-pos<RecordHeader||!disk.readData(gen,pos,h,sizeof h))return fail(Error::Corrupt);
   uint32_t n=get(h+4,4),flags=get(h+16,4);if(get(h,4)!=0x32524447||!n||n>MaxRecord||n>end-pos-RecordHeader||get(h+8,8)!=seq||seq>=state.next||(flags&~1u))return fail(Error::Corrupt);
   uint32_t crc=checksum(h,20);for(uint32_t off=0;off<n;){uint32_t take=std::min(uint32_t(sizeof chunk),n-off);if(!disk.readData(gen,pos+RecordHeader+off,chunk,take))return io();crc=checksum(chunk,take,crc);off+=take;}
   if(crc!=get(h+20,4))return fail(Error::Corrupt);Entry e{seq,gen,pos,n,flags};encodeIndex(e,idx);
   if(!disk.writeIndex((seq-1)%state.indexCapacity,idx))return io();pos+=RecordHeader+n;++seq;disk.yield();
  }
  if(!disk.finishIndexRepair())return io();return true;
 }
 bool locate(uint64_t seq,uint64_t& gen){
  uint64_t lo=state.firstSegment,hi=state.lastSegment;
  while(lo<hi){uint64_t mid=lo+(hi-lo+1)/2,first;if(!header(mid,first))return false;if(first<=seq)lo=mid;else hi=mid-1;}
  gen=lo;return true;
 }
 bool entry(uint64_t seq,Entry&e){
  if(seq<state.head||seq>=state.next)return false;uint8_t b[IndexBytes];
  auto valid=[&](){return disk.readIndex((seq-1)%state.indexCapacity,b)&&decodeIndex(b,e)&&e.sequence==seq&&e.segment>=state.firstSegment&&e.segment<=state.lastSegment;};
  if(valid())return true;uint64_t gen;if(!locate(seq,gen)||!repair(gen))return false;if(!valid())return fail(Error::Corrupt);return true;
 }
 bool retire(){
  if(state.head==state.next)return fail(Error::Full);
  uint64_t nextHead=state.next,nextGen=state.firstSegment+1;
  if(state.firstSegment<state.lastSegment){if(!header(nextGen,nextHead))return false;}
  if(nextHead<=state.head||nextHead>state.next)return fail(Error::Corrupt);
  uint64_t lost=0;for(uint64_t seq=std::max(state.head,state.ack+1);seq<nextHead;++seq){Entry e;if(!entry(seq,e))return false;if(!(e.flags&1))++lost;if((seq&63)==0)disk.yield();}
  if(lost>state.pending)return fail(Error::Corrupt);State next=state;next.head=nextHead;next.firstSegment=nextGen;next.ack=std::max(state.ack,nextHead-1);next.pending-=lost;next.lost+=lost;next.deleting=state.firstSegment;
  if(state.firstSegment==state.lastSegment){next.lastSegment=nextGen;next.tailBytes=FileHeader;}
  if(!commit(next)||!finishDelete())return false;return true;
 }
 bool rotate(){
  uint64_t oldTail=state.lastSegment;
  while(state.lastSegment-state.firstSegment+1>=state.segments){if(!retire())return false;if(state.lastSegment!=oldTail)return prepareTail();}
  if(state.lastSegment==UINT64_MAX)return fail(Error::Corrupt);State next=state;next.lastSegment++;next.tailBytes=FileHeader;
  return commit(next)&&prepareTail();
 }
 bool space(uint32_t needed){
  for(;;){uint64_t available=disk.freeBytes();if(available==UINT64_MAX)return io();
   if(available>=reserve+needed)return true;if(state.head==state.next)return fail(Error::Full);
   uint64_t old=state.lastSegment;if(!retire())return false;if(state.lastSegment!=old&&!prepareTail())return false;
  }
 }
public:
 explicit Journal(Store&d):disk(d){}
 bool begin(uint32_t segments=1024,uint32_t capacity=1048576,uint64_t reserveBytes=1048576,uint32_t segmentBytes=1048576){
  ready=false;problem=Error::None;reserve=reserveBytes;State a,b;uint8_t bytes[MetaBytes];
  if(!segments||segments>8192||!capacity||capacity>1048576||segmentBytes<FileHeader+RecordHeader+1||segmentBytes>1048576)return fail(Error::Corrupt);
  bool va=disk.readMeta(0,bytes)&&decode(bytes,a),vb=disk.readMeta(1,bytes)&&decode(bytes,b);
  if(!va&&!vb){
   if(disk.metaExists(0)||disk.metaExists(1)||!disk.pristine())return fail(Error::Corrupt);
   if(!segments||segments>8192||!capacity||capacity>1048576||segmentBytes<FileHeader+RecordHeader+1||segmentBytes>1048576)return fail(Error::Corrupt);
   state={};state.segments=segments;state.indexCapacity=capacity;state.segmentBytes=segmentBytes;
   uint64_t free=disk.freeBytes();if(free==UINT64_MAX)return io();if(free<reserve+65536)return fail(Error::Full);
   if(!commit(state)||!commit(state)||!prepareTail())return false;
  }else{
   state=va&&(!vb||a.serial>b.serial)?a:b;if(!finishDelete()||!prepareTail())return false;
   if(state.segments!=segments){State next=state;next.segments=segments;if(!commit(next))return false;}
  }
  ready=true;
  if(state.tailBytes>FileHeader){Entry e;if(!entry(state.next-1,e))return false;}
  return true;
 }
 bool append(const std::string&body,bool previouslyAcknowledged=false,uint64_t transferEpoch=0,uint64_t transferSequence=0){
  if(bool(transferEpoch)!=bool(transferSequence))return false;
  if(!ready||body.empty()||body.size()>MaxRecord||RecordHeader+body.size()>state.segmentBytes-FileHeader)return false;
  if(state.next==UINT64_MAX)return fail(Error::Corrupt);
  while(state.next-state.head>=state.indexCapacity||state.lastSegment-state.firstSegment+1>state.segments){uint64_t tail=state.lastSegment;if(!retire())return false;if(tail!=state.lastSegment&&!prepareTail())return false;}
  if(state.tailBytes+RecordHeader+body.size()>state.segmentBytes&&!rotate())return false;
  if(!space(uint32_t(body.size())+RecordHeader+16384))return false;
  uint8_t h[RecordHeader],idx[IndexBytes];put(h,0x32524447,4);put(h+4,body.size(),4);put(h+8,state.next,8);put(h+16,previouslyAcknowledged?1:0,4);put(h+20,checksum(reinterpret_cast<const uint8_t*>(body.data()),body.size(),checksum(h,20)),4);
  Entry e{state.next,state.lastSegment,state.tailBytes,uint32_t(body.size()),previouslyAcknowledged?1u:0u};encodeIndex(e,idx);
  if(!disk.appendData(e.segment,e.offset,h,sizeof h,reinterpret_cast<const uint8_t*>(body.data()),body.size())||!disk.writeIndex((e.sequence-1)%state.indexCapacity,idx))return io();
  State next=state;next.next++;next.tailBytes+=RecordHeader+body.size();if(!previouslyAcknowledged)next.pending++;if(!next.pending)next.ack=next.next-1;
  if(transferEpoch){next.transferEpoch=transferEpoch;next.transferSequence=transferSequence;next.transferDestination=e.sequence;}
  return commit(next);
 }
 bool read(uint64_t seq,std::string&body,bool&acknowledged){
  if(!ready)return false;Entry e;if(!entry(seq,e))return false;uint8_t h[RecordHeader];
  uint32_t end=e.segment==state.lastSegment?state.tailBytes:disk.dataSize(e.segment);
  if(end==UINT32_MAX)return io();if(e.offset>end||end-e.offset<RecordHeader||e.length>end-e.offset-RecordHeader)return fail(Error::Corrupt);
  if(!disk.readData(e.segment,e.offset,h,sizeof h))return io();
  if(get(h,4)!=0x32524447||get(h+4,4)!=e.length||get(h+8,8)!=seq||get(h+16,4)!=e.flags)return fail(Error::Corrupt);
  body.assign(e.length,'\0');if(!disk.readData(e.segment,e.offset+RecordHeader,reinterpret_cast<uint8_t*>(&body[0]),body.size()))return io();
  if(get(h+20,4)!=checksum(reinterpret_cast<const uint8_t*>(body.data()),body.size(),checksum(h,20)))return fail(Error::Corrupt);
  acknowledged=seq<=state.ack||(e.flags&1);return true;
 }
 bool nextPending(uint64_t&seq,std::string&body){
  if(!ready||!state.pending)return false;uint64_t candidate=std::max(state.head,state.ack+1);
  for(;candidate<state.next;++candidate){Entry e;if(!entry(candidate,e))return false;if(!(e.flags&1)){bool ack=false;seq=candidate;return read(seq,body,ack);}if((candidate&63)==0)disk.yield();}
  return fail(Error::Corrupt);
 }
 bool acknowledge(uint64_t seq){
  if(!ready)return false;if(seq<=state.ack)return true;if(seq>=state.next)return false;
  for(uint64_t n=std::max(state.head,state.ack+1);n<seq;++n){Entry e;if(!entry(n,e))return false;if(!(e.flags&1))return false;}
  Entry e;if(!entry(seq,e))return false;if(!state.pending||e.flags&1)return false;
  State next=state;next.ack=seq;--next.pending;if(!next.pending)next.ack=next.next-1;return commit(next);
 }
 bool matchesLast(const std::string&body){if(state.next==state.head)return false;std::string last;bool ack=false;return read(state.next-1,last,ack)&&last==body;}
 bool transferred(uint64_t epoch,uint64_t sequence)const{return epoch&&sequence&&state.transferEpoch==epoch&&state.transferSequence==sequence&&state.transferDestination>=state.head&&state.transferDestination<state.next;}
 const State& snapshot()const{return state;}
 Error error()const{return problem;}
 bool healthy()const{return ready;}
};
}
