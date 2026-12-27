#pragma once
#include "SdJournal.h"
#include <cerrno>
#include <cstdio>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

namespace goldiSD {
// POSIX VFS adapter; at most one data FD, one index FD, and a 512-byte index cache.
class FileStore {
 std::string root;uint64_t(*available)();void(*pause)();
 int dataFD=-1,indexFD=-1,lastError=0;uint64_t dataGen=0,indexPage=UINT64_MAX;
 bool writable=false,dirty=false,batch=false;uint32_t cacheSector=UINT32_MAX;size_t cacheSize=0;uint8_t cache[512];
 bool bad(int value=0){lastError=value?value:(errno?errno:EIO);return false;}
 bool closeIndex(){bool ok=true;if(indexFD>=0){if(dirty&&::fsync(indexFD)!=0)ok=bad();if(::close(indexFD)!=0&&ok)ok=bad();}indexFD=-1;indexPage=UINT64_MAX;dirty=false;writable=false;cacheSector=UINT32_MAX;return ok;}
 std::string metaPath(unsigned copy)const{return root+(copy?"/meta-b":"/meta-a");}
 std::string dataPath(uint64_t gen)const{char s[48];snprintf(s,sizeof s,"/segments/%016llx.dat",(unsigned long long)gen);return root+s;}
 std::string indexPath(uint64_t page)const{char s[32];snprintf(s,sizeof s,"/index/%04llx.idx",(unsigned long long)page);return root+s;}
 bool openData(uint64_t gen){if(dataFD>=0&&dataGen==gen)return true;if(dataFD>=0)::close(dataFD);dataFD=::open(dataPath(gen).c_str(),O_RDONLY);dataGen=gen;return dataFD>=0||bad();}
 bool openIndex(uint64_t page,bool write){
  if(indexFD>=0&&indexPage==page&&(!write||writable))return true;if(!closeIndex())return false;
  indexFD=::open(indexPath(page).c_str(),write?O_RDWR|O_CREAT:O_RDONLY,0600);indexPage=page;writable=write;return indexFD>=0||bad();
 }
 bool readAt(int fd,uint32_t offset,uint8_t*b,size_t n){if(::lseek(fd,offset,SEEK_SET)<0)return bad();size_t done=0;while(done<n){ssize_t k=::read(fd,b+done,n-done);if(k<0&&errno==EINTR)continue;if(k<=0)return bad(k==0?EIO:0);done+=k;}return true;}
 bool writeAll(int fd,const uint8_t*b,size_t n){size_t done=0;while(done<n){ssize_t k=::write(fd,b+done,n-done);if(k<0&&errno==EINTR)continue;if(k<=0)return bad(k==0?EIO:0);done+=k;}return true;}
 bool finish(int fd,bool ok){if(ok&&::fsync(fd)!=0)ok=bad();int saved=lastError;if(::close(fd)!=0&&ok)ok=bad();else if(!ok)lastError=saved;return ok;}
 bool directory(const std::string& path){struct stat s;if(::stat(path.c_str(),&s)==0)return S_ISDIR(s.st_mode)||bad(ENOTDIR);if(errno!=ENOENT)return bad();return ::mkdir(path.c_str(),0700)==0||bad();}
public:
 FileStore(const char*path,uint64_t(*freeFn)(),void(*yieldFn)()):root(path),available(freeFn),pause(yieldFn){}
 ~FileStore(){close();}
 void close(){if(dataFD>=0)::close(dataFD);dataFD=-1;closeIndex();batch=false;lastError=0;}
 bool prepare(){lastError=0;return directory(root)&&directory(root+"/segments")&&directory(root+"/index");}
 bool full()const{return lastError==ENOSPC||lastError==EDQUOT;}
 uint64_t freeBytes(){uint64_t n=available();if(n==UINT64_MAX)bad(EIO);return n;}
 void yield(){pause();}
 bool metaExists(unsigned n){struct stat s;return ::stat(metaPath(n).c_str(),&s)==0;}
 bool pristine(){
  // Called only for a journal without either checkpoint; never reinitialize old data.
  return emptyDirectory(root+"/segments")&&emptyDirectory(root+"/index");
 }
 bool emptyDirectory(const std::string& path);
 bool readMeta(unsigned n,uint8_t*b){int fd=::open(metaPath(n).c_str(),O_RDONLY);if(fd<0)return bad();bool ok=readAt(fd,0,b,MetaBytes);::close(fd);return ok;}
 bool writeMeta(unsigned n,const uint8_t*b){lastError=0;int fd=::open(metaPath(n).c_str(),O_WRONLY|O_CREAT,0600);if(fd<0)return bad();bool ok=writeAll(fd,b,MetaBytes);if(ok&&::ftruncate(fd,MetaBytes)!=0)ok=bad();return finish(fd,ok);}
 bool readData(uint64_t gen,uint32_t off,uint8_t*b,size_t n){lastError=0;return openData(gen)&&readAt(dataFD,off,b,n);}
 uint32_t dataSize(uint64_t gen){struct stat s;if(::stat(dataPath(gen).c_str(),&s)!=0){bad();return UINT32_MAX;}if(s.st_size<0||uint64_t(s.st_size)>UINT32_MAX){bad(EFBIG);return UINT32_MAX;}return uint32_t(s.st_size);}
 bool resetData(uint64_t gen,const uint8_t*b,size_t n){lastError=0;if(dataFD>=0&&dataGen==gen){::close(dataFD);dataFD=-1;}int fd=::open(dataPath(gen).c_str(),O_WRONLY|O_CREAT|O_TRUNC,0600);if(fd<0)return bad();return finish(fd,writeAll(fd,b,n));}
 bool appendData(uint64_t gen,uint32_t at,const uint8_t*h,size_t hn,const uint8_t*b,size_t n){lastError=0;int fd=::open(dataPath(gen).c_str(),O_WRONLY);if(fd<0)return bad();struct stat s;bool ok=::fstat(fd,&s)==0&&s.st_size==at;if(!ok)bad(EIO);if(ok&&::lseek(fd,at,SEEK_SET)<0)ok=bad();return finish(fd,ok&&writeAll(fd,h,hn)&&writeAll(fd,b,n));}
 bool truncateData(uint64_t gen,uint32_t n){lastError=0;int fd=::open(dataPath(gen).c_str(),O_WRONLY);if(fd<0)return bad();bool ok=::ftruncate(fd,n)==0;if(!ok)bad();return finish(fd,ok);}
 bool removeData(uint64_t gen){lastError=0;if(dataFD>=0&&dataGen==gen){::close(dataFD);dataFD=-1;}if(::unlink(dataPath(gen).c_str())==0||errno==ENOENT)return true;return bad();}
 bool readIndex(uint64_t slot,uint8_t*b){
  lastError=0;uint64_t page=slot/256;uint32_t offset=uint32_t(slot%256)*IndexBytes,sector=offset/sizeof cache;
  if(!openIndex(page,false))return false;
  if(cacheSector!=sector){if(::lseek(indexFD,sector*sizeof cache,SEEK_SET)<0)return bad();ssize_t n=::read(indexFD,cache,sizeof cache);if(n<0)return bad();cacheSize=n;cacheSector=sector;}
  uint32_t local=offset%sizeof cache;if(local+IndexBytes>cacheSize)return bad(EIO);memcpy(b,cache+local,IndexBytes);return true;
 }
 bool writeIndex(uint64_t slot,const uint8_t*b){
  lastError=0;uint32_t offset=uint32_t(slot%256)*IndexBytes;if(!openIndex(slot/256,true))return false;
  cacheSector=UINT32_MAX;if(::lseek(indexFD,offset,SEEK_SET)<0||!writeAll(indexFD,b,IndexBytes))return bad();dirty=true;
  if(!batch){if(::fsync(indexFD)!=0)return bad();dirty=false;}return true;
 }
 void beginIndexRepair(){batch=true;}
 bool finishIndexRepair(){batch=false;if(dirty){if(::fsync(indexFD)!=0)return bad();dirty=false;}return true;}
};
}
