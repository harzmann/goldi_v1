#include "SegmentJournal.h"
#include <cassert>
#include <map>
#include <random>
#include <iostream>
using namespace goldiJournal;
struct Disk{
 std::map<uint64_t,std::vector<uint8_t>> files,acks;State state;int cut=-1;bool failState=false,failRemove=false;
 bool loadState(State& value){value=state;return true;}
 bool saveState(const State& value){if(failState)return false;state=value;return true;}
 auto list(){std::vector<uint64_t> ids;for(const auto&p:files)ids.push_back(p.first);return ids;}
 uint32_t size(uint64_t id){return files.count(id)?files[id].size():0;}
 uint32_t ackSize(uint64_t id){return acks.count(id)?acks[id].size():0;}
 bool create(uint64_t id){return files.emplace(id,std::vector<uint8_t>{}).second;}
 bool readFrom(const std::map<uint64_t,std::vector<uint8_t>>& data,uint64_t id,uint32_t offset,uint8_t*out,size_t n){auto it=data.find(id);if(it==data.end()||offset+n>it->second.size())return false;memcpy(out,it->second.data()+offset,n);return true;}
 bool read(uint64_t id,uint32_t off,uint8_t*out,size_t n){return readFrom(files,id,off,out,n);}
 bool readAck(uint64_t id,uint32_t off,uint8_t*out,size_t n){return readFrom(acks,id,off,out,n);}
 bool write(std::vector<uint8_t>& target,const uint8_t*p,size_t n){size_t written=cut<0?n:std::min(n,size_t(cut));target.insert(target.end(),p,p+written);if(cut>=0)cut-=written;return written==n;}
 bool append(uint64_t id,const uint8_t*p,size_t n){return write(files[id],p,n);}
 bool appendAck(uint64_t id,const uint8_t*p,size_t n){return write(acks[id],p,n);}
 bool truncateAck(uint64_t id,uint32_t n){acks[id].resize(n);return true;}
 bool remove(uint64_t id){if(failRemove)return false;files.erase(id);acks.erase(id);return true;}
};
int main(){
 // A Mini can evict on the RAM index limit before its SD byte budget is exhausted.
 {Disk d;Journal<Disk> j(d,512,4,100,3);assert(j.begin());for(int n=0;n<3;++n)assert(j.append("small"));assert(j.acknowledge(1));assert(j.append("new"));assert(j.records().size()==1&&j.lost()==2);Journal<Disk> reboot(d,512,4,100,3);assert(reboot.begin()&&reboot.records().size()==1&&reboot.lost()==2);uint64_t id;assert(reboot.append("next",&id)&&id==5);}
 // Refuse an oversized on-card index rather than allocating beyond the Mini limit.
 {Disk d;Journal<Disk> old(d,512,4,100);assert(old.begin());for(int n=0;n<4;++n)assert(old.append("small"));Journal<Disk> mini(d,512,4,100,3);assert(!mini.begin()&&mini.records().size()==3);}
 {Disk d;Journal<Disk> j(d,128,3,100);assert(j.begin());uint64_t id;assert(j.append("first",&id)&&id==1);assert(j.acknowledge(id));assert(j.pending()==0&&j.records().size()==1);std::string value;assert(j.read(id,value)&&value=="first");Journal<Disk> reboot(d,128,3,100);assert(reboot.begin()&&reboot.pending()==0);assert(reboot.read(1,value)&&value=="first");}
 // A tiny three-segment ring repeatedly wraps, counting only unacknowledged loss.
 {Disk d;Journal<Disk> j(d,128,3,100);assert(j.begin());for(int n=0;n<100;++n){uint64_t id;assert(j.append(std::string(90,char('a'+n%26)),&id));if(n%2==0)assert(j.acknowledge(id));}assert(j.records().size()==3&&j.lost()==48);Journal<Disk> reboot(d,128,3,100);assert(reboot.begin());assert(reboot.lost()==48&&reboot.records().size()==3&&reboot.pending()==2);uint64_t id;assert(reboot.append("next",&id)&&id==101);}
 // All possible cuts in one record leave earlier data readable and allow recovery.
 for(int cut=0;cut<110;++cut){Disk d;Journal<Disk> j(d,128,3,100);assert(j.begin());assert(j.append("baseline"));d.cut=cut;bool complete=j.append(std::string(90,'x'));d.cut=-1;Journal<Disk> reboot(d,128,3,100);assert(reboot.begin());std::string value;assert(reboot.read(1,value)&&value=="baseline");assert(reboot.records().size()==(complete?2u:1u));assert(reboot.append("after reboot"));}
 // A partial ACK never falsely acknowledges data; later ACKs survive a reboot.
 for(int cut=0;cut<12;++cut){Disk d;Journal<Disk> j(d,128,3,100);assert(j.begin()&&j.append("value"));d.cut=cut;assert(!j.acknowledge(1));d.cut=-1;assert(j.pending()==1);assert(j.acknowledge(1));Journal<Disk> reboot(d,128,3,100);assert(reboot.begin()&&reboot.pending()==0);}
 {Disk d;Journal<Disk> j(d,128,3,100);assert(j.begin()&&j.append("value"));d.acks[1]={1,2,3,4,5};Journal<Disk> reboot(d,128,3,100);assert(reboot.begin()&&reboot.pending()==1);assert(reboot.acknowledge(1));Journal<Disk> again(d,128,3,100);assert(again.begin()&&again.pending()==0);}
 // Failure to persist eviction must not delete existing data.
 {Disk d;Journal<Disk> j(d,128,2,100);assert(j.begin()&&j.append(std::string(90,'a'))&&j.append(std::string(90,'b')));d.failState=true;assert(!j.append(std::string(90,'c'))&&j.lost()==0&&d.files.size()==2);}
 // Reset after eviction intent but before deletion cannot resurrect/double-count it.
 {Disk d;Journal<Disk> j(d,128,2,100);assert(j.begin()&&j.append(std::string(90,'a'))&&j.append(std::string(90,'b')));d.failRemove=true;assert(!j.append(std::string(90,'c')));assert(d.state.lost==1&&j.pending()==1);d.failRemove=false;Journal<Disk> reboot(d,128,2,100);assert(reboot.begin()&&reboot.lost()==1&&reboot.records().size()==1);assert(reboot.append(std::string(90,'d')));Journal<Disk> again(d,128,2,100);assert(again.begin()&&again.lost()==1);}
 // Corrupt segment does not block a healthy later segment.
 {Disk d;Journal<Disk> j(d,128,3,100);assert(j.begin()&&j.append(std::string(90,'a'))&&j.append(std::string(90,'b')));d.files[1][25]^=1;Journal<Disk> reboot(d,128,3,100);assert(reboot.begin()&&reboot.corrupt()==1&&reboot.pending()==1);std::string value;assert(reboot.read(2,value)&&value==std::string(90,'b'));}
 {Disk d;Journal<Disk> j(d,128,3,100);assert(j.begin()&&j.append("value"));d.files[1][8]^=0x40;Journal<Disk> reboot(d,128,3,100);assert(reboot.begin()&&reboot.corrupt()==1&&reboot.records().empty());}
 // Random append/ACK/reboot operations preserve order, bounds, and immutable bodies.
 {Disk d;std::mt19937 rng(123);for(int cycle=0;cycle<100;++cycle){Journal<Disk> j(d,512,4,100);assert(j.begin());for(int n=0;n<30;++n){uint64_t id;std::string value(1+rng()%100,char('a'+rng()%26));assert(j.append(value,&id));std::string stored;assert(j.read(id,stored)&&stored==value);if(rng()%2)assert(j.acknowledge(id));}assert(d.files.size()<=4);uint64_t prev=0;for(auto&e:j.records()){assert(e.sequence>prev);prev=e.sequence;}}}
 std::cout<<"Journal: wrap, ACK persistence, write cuts, corruption and randomized reboot checks passed\n";
}
