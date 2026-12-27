#include "FlashJournal.h"
extern "C" {
#include "lfs.h"
}
#include <array>
#include <vector>
#include <string>
#include <cassert>
#include <iostream>
#include <algorithm>
using namespace goldiFlash;
struct PowerCut{};
struct Volume {
 std::vector<uint8_t> image; lfs_t fs{}; lfs_config cfg{};std::array<uint8_t,512> readBuf{},progBuf{};std::array<uint8_t,128> look{};
 Limits limits;bool crashed=false,mounted=false;int cuts=-1,mutations=0;
 explicit Volume(std::vector<uint8_t> bytes={},Limits lim=Mini):image(bytes.empty()?std::vector<uint8_t>(256*1024,0xff):std::move(bytes)),limits(lim){
  cfg.context=this;cfg.read=[](const lfs_config*c,lfs_block_t b,lfs_off_t o,void*p,lfs_size_t n){auto*v=(Volume*)c->context;assert(b<v->cfg.block_count&&o+n<=4096);memcpy(p,v->image.data()+b*4096+o,n);return 0;};
  cfg.prog=[](const lfs_config*c,lfs_block_t b,lfs_off_t o,const void*p,lfs_size_t n){auto*v=(Volume*)c->context;assert(b<v->cfg.block_count&&o+n<=4096);bool cut=v->mutations++==v->cuts;uint32_t take=cut?n/2:n;auto*src=(const uint8_t*)p;for(uint32_t i=0;i<take;++i){auto&old=v->image[b*4096+o+i];assert((old&src[i])==src[i]);old&=src[i];}if(cut){v->crashed=true;throw PowerCut{};}return 0;};
  cfg.erase=[](const lfs_config*c,lfs_block_t b){auto*v=(Volume*)c->context;assert(b<v->cfg.block_count);bool cut=v->mutations++==v->cuts;std::fill(v->image.begin()+b*4096,v->image.begin()+b*4096+(cut?2048:4096),0xff);if(cut){v->crashed=true;throw PowerCut{};}return 0;};
  cfg.sync=[](const lfs_config*c){auto*v=(Volume*)c->context;if(v->mutations++==v->cuts){v->crashed=true;throw PowerCut{};}return 0;};
  cfg.read_size=128;cfg.prog_size=128;cfg.block_size=4096;cfg.block_count=image.size()/4096;cfg.block_cycles=512;cfg.cache_size=512;cfg.lookahead_size=128;cfg.read_buffer=readBuf.data();cfg.prog_buffer=progBuf.data();cfg.lookahead_buffer=look.data();
 }
 void format(){assert(lfs_format(&fs,&cfg)==0);}
 void mount(){assert(lfs_mount(&fs,&cfg)==0);mounted=true;}
 ~Volume(){if(mounted)lfs_unmount(&fs);}
 uint32_t size(const char*p){lfs_info info;return lfs_stat(&fs,p,&info)==0?info.size:0;}
 uint64_t occupied(const char*const*p,size_t n){uint64_t used=0;for(size_t i=0;i<n;++i)used+=rounded(size(p[i]));return used;}
 bool admit(const char*path,uint32_t bytes,bool flash){
  const char* banks[]={"/fallback-a.bin","/fallback-b.bin","/fallback-pending.bin"};const char* tx[]={"/settings-restore.json","/settings-restore.json.tmp","/settings-backup.json","/settings-backup.json.tmp"};
  auto blocks=lfs_fs_size(&fs);assert(blocks>=0);return goldiFlash::admits(image.size()-blocks*4096,occupied(banks,3),occupied(tx,4),size(path),bytes,flash,limits);
 }
};
struct Handle {
 lfs_file_t file{};std::array<uint8_t,512> buf{};lfs_file_config cfg{};bool open=false;
 Handle(){cfg.buffer=buf.data();}
};
struct Store {
 Volume&v;Handle reader,writer;unsigned reading=3;bool fullError=false;uint32_t expected=0,written=0;
 explicit Store(Volume&vol):v(vol){}
 const char*path(unsigned i){return i==0?"/fallback-a.bin":i==1?"/fallback-b.bin":"/fallback-pending.bin";}
 bool full()const{return fullError;}
 void closeRead(){if(reader.open){if(!v.crashed)lfs_file_close(&v.fs,&reader.file);reader.open=false;}reading=3;}
 void close(){closeRead();if(writer.open){if(!v.crashed)lfs_file_close(&v.fs,&writer.file);writer.open=false;}}
 ~Store(){close();}
 bool exists(unsigned i){lfs_info info;return lfs_stat(&v.fs,path(i),&info)==0;}
 bool absent(unsigned i){lfs_info info;return lfs_stat(&v.fs,path(i),&info)==LFS_ERR_NOENT;}
 uint32_t size(unsigned i){return v.size(path(i));}
 bool read(unsigned i,uint32_t at,uint8_t*b,size_t n){if(!reader.open||reading!=i){closeRead();if(lfs_file_opencfg(&v.fs,&reader.file,path(i),LFS_O_RDONLY,&reader.cfg)<0)return false;reader.open=true;reading=i;}return lfs_file_seek(&v.fs,&reader.file,at,LFS_SEEK_SET)>=0&&lfs_file_read(&v.fs,&reader.file,b,n)==int(n);}
 bool discardPending(){close();int r=lfs_remove(&v.fs,path(2));return r==0||r==LFS_ERR_NOENT;}
 bool startSnapshot(unsigned target,uint32_t bytes){close();int r=lfs_remove(&v.fs,path(target));if(r!=0&&r!=LFS_ERR_NOENT)return false;if(!discardPending())return false;if(!v.admit(path(2),bytes,true)){fullError=true;return false;}if(lfs_file_opencfg(&v.fs,&writer.file,path(2),LFS_O_WRONLY|LFS_O_CREAT|LFS_O_TRUNC,&writer.cfg)<0)return false;writer.open=true;expected=bytes;written=0;return true;}
 bool writeSnapshot(const uint8_t*b,size_t n){if(n>expected-written)return false;auto r=lfs_file_write(&v.fs,&writer.file,b,n);if(r!=int(n)){fullError=r==LFS_ERR_NOSPC;return false;}written+=n;return true;}
 bool publishSnapshot(unsigned target){if(written!=expected||lfs_file_sync(&v.fs,&writer.file)!=0)return false;lfs_file_close(&v.fs,&writer.file);writer.open=false;closeRead();return lfs_rename(&v.fs,path(2),path(target))==0;}
 bool adoptPending(unsigned target){close();return lfs_rename(&v.fs,path(2),path(target))==0;}
 bool truncate(unsigned i,uint32_t bytes){close();if(lfs_file_opencfg(&v.fs,&writer.file,path(i),LFS_O_WRONLY,&writer.cfg)<0)return false;writer.open=true;bool ok=lfs_file_truncate(&v.fs,&writer.file,bytes)==0&&lfs_file_sync(&v.fs,&writer.file)==0;close();return ok;}
 bool append(unsigned i,uint32_t at,const uint8_t*h,size_t hn,const uint8_t*b,size_t n,const uint8_t*s,size_t sn){
  close();if(!v.admit(path(i),at+hn+n+sn,true)){fullError=true;return false;}if(lfs_file_opencfg(&v.fs,&writer.file,path(i),LFS_O_WRONLY,&writer.cfg)<0)return false;writer.open=true;
  bool ok=lfs_file_seek(&v.fs,&writer.file,at,LFS_SEEK_SET)>=0&&lfs_file_write(&v.fs,&writer.file,h,hn)==int(hn)&&lfs_file_write(&v.fs,&writer.file,b,n)==int(n)&&lfs_file_write(&v.fs,&writer.file,s,sn)==int(sn)&&lfs_file_sync(&v.fs,&writer.file)==0;close();return ok;
 }
};
bool writeTransaction(Volume&v,const char*path,const std::string&body,bool publish=true){
 std::string temp=std::string(path)+".tmp";if(!v.admit(temp.c_str(),body.size(),false))return false;Handle h;
 if(lfs_file_opencfg(&v.fs,&h.file,temp.c_str(),LFS_O_WRONLY|LFS_O_CREAT|LFS_O_TRUNC,&h.cfg)<0)return false;
 bool ok=lfs_file_write(&v.fs,&h.file,body.data(),body.size())==int(body.size())&&lfs_file_sync(&v.fs,&h.file)==0;lfs_file_close(&v.fs,&h.file);
 return ok&&(!publish||lfs_rename(&v.fs,temp.c_str(),path)==0);
}
std::string readTransaction(Volume&v,const char*path){Handle h;assert(lfs_file_opencfg(&v.fs,&h.file,path,LFS_O_RDONLY,&h.cfg)==0);std::string text(v.size(path),'\0');assert(lfs_file_read(&v.fs,&h.file,&text[0],text.size())==int(text.size()));lfs_file_close(&v.fs,&h.file);return text;}
std::string contents(Journal<Store>&j){
 const auto s=j.snapshot();std::string all=std::to_string(s.next)+":"+std::to_string(s.lost)+":"+std::to_string(s.dropped)+":"+std::to_string(s.moved)+":";
 for(uint64_t seq=s.next-s.count;seq<s.next;++seq){std::string body;bool ack=false;assert(j.read(seq,body,ack));all+=std::to_string(seq)+":"+(ack?"1":"0")+":"+std::to_string(body.size())+":"+body;}
 return all;
}
int main(){
 {Volume standard(std::vector<uint8_t>(0x7c0000,0xff),Standard);standard.format();standard.mount();Store sd(standard);Journal<Store> sj(sd,Standard);assert(sj.begin(456));
  for(int i=0;i<80;++i)assert(sj.push(std::string(8192,char(i+1))));assert(sj.snapshot().bytes==262144);
  assert(writeTransaction(standard,"/settings-restore.json",std::string(50000,'r')));assert(writeTransaction(standard,"/settings-restore.json",std::string(50000,'s'),false));
  sd.close();auto expected=contents(sj);sd.close();Volume recovered(standard.image,Standard);recovered.mount();Store rs(recovered);Journal<Store> rj(rs,Standard);assert(rj.begin(456)&&contents(rj)==expected);
 }

 Volume v;v.format();v.mount();Store d(v);Journal<Store> j(d,Mini);assert(j.begin(777));
 assert(writeTransaction(v,"/settings-restore.json",std::string(50000,'a')));
 assert(writeTransaction(v,"/settings-restore.json",std::string(50000,'b'),false));
 uint32_t peak=0;
 for(int i=0;i<900;++i){std::string sample="sample-"+std::to_string(i);sample.resize(100,'x');assert(j.push(sample));peak=std::max(peak,uint32_t(lfs_fs_size(&v.fs))*4096);}
 assert(j.snapshot().bytes>32000);assert(v.size("/settings-restore.json")==50000&&v.size("/settings-restore.json.tmp")==50000);assert(lfs_rename(&v.fs,"/settings-restore.json.tmp","/settings-restore.json")==0);
 assert(lfs_remove(&v.fs,"/settings-restore.json")==0);assert(writeTransaction(v,"/settings-backup.json",std::string(39999,'c')));assert(writeTransaction(v,"/settings-backup.json",std::string(39999,'d'),false));assert(lfs_remove(&v.fs,"/settings-backup.json.tmp")==0);
 assert(writeTransaction(v,"/settings-restore.json",std::string(50000,'e')));assert(!writeTransaction(v,"/settings-restore.json",std::string(50000,'f'),false));assert(v.size("/settings-backup.json")==39999);assert(lfs_remove(&v.fs,"/settings-backup.json")==0);assert(writeTransaction(v,"/settings-restore.json",std::string(50000,'f')));
 d.close();
 // Baseline for exhaustive interruption of an actual LittleFS bank compaction.
 Volume base;base.format();base.mount();Store bd(base);Journal<Store> bj(bd,Mini);assert(bj.begin(123));for(int i=0;i<4;++i)assert(bj.push(std::string(8192,char('a'+i))));while(bj.snapshot().end+Frame+8192+Seal<=Mini.bank)assert(bj.push(std::string(8192,'q')+std::string{}));
 assert(writeTransaction(base,"/settings-restore.json",std::string(50000,'r')));bd.close();auto baseline=base.image;
 int flashCuts=0,restoreCuts=0,deltaCuts=0;const auto before=contents(bj);std::string after;
 {Volume probe(baseline);probe.mount();Store pd(probe);Journal<Store> pj(pd,Mini);assert(pj.begin(123));probe.mutations=0;assert(pj.push(std::string(8192,'z')));flashCuts=probe.mutations;after=contents(pj);}
 for(int cut=0;cut<=flashCuts;++cut){Volume run(baseline);run.mount();{Store rd(run);Journal<Store> rj(rd,Mini);assert(rj.begin(123));run.mutations=0;run.cuts=cut;try{rj.push(std::string(8192,'z'));}catch(PowerCut&){}run.cuts=-1;}
  Volume recovered(run.image);recovered.mount();Store rs(recovered);Journal<Store> restored(rs,Mini);assert(restored.begin(123)&&restored.snapshot().bytes==32768&&restored.snapshot().count==4);auto actual=contents(restored);assert(actual==before||actual==after);assert(readTransaction(recovered,"/settings-restore.json")==std::string(50000,'r'));
 }
 // Delta append, persisted portal ACK and retirement must each recover to one exact state.
 for(int op=0;op<3;++op){
  auto apply=[&](Journal<Store>&j){auto head=j.snapshot().next-j.snapshot().count;return op==0?j.push("small-delta"):op==1?j.delivered(head):j.retire(head);};
  int mutations=0;std::string expected;
  {Volume probe(baseline);probe.mount();Store pd(probe);Journal<Store> pj(pd,Mini);assert(pj.begin(123));probe.mutations=0;assert(apply(pj));mutations=probe.mutations;expected=contents(pj);}
  for(int cut=0;cut<=mutations;++cut){Volume run(baseline);run.mount();{Store rd(run);Journal<Store> rj(rd,Mini);assert(rj.begin(123));run.mutations=0;run.cuts=cut;try{apply(rj);}catch(PowerCut&){}run.cuts=-1;}
   Volume recovered(run.image);recovered.mount();Store rs(recovered);Journal<Store> restored(rs,Mini);assert(restored.begin(123));auto actual=contents(restored);assert(actual==before||actual==expected);++deltaCuts;
  }
 }
 {Volume probe(baseline);probe.mount();probe.mutations=0;assert(writeTransaction(probe,"/settings-restore.json",std::string(50000,'s')));restoreCuts=probe.mutations;}
 for(int cut=0;cut<=restoreCuts;++cut){Volume run(baseline);run.mount();run.mutations=0;run.cuts=cut;try{writeTransaction(run,"/settings-restore.json",std::string(50000,'s'));}catch(PowerCut&){}run.cuts=-1;
  Volume recovered(run.image);recovered.mount();lfs_remove(&recovered.fs,"/settings-restore.json.tmp");Store rs(recovered);Journal<Store> restored(rs,Mini);assert(restored.begin(123)&&restored.snapshot().bytes==32768);auto text=readTransaction(recovered,"/settings-restore.json");assert(text==std::string(50000,'r')||text==std::string(50000,'s'));
 }
 std::cout<<"LittleFS 2.11 / 256 KiB: peak reachable "<<peak<<" bytes; Flash mutation cutpoints="<<flashCuts+1<<"; delta/ACK/retire cutpoints="<<deltaCuts<<"; Restore mutation cutpoints="<<restoreCuts+1<<"; exact payload/control states and atomic old/new restore preserved\n";
}
