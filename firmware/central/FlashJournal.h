#pragma once
#include "SegmentJournal.h"
#include "InternalBudget.h"
#include <memory>
#include <new>
namespace goldiFlash {
using goldiJournal::get;using goldiJournal::put;using goldiJournal::checksum;
constexpr uint32_t Header=96,Frame=24,Footer=32,Seal=8,MaxPayload=8192;
enum class Error {None,IO,Full,Corrupt,Memory};
struct Entry{uint64_t sequence=0;uint32_t offset=0,length=0,hash=0;bool delivered=false;};
struct State{uint64_t generation=0,epoch=0,next=1,lost=0,dropped=0,moved=0;uint32_t count=0,bytes=0,end=0;unsigned slot=0;};
// Store provides three files: slots 0/1 and an uncommitted pending snapshot (2).
// Only bounded descriptors live in RAM; allocation happens after PSRAM setup.
template<class Store> class Journal {
 Store& disk;Limits limits;std::unique_ptr<Entry[]> entries;State state;bool ready=false;Error problem=Error::None;
 bool fail(Error e){ready=false;problem=e;return false;}
 bool io(){return fail(disk.full()?Error::Full:Error::IO);}
 static void frame(uint8_t*h,uint8_t op,bool ack,uint64_t seq,uint32_t len){memset(h,0,Frame);put(h,0x31465247,4);h[4]=op;h[5]=ack;put(h+8,seq,8);put(h+16,len,4);}
 bool bodyCRC(unsigned slot,uint32_t pos,const uint8_t*h,uint32_t n,uint32_t&hash){
  uint8_t b[256];uint32_t crc=checksum(h,20);hash=0;
  for(uint32_t off=0;off<n;){uint32_t take=std::min(uint32_t(sizeof b),n-off);if(!disk.read(slot,pos+Frame+off,b,take))return false;crc=checksum(b,take,crc);hash=checksum(b,take,hash);off+=take;}
  return crc==get(h+20,4);
 }
 bool scan(unsigned slot,State&s,bool fill,bool&tail){
  tail=false;uint32_t size=disk.size(slot);uint8_t h[Header];if(size<Header+Footer||size>limits.bank||!disk.read(slot,0,h,Header))return false;
  if(get(h,4)!=0x31424647||get(h+4,4)!=1||get(h+92,4)!=checksum(h,92)||get(h+56,4)!=limits.payload||get(h+60,4)!=limits.entries||get(h+72,4)!=limits.bank)return false;
  s={};s.generation=get(h+8,8);s.epoch=get(h+16,8);s.next=get(h+24,8);s.lost=get(h+32,8);s.dropped=get(h+40,8);s.moved=get(h+48,8);s.count=get(h+64,4);s.bytes=get(h+68,4);s.slot=get(h+76,4);
  if(!s.generation||!s.epoch||!s.next||s.count>limits.entries||s.bytes>limits.payload||s.count>=s.next||s.slot>1||(slot<2&&s.slot!=slot))return false;
  uint32_t pos=Header,total=0,whole=checksum(h,Header);uint64_t first=s.next-s.count;
  uint8_t f[Frame],chunk[256];
  for(uint32_t i=0;i<s.count;++i){
   if(pos>size||size-pos<Frame||!disk.read(slot,pos,f,Frame)||get(f,4)!=0x31465247||f[4]!=1||f[5]>1||get(f+8,8)!=first+i)return false;
   uint32_t n=get(f+16,4),hash=0;if(!n||n>MaxPayload||n>size-pos-Frame||!bodyCRC(slot,pos,f,n,hash))return false;
   if(fill)entries[i]={first+i,pos,n,hash,f[5]!=0};whole=checksum(f,Frame,whole);
   for(uint32_t off=0;off<n;){uint32_t take=std::min(uint32_t(sizeof chunk),n-off);if(!disk.read(slot,pos+Frame+off,chunk,take))return false;whole=checksum(chunk,take,whole);off+=take;}
   total+=n;pos+=Frame+n;
  }
  uint8_t footer[Footer];if(total!=s.bytes||pos>size||size-pos<Footer||!disk.read(slot,pos,footer,Footer)||get(footer,4)!=0x31434647||get(footer+8,8)!=s.generation||get(footer+16,8)!=s.next||get(footer+24,4)!=whole||get(footer+28,4)!=checksum(footer,28))return false;
  pos+=Footer;s.end=pos;
  while(pos<size){
   if(size-pos<Frame+Seal||!disk.read(slot,pos,f,Frame)){tail=true;break;}
   uint32_t n=get(f+16,4);uint64_t seq=get(f+8,8);uint8_t op=f[4],ack=f[5];
   if(get(f,4)!=0x31465247||op<1||op>3||ack>1||n>MaxPayload||n>size-pos-Frame-Seal||(op==1?!n:n!=0)){tail=true;break;}
   uint32_t hash=0;uint8_t seal[Seal];
   if(!bodyCRC(slot,pos,f,n,hash)||!disk.read(slot,pos+Frame+n,seal,Seal)||get(seal,4)!=0x314d4347||get(seal+4,4)!=get(f+20,4)){tail=true;break;}
   if(op==1){
    if(seq!=s.next||s.next==UINT64_MAX)return false;
    if(!fill){ // To replay eviction/ACK accounting exactly, descriptor state is needed.
     // Probe only validates snapshot. Full replay is performed after selecting the bank.
     s.end=size;return true;
    }
    while(s.count==limits.entries||s.bytes+n>limits.payload){if(!entries[0].delivered)++s.lost;++s.dropped;s.bytes-=entries[0].length;for(uint32_t j=1;j<s.count;++j)entries[j-1]=entries[j];--s.count;}
    entries[s.count++]={seq,pos,n,hash,ack!=0};s.bytes+=n;++s.next;
   }else if(fill){
    uint32_t i=0;while(i<s.count&&entries[i].sequence!=seq)++i;if(i==s.count)return false;
    if(op==2)entries[i].delivered=true;else{if(i!=0)return false;s.bytes-=entries[0].length;for(uint32_t j=1;j<s.count;++j)entries[j-1]=entries[j];--s.count;++s.moved;}
   }
   pos+=Frame+n+Seal;s.end=pos;
  }
  return true;
 }
 bool compact(uint8_t op,const std::string*body,uint64_t target,bool ack){
  if(state.generation==UINT64_MAX)return fail(Error::Corrupt);State next=state;next.generation++;next.slot=state.generation?1-state.slot:0;
  uint32_t drop=0,changed=UINT32_MAX;bool add=op==1;
  if(add){while(next.count-drop==limits.entries||next.bytes+body->size()>limits.payload){if(!entries[drop].delivered)++next.lost;++next.dropped;next.bytes-=entries[drop++].length;}next.bytes+=body->size();next.count=next.count-drop+1;++next.next;}
  if(op==2){for(uint32_t i=0;i<state.count;++i)if(entries[i].sequence==target)changed=i;}
  if(op==3){drop=1;next.bytes-=entries[0].length;--next.count;++next.moved;}
  uint8_t h[Header]={};put(h,0x31424647,4);put(h+4,1,4);put(h+8,next.generation,8);put(h+16,next.epoch,8);put(h+24,next.next,8);put(h+32,next.lost,8);put(h+40,next.dropped,8);put(h+48,next.moved,8);put(h+56,limits.payload,4);put(h+60,limits.entries,4);put(h+64,next.count,4);put(h+68,next.bytes,4);put(h+72,limits.bank,4);put(h+76,next.slot,4);put(h+92,checksum(h,92),4);
  for(uint32_t i=drop;i<state.count;++i){uint8_t old[Frame];uint32_t hash=0;if(!disk.read(state.slot,entries[i].offset,old,Frame)||!bodyCRC(state.slot,entries[i].offset,old,entries[i].length,hash))return fail(Error::Corrupt);}
  uint32_t expected=Header+Footer+next.count*Frame+next.bytes;
  if(expected>limits.bank)return fail(Error::Full);
  if(!disk.startSnapshot(next.slot,expected))return io();uint32_t whole=checksum(h,Header),pos=Header;if(!disk.writeSnapshot(h,Header))return io();
  uint8_t f[Frame],chunk[256];
  for(uint32_t i=drop;i<state.count;++i){
   const Entry&e=entries[i];uint8_t old[Frame];uint32_t hash=0;if(!disk.read(state.slot,e.offset,old,Frame)||!bodyCRC(state.slot,e.offset,old,e.length,hash))return fail(Error::Corrupt);
   frame(f,1,i==changed?true:e.delivered,e.sequence,e.length);uint32_t crc=checksum(f,20);
   for(uint32_t off=0;off<e.length;){uint32_t n=std::min(uint32_t(sizeof chunk),e.length-off);if(!disk.read(state.slot,e.offset+Frame+off,chunk,n))return io();crc=checksum(chunk,n,crc);off+=n;}
   put(f+20,crc,4);if(!disk.writeSnapshot(f,Frame))return io();whole=checksum(f,Frame,whole);
   for(uint32_t off=0;off<e.length;){uint32_t n=std::min(uint32_t(sizeof chunk),e.length-off);if(!disk.read(state.slot,e.offset+Frame+off,chunk,n)||!disk.writeSnapshot(chunk,n))return io();whole=checksum(chunk,n,whole);off+=n;}
   pos+=Frame+e.length;
  }
  if(add){frame(f,1,ack,state.next,body->size());put(f+20,checksum(reinterpret_cast<const uint8_t*>(body->data()),body->size(),checksum(f,20)),4);if(!disk.writeSnapshot(f,Frame)||!disk.writeSnapshot(reinterpret_cast<const uint8_t*>(body->data()),body->size()))return io();whole=checksum(f,Frame,whole);whole=checksum(reinterpret_cast<const uint8_t*>(body->data()),body->size(),whole);pos+=Frame+body->size();}
  uint8_t footer[Footer]={};put(footer,0x31434647,4);put(footer+8,next.generation,8);put(footer+16,next.next,8);put(footer+24,whole,4);put(footer+28,checksum(footer,28),4);
  if(pos+Footer>limits.bank)return fail(Error::Full);
  if(!disk.writeSnapshot(footer,Footer)||!disk.publishSnapshot(next.slot))return io();
  uint32_t at=Header,out=0;for(uint32_t i=drop;i<state.count;++i){Entry e=entries[i];e.offset=at;if(i==changed)e.delivered=true;entries[out++]=e;at+=Frame+e.length;}
  if(add)entries[out++]={state.next,at,uint32_t(body->size()),checksum(reinterpret_cast<const uint8_t*>(body->data()),body->size()),ack};
  next.end=pos+Footer;state=next;return true;
 }
 bool operation(uint8_t op,uint64_t target,const std::string*body,bool ack){
  uint32_t n=body?body->size():0;if(state.end+Frame+n+Seal>limits.bank)return compact(op,body,target,ack);
  uint8_t h[Frame],seal[Seal];frame(h,op,ack,target,n);put(h+20,checksum(body?reinterpret_cast<const uint8_t*>(body->data()):nullptr,n,checksum(h,20)),4);put(seal,0x314d4347,4);put(seal+4,get(h+20,4),4);
  if(!disk.append(state.slot,state.end,h,Frame,body?reinterpret_cast<const uint8_t*>(body->data()):nullptr,n,seal,Seal)){
   // Reclaim the inactive bank before declaring shared-volume reservation pressure.
   if(disk.full())return compact(op,body,target,ack);return io();
  }
  uint32_t oldEnd=state.end;state.end+=Frame+n+Seal;
  if(op==1){while(state.count==limits.entries||state.bytes+n>limits.payload){if(!entries[0].delivered)++state.lost;++state.dropped;state.bytes-=entries[0].length;for(uint32_t i=1;i<state.count;++i)entries[i-1]=entries[i];--state.count;}entries[state.count++]={state.next++,oldEnd,n,checksum(reinterpret_cast<const uint8_t*>(body->data()),n),ack};state.bytes+=n;}
  if(op==2){for(uint32_t i=0;i<state.count;++i)if(entries[i].sequence==target)entries[i].delivered=true;}
  if(op==3){state.bytes-=entries[0].length;for(uint32_t i=1;i<state.count;++i)entries[i-1]=entries[i];--state.count;++state.moved;}
  return true;
 }
public:
 Journal(Store&d,Limits l):disk(d),limits(l){}
 bool begin(uint64_t newEpoch){
  ready=false;problem=Error::None;if(!entries){entries.reset(new(std::nothrow) Entry[limits.entries]);if(!entries)return fail(Error::Memory);}
  State candidates[3];bool valid[3]={},tail=false;int chosen=-1;uint64_t epoch=0;
  for(unsigned i=0;i<3;++i){valid[i]=scan(i,candidates[i],false,tail);if(valid[i]){if(epoch&&epoch!=candidates[i].epoch)return fail(Error::Corrupt);epoch=candidates[i].epoch;if(chosen<0||candidates[i].generation>candidates[chosen].generation)chosen=i;}}
  if(chosen<0){if(!disk.absent(0)||!disk.absent(1)||(disk.exists(2)&&disk.size(2)>Header+Footer))return fail(Error::Corrupt);if(!disk.discardPending())return io();state={};state.epoch=newEpoch?newEpoch:1;if(!compact(0,nullptr,0,false))return false;ready=true;return true;}
  State recovered;if(!scan(chosen,recovered,true,tail))return fail(Error::Corrupt);
  if(chosen==2&&!disk.adoptPending(recovered.slot))return io();
  if(chosen!=2&&!disk.discardPending())return io();
  state=recovered;if(tail||disk.size(state.slot)!=state.end){if(!disk.truncate(state.slot,state.end))return io();}
  ready=true;return true;
 }
 bool read(uint64_t seq,std::string&body,bool&ack){
  if(!ready)return false;for(uint32_t i=0;i<state.count;++i)if(entries[i].sequence==seq){auto&e=entries[i];uint8_t h[Frame];uint32_t hash=0;if(!disk.read(state.slot,e.offset,h,Frame)||!bodyCRC(state.slot,e.offset,h,e.length,hash))return fail(Error::Corrupt);body.assign(e.length,'\0');if(!disk.read(state.slot,e.offset+Frame,reinterpret_cast<uint8_t*>(&body[0]),e.length))return io();ack=e.delivered;return true;}return false;
 }
 bool push(const std::string&body,bool ack=false){
  if(!ready||body.empty()||body.size()>MaxPayload||body.size()>limits.payload)return false;if(state.next==UINT64_MAX)return fail(Error::Corrupt);
  uint32_t hash=checksum(reinterpret_cast<const uint8_t*>(body.data()),body.size());for(uint32_t i=0;i<state.count;++i)if(entries[i].hash==hash&&entries[i].length==body.size()){std::string old;bool sent=false;if(!read(entries[i].sequence,old,sent))return false;if(old==body)return !ack||sent||delivered(entries[i].sequence);}
  return operation(1,state.next,&body,ack);
 }
 bool delivered(uint64_t seq){if(!ready)return false;for(uint32_t i=0;i<state.count;++i)if(entries[i].sequence==seq)return entries[i].delivered||operation(2,seq,nullptr,false);return true;}
 bool retire(uint64_t seq){if(!ready)return false;if(!state.count)return seq<state.next;if(seq<entries[0].sequence)return true;if(entries[0].sequence!=seq)return false;return operation(3,seq,nullptr,false);}
 bool front(uint64_t&seq,std::string&body,bool&ack){if(!ready||!state.count)return false;seq=entries[0].sequence;return read(seq,body,ack);}
 bool nextPending(uint64_t&seq,std::string&body){if(!ready)return false;for(uint32_t i=0;i<state.count;++i)if(!entries[i].delivered){bool ack;seq=entries[i].sequence;return read(seq,body,ack);}return false;}
 uint32_t pending()const{uint32_t n=0;for(uint32_t i=0;i<state.count;++i)if(!entries[i].delivered)++n;return n;}
 const State&snapshot()const{return state;}
 Error error()const{return problem;}
 bool healthy()const{return ready;}
};
}
