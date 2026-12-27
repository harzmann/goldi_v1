#include "FlashJournal.h"
#include <map>
#include <vector>
#include <cassert>
#include <iostream>
using namespace goldiFlash;
struct Crash{};
struct Disk {
 std::map<unsigned,std::vector<uint8_t>> files;bool noSpace=false;int cut=-1,crashAt=-1,operations=0;
 void step(){if(operations++==crashAt)throw Crash{};}
 bool full()const{return noSpace;}
 bool exists(unsigned i){return files.count(i);}
 bool absent(unsigned i){return !exists(i);}
 uint32_t size(unsigned i){return exists(i)?files[i].size():0;}
 bool read(unsigned i,uint32_t at,uint8_t*b,size_t n){if(!exists(i)||at+n>files[i].size())return false;memcpy(b,files[i].data()+at,n);return true;}
 bool write(std::vector<uint8_t>&v,const uint8_t*b,size_t n){if(noSpace)return false;size_t take=cut<0?n:std::min(n,size_t(cut));v.insert(v.end(),b,b+take);if(cut>=0)cut-=take;step();return take==n;}
 bool startSnapshot(unsigned target,uint32_t){files.erase(target);step();files[2].clear();return true;}
 bool writeSnapshot(const uint8_t*b,size_t n){return write(files[2],b,n);}
 bool publishSnapshot(unsigned target){step();files[target]=std::move(files[2]);files.erase(2);step();return true;}
 bool adoptPending(unsigned target){files[target]=std::move(files[2]);files.erase(2);return true;}
 bool discardPending(){files.erase(2);return true;}
 bool truncate(unsigned i,uint32_t n){files[i].resize(n);step();return true;}
 bool append(unsigned i,uint32_t at,const uint8_t*h,size_t hn,const uint8_t*b,size_t n,const uint8_t*s,size_t sn){assert(files[i].size()==at);return write(files[i],h,hn)&&write(files[i],b,n)&&write(files[i],s,sn);}
};
constexpr Limits Small{512,8,1536,0};
int main(){
 {Disk d;Journal<Disk> j(d,Small);assert(j.begin(11));assert(j.push("one"));assert(j.push("two",true));assert(j.pending()==1);assert(j.push("one")&&j.snapshot().count==2);uint64_t seq;std::string body;bool ack;assert(j.front(seq,body,ack)&&seq==1&&body=="one"&&!ack);assert(j.delivered(1)&&j.pending()==0);Journal<Disk> boot(d,Small);assert(boot.begin(99)&&boot.snapshot().epoch==11&&boot.pending()==0);assert(boot.retire(1)&&boot.snapshot().moved==1);assert(boot.front(seq,body,ack)&&seq==2&&ack);}
 {Disk d;Journal<Disk> j(d,Small);assert(j.begin(1));for(int n=0;n<1000;++n){assert(j.push(std::string(100,char('a'+n%26))+std::to_string(n),n%2==0));assert(j.snapshot().bytes<=512&&j.snapshot().count<=8);}assert(j.snapshot().generation>1);Journal<Disk> boot(d,Small);assert(boot.begin(1));assert(boot.snapshot().lost==j.snapshot().lost&&boot.snapshot().dropped==j.snapshot().dropped);}
 for(int cut=0;cut<100;++cut){Disk d;Journal<Disk> j(d,Small);assert(j.begin(1)&&j.push("baseline"));d.cut=cut;bool done=j.push(std::string(40,'x'));d.cut=-1;Journal<Disk> boot(d,Small);assert(boot.begin(1));uint64_t seq;std::string body;bool ack;assert(boot.front(seq,body,ack)&&body=="baseline");assert(boot.snapshot().count==(done?2u:boot.snapshot().count));assert(boot.push("after reboot"));}
 // Crash at every stage of a bank rewrite: the old snapshot or the new one survives.
 for(int cut=0;cut<40;++cut){Disk d;Journal<Disk> j(d,Small);assert(j.begin(123));for(int n=0;n<10;++n)assert(j.push(std::string(90,'a')+std::to_string(n)));d.operations=0;d.crashAt=cut;try{for(int n=10;n<20;++n)j.push(std::string(90,'a')+std::to_string(n));}catch(Crash&){}d.crashAt=-1;Journal<Disk> boot(d,Small);assert(boot.begin(123));assert(boot.snapshot().bytes<=512&&boot.snapshot().count<=8&&boot.push("continue"));}
 for(int cut=0;cut<32;++cut){Disk d;Journal<Disk> j(d,Small);assert(j.begin(1)&&j.push("sample"));d.cut=cut;assert(!j.delivered(1));d.cut=-1;Journal<Disk> boot(d,Small);assert(boot.begin(1)&&boot.pending()==1);assert(boot.delivered(1));d.cut=cut;assert(!boot.retire(1));d.cut=-1;Journal<Disk> again(d,Small);assert(again.begin(1)&&again.snapshot().count==1&&again.pending()==0);}
 {Disk d;Journal<Disk> j(d,Mini);assert(j.begin(1));for(int n=0;n<4;++n)assert(j.push(std::string(8192,char('a'+n))));assert(j.snapshot().bytes==32768);assert(j.push(std::string(8192,'z'))&&j.snapshot().lost==1&&j.snapshot().bytes==32768);for(auto&p:d.files)assert(p.second.size()<=Mini.bank);}
 {Disk d;Journal<Disk> j(d,Standard);assert(j.begin(1));for(int n=0;n<32;++n)assert(j.push(std::string(8192,char('A'+n))));assert(j.snapshot().bytes==256*1024);}
 {Disk d;Journal<Disk> j(d,Small);assert(j.begin(1));d.files[0][0]^=1;Journal<Disk> boot(d,Small);assert(!boot.begin(1)&&boot.error()==Error::Corrupt&&d.files.count(0));}
 assert(admits(256*1024-8192,0,0,0,50000,false,Mini));
 assert(!admits(1000,96*1024,104*1024,0,100,false,Mini));
 std::cout<<"Flash journal: payload limits, deduplication, ACK/retire cuts, bank crashes and space admission passed\n";
}
