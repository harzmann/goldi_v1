#include "SdJournal.h"
#include "BoundedQueue.h"
#include "SdStore.h"
#include "FlashJournal.h"
#include "StorageHandoff.h"
#include <filesystem>
#include <sys/statvfs.h>
#include <cassert>
#include <map>
#include <iostream>
#include <stdexcept>
using namespace goldiSD;
struct Crash{};
struct Disk {
 std::map<unsigned,std::vector<uint8_t>> meta;
 std::map<uint64_t,std::vector<uint8_t>> data,index;
 uint64_t external=0,total=16*1024*1024;bool noSpace=false;int cutData=-1,cutIndex=-1,cutMeta=-1,crashAt=-1,operations=0,dataReads=0,indexReads=0;
 void after(){if(operations++==crashAt)throw Crash{};}
 bool full()const{return noSpace;}
 void yield(){}
 void beginIndexRepair(){}
 bool finishIndexRepair(){return !noSpace;}
 bool metaExists(unsigned n){return meta.count(n);}
 bool pristine(){return data.empty()&&index.empty();}
 bool readMeta(unsigned n,uint8_t*b){if(!meta.count(n)||meta[n].size()!=128)return false;memcpy(b,meta[n].data(),128);return true;}
 bool writeMeta(unsigned n,const uint8_t*b){int k=cutMeta<0?128:cutMeta;auto&v=meta[n];v.resize(128);memcpy(v.data(),b,k);after();return k==128;}
 bool readData(uint64_t n,uint32_t off,uint8_t*b,size_t k){++dataReads;auto it=data.find(n);if(it==data.end()||off+k>it->second.size())return false;memcpy(b,it->second.data()+off,k);return true;}
 uint32_t dataSize(uint64_t n){return data.count(n)?data[n].size():UINT32_MAX;}
 bool resetData(uint64_t n,const uint8_t*b,size_t k){if(noSpace)return false;data[n]=std::vector<uint8_t>(b,b+k);after();return true;}
 bool appendData(uint64_t n,uint32_t off,const uint8_t*h,size_t hn,const uint8_t*b,size_t bn){if(noSpace||data[n].size()!=off)return false;std::vector<uint8_t> v(h,h+hn);v.insert(v.end(),b,b+bn);size_t take=cutData<0?v.size():std::min(v.size(),size_t(cutData));data[n].insert(data[n].end(),v.begin(),v.begin()+take);after();return take==v.size();}
 bool truncateData(uint64_t n,uint32_t k){data[n].resize(k);after();return true;}
 bool removeData(uint64_t n){data.erase(n);after();return true;}
 bool readIndex(uint64_t n,uint8_t*b){++indexReads;if(!index.count(n)||index[n].size()!=32)return false;memcpy(b,index[n].data(),32);return true;}
 bool writeIndex(uint64_t n,const uint8_t*b){if(noSpace)return false;size_t k=cutIndex<0?32:cutIndex;auto&v=index[n];v.resize(32);memcpy(v.data(),b,k);after();return k==32;}
 uint64_t freeBytes(){uint64_t used=external+256;for(auto&p:data)used+=p.second.size();used+=index.size()*32;return used>=total?0:total-used;}
};
static_assert(sizeof(Journal<Disk>)<512,"Journal must not contain a per-record RAM index");
uint64_t realFree(){return 64*1024*1024;}
uint64_t quotaFree(){struct statvfs s;assert(statvfs("/quota",&s)==0);return uint64_t(s.f_bavail)*s.f_frsize;}
void realYield(){}
struct FlashDisk {
 std::map<unsigned,std::vector<uint8_t>> files;
 bool full()const{return false;}bool exists(unsigned i){return files.count(i);}bool absent(unsigned i){return !exists(i);}uint32_t size(unsigned i){return exists(i)?files[i].size():0;}
 bool read(unsigned i,uint32_t at,uint8_t*b,size_t n){if(!exists(i)||at+n>files[i].size())return false;memcpy(b,files[i].data()+at,n);return true;}
 bool startSnapshot(unsigned target,uint32_t){files.erase(target);files[2].clear();return true;}bool writeSnapshot(const uint8_t*b,size_t n){files[2].insert(files[2].end(),b,b+n);return true;}
 bool publishSnapshot(unsigned t){files[t]=std::move(files[2]);files.erase(2);return true;}bool adoptPending(unsigned t){return publishSnapshot(t);}bool discardPending(){files.erase(2);return true;}
 bool truncate(unsigned i,uint32_t n){files[i].resize(n);return true;}
 bool append(unsigned i,uint32_t at,const uint8_t*h,size_t hn,const uint8_t*b,size_t n,const uint8_t*s,size_t sn){assert(files[i].size()==at);files[i].insert(files[i].end(),h,h+hn);if(n)files[i].insert(files[i].end(),b,b+n);files[i].insert(files[i].end(),s,s+sn);return true;}
};
struct InterruptedRetire {
 goldiFlash::Journal<FlashDisk>& journal;
 const auto&snapshot()const{return journal.snapshot();}
 bool front(uint64_t&s,std::string&b,bool&a){return journal.front(s,b,a);}
 bool retire(uint64_t){return false;}
};
int main(){
 // SD accepted the copy, but reset/error prevented flash retirement. Normal SD
 // writes in between do not clear the proof; recovery must not append a duplicate.
 {FlashDisk fd;goldiFlash::Journal<FlashDisk> f(fd,{512,8,2048,0});assert(f.begin(123)&&f.push("copied once"));Disk d;Journal<Disk> sd(d);assert(sd.begin(4,100,0,512));InterruptedRetire interrupted{f};
  assert(goldiFlash::moveOldest(interrupted,sd)==goldiFlash::Handoff::FlashError);assert(sd.snapshot().next==2&&f.snapshot().count==1);assert(sd.append("normal SD sample"));
  Journal<Disk> bootSD(d);assert(bootSD.begin(4,100,0,512));goldiFlash::Journal<FlashDisk> bootFlash(fd,{512,8,2048,0});assert(bootFlash.begin(123));assert(goldiFlash::moveOldest(bootFlash,bootSD)==goldiFlash::Handoff::Moved&&bootSD.snapshot().next==3&&bootFlash.snapshot().count==0);
 }
 // Uncommitted SD metadata cannot retire a flash record. Retry after reboot copies once.
 {FlashDisk fd;goldiFlash::Journal<FlashDisk> f(fd,{512,8,2048,0});assert(f.begin(456)&&f.push("still in flash",true));Disk d;Journal<Disk> sd(d);assert(sd.begin(4,100,0,512));d.cutMeta=30;
  assert(goldiFlash::moveOldest(f,sd)==goldiFlash::Handoff::SDError&&f.snapshot().count==1);d.cutMeta=-1;Journal<Disk> bootSD(d);assert(bootSD.begin(4,100,0,512));assert(goldiFlash::moveOldest(f,bootSD)==goldiFlash::Handoff::Moved&&bootSD.snapshot().next==2&&bootSD.snapshot().pending==0);
 }
 // A proof for an SD record already evicted from the ring is not enough to discard flash.
 {FlashDisk fd;goldiFlash::Journal<FlashDisk> f(fd,{512,8,2048,0});assert(f.begin(789)&&f.push(std::string(90,'p')));Disk d;Journal<Disk> sd(d);assert(sd.begin(2,100,0,256));InterruptedRetire interrupted{f};assert(goldiFlash::moveOldest(interrupted,sd)==goldiFlash::Handoff::FlashError);for(int n=0;n<3;++n)assert(sd.append(std::string(90,'n')));assert(!sd.transferred(789,1));assert(goldiFlash::moveOldest(f,sd)==goldiFlash::Handoff::Moved&&f.snapshot().count==0);std::string body;bool ack;assert(sd.read(sd.snapshot().next-1,body,ack)&&body==std::string(90,'p'));
 }
 // A genuinely full POSIX filesystem: no deletion of the unrelated filler file.
 {FileStore d("/quota/journal",quotaFree,realYield);assert(d.prepare());Journal<FileStore> j(d);assert(j.begin(8,4096,0)&&j.append("one pending sample"));
  int fd=open("/quota/unrelated",O_WRONLY|O_CREAT,0600);assert(fd>=0);uint8_t block[4096]={};while(write(fd,block,sizeof block)>0){}assert(errno==ENOSPC);close(fd);struct stat before,after;assert(stat("/quota/unrelated",&before)==0);
  assert(!j.append("temporarily buffered")&&j.error()==Error::Full);assert(stat("/quota/unrelated",&after)==0&&before.st_size==after.st_size);assert(j.snapshot().lost==1);d.close();assert(unlink("/quota/unrelated")==0);Journal<FileStore> boot(d);assert(d.prepare()&&boot.begin(8,4096,0)&&boot.append("after freeing space"));
 }
 // Exercise the actual POSIX adapter, cached index pages, reboot, and index regeneration.
 {char root[]="/tmp/goldi-sd-XXXXXX";assert(mkdtemp(root));
  {FileStore d(root,realFree,realYield);assert(d.prepare());Journal<FileStore> j(d);assert(j.begin(8,8192,0));for(int n=0;n<600;++n)assert(j.append("real filesystem",n%2==0));assert(j.snapshot().pending==300);d.close();}
  std::filesystem::remove(std::string(root)+"/index/0001.idx");
  {FileStore d(root,realFree,realYield);assert(d.prepare());Journal<FileStore> j(d);assert(j.begin(8,8192,0));std::string body;bool ack;assert(j.read(300,body,ack)&&body=="real filesystem"&&!ack);uint64_t seq;assert(j.nextPending(seq,body)&&seq==2&&j.acknowledge(seq));}
  std::filesystem::remove_all(root);
 }
 {Disk d;Journal<Disk> j(d);assert(j.begin(4,100,0,512));assert(j.append("first"));assert(j.append("already sent",true));assert(j.append("third"));assert(j.snapshot().pending==2);uint64_t seq;std::string value;assert(j.nextPending(seq,value)&&seq==1&&value=="first");assert(!j.acknowledge(3));assert(j.acknowledge(1));assert(j.nextPending(seq,value)&&seq==3);assert(j.acknowledge(3)&&j.snapshot().pending==0);bool ack;assert(j.read(2,value,ack)&&ack);Journal<Disk> boot(d);assert(boot.begin(4,100,0,512)&&boot.snapshot().pending==0);}
 // The count limit is disk capacity, not a 4,096-entry RAM vector.
 {Disk d;Journal<Disk> j(d);assert(j.begin(16,20000,0,131072));for(int n=0;n<12000;++n)assert(j.append("x",n%2==0));assert(j.snapshot().next-j.snapshot().head==12000&&j.snapshot().pending==6000);d.dataReads=d.indexReads=0;Journal<Disk> boot(d);assert(boot.begin(16,20000,0,131072));assert(d.dataReads<=4&&d.indexReads<=2);bool ack;std::string body;assert(boot.read(11001,body,ack)&&body=="x"&&ack);}
 // Small disk index and data budgets both wrap; acknowledged origin records aren't lost uploads.
 {Disk d;Journal<Disk> j(d);assert(j.begin(3,8,0,512));for(int n=0;n<100;++n)assert(j.append(std::string(100,'a'),n%2==0));assert(j.snapshot().next-j.snapshot().head<=8&&d.data.size()<=3);assert(j.snapshot().lost+j.snapshot().pending==50);Journal<Disk> boot(d);assert(boot.begin(3,8,0,512)&&boot.snapshot().lost==j.snapshot().lost);}
 for(int kind=0;kind<3;++kind)for(int cut=0;cut<(kind==0?80:kind==1?33:129);++cut){
  Disk d;Journal<Disk> j(d);assert(j.begin(4,100,0,512)&&j.append("baseline"));if(kind==0)d.cutData=cut;if(kind==1)d.cutIndex=cut;if(kind==2)d.cutMeta=cut;
  bool done=j.append(std::string(40,'x'));d.cutData=d.cutIndex=d.cutMeta=-1;Journal<Disk> boot(d);assert(boot.begin(4,100,0,512));std::string body;bool ack;assert(boot.read(1,body,ack)&&body=="baseline"&&!ack);assert(boot.snapshot().next==(done?3u:2u));assert(boot.append("after reboot"));
 }
 // A reset at any durable step of rotation/eviction never resurrects retired records.
 for(int cut=0;cut<=128;++cut){Disk d;Journal<Disk> j(d);assert(j.begin(4,100,0,512)&&j.append("value"));d.cutMeta=cut;bool acked=j.acknowledge(1);d.cutMeta=-1;Journal<Disk> boot(d);assert(boot.begin(4,100,0,512));std::string body;bool ack=false;assert(boot.read(1,body,ack)&&ack==acked&&boot.snapshot().pending==(acked?0u:1u));}
 for(int cut=0;cut<16;++cut){Disk d;Journal<Disk> j(d);assert(j.begin(2,20,0,256));for(int n=0;n<4;++n)assert(j.append(std::string(80,'a')));d.operations=0;d.crashAt=cut;try{j.append(std::string(80,'b'));}catch(Crash&){}d.crashAt=-1;Journal<Disk> boot(d);assert(boot.begin(2,20,0,256));const auto&s=boot.snapshot();assert(s.pending+s.lost==s.next-1);assert(boot.append("continue"));}
 // Destroying the on-SD index can be repaired from committed data in one segment.
 {Disk d;Journal<Disk> j(d);assert(j.begin(4,100,0,512));for(int n=0;n<12;++n)assert(j.append("entry"));d.index.clear();std::string body;bool ack;assert(j.read(7,body,ack)&&body=="entry");d.data[1][32+RecordHeader]^=1;assert(!j.read(1,body,ack)&&j.error()==Error::Corrupt);assert(d.data.count(1));}
 // Foreign files fill the card: retire only our data; remain full if none can free enough.
 {Disk d;Journal<Disk> j(d);assert(j.begin(4,100,0,512));for(int n=0;n<12;++n)assert(j.append(std::string(100,'x')));d.external=d.total-18000;assert(j.append("new"));assert(j.snapshot().lost>0);d.external=d.total;assert(!j.append("cannot fit")&&j.error()==Error::Full);assert(d.external==d.total);}
 {Disk d;Journal<Disk> j(d);assert(j.begin(4,100,0,512)&&j.append("never erase"));d.meta[0][0]^=1;d.meta[1][0]^=1;Journal<Disk> boot(d);assert(!boot.begin(4,100,0,512)&&boot.error()==Error::Corrupt&&d.data.count(1));}
 {Buffer<3,12> q;assert(q.push("aaaa")&&q.push("bbbb")&&q.push("cccc"));q.items[0].inflight=true;q.items[1].delivered=true;assert(q.push("dddd"));assert(q.count==3&&q.bytes==12&&q.discarded==1&&q.lost==0&&q.items[0].body=="aaaa");assert(q.push("eeee")&&q.lost==1);}
 std::cout<<"SD journal: 12,000 records, bounded object, index repair, ACKs, full card, torn writes, eviction resets and RAM overflow passed\n";
}

