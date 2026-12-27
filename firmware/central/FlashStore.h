#pragma once
#include "InternalStorage.h"
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <cerrno>
namespace goldiFlash {
// Every caller holds InternalFsGuard. SDK LittleFS maps fsync to lfs_file_sync.
class FileStore {
 int reader=-1,writer=-1,lastError=0;unsigned reading=3;uint32_t expected=0,written=0;
 const char*name(unsigned s)const{return s==0?"/fallback-a.bin":s==1?"/fallback-b.bin":"/fallback-pending.bin";}
 String path(unsigned s)const{return String("/littlefs")+name(s);}
 bool bad(int value=0){lastError=value?value:(errno?errno:EIO);return false;}
 bool writeAll(int fd,const uint8_t*b,size_t n){size_t off=0;while(off<n){ssize_t k=::write(fd,b+off,n-off);if(k<0&&errno==EINTR)continue;if(k<=0)return bad();off+=k;}return true;}
 bool finish(int fd,bool ok){if(ok&&::fsync(fd)!=0)ok=bad();int saved=lastError;if(::close(fd)!=0&&ok)ok=bad();else if(!ok)lastError=saved;return ok;}
 void closeRead(){if(reader>=0)::close(reader);reader=-1;reading=3;}
public:
 ~FileStore(){close();}
 void close(){closeRead();if(writer>=0)::close(writer);writer=-1;}
 bool full()const{return lastError==ENOSPC||lastError==EDQUOT;}
 bool exists(unsigned s){struct stat st;return ::stat(path(s).c_str(),&st)==0;}
 bool absent(unsigned s){struct stat st;if(::stat(path(s).c_str(),&st)==0)return false;if(errno==ENOENT)return true;bad();return false;}
 uint32_t size(unsigned s){struct stat st;if(::stat(path(s).c_str(),&st)!=0)return 0;return st.st_size;}
 bool read(unsigned s,uint32_t at,uint8_t*b,size_t n){
  if(reader<0||reading!=s){closeRead();reader=::open(path(s).c_str(),O_RDONLY);reading=s;if(reader<0)return bad();}
  if(::lseek(reader,at,SEEK_SET)<0)return bad();size_t done=0;while(done<n){ssize_t k=::read(reader,b+done,n-done);if(k<=0)return bad(k==0?EIO:0);done+=k;}return true;
 }
 bool discardPending(){close();return ::unlink(path(2).c_str())==0||errno==ENOENT;}
 bool startSnapshot(unsigned target,uint32_t bytes){
  close();lastError=0;if(::unlink(path(target).c_str())!=0&&errno!=ENOENT)return bad();if(!discardPending())return bad();
  if(!admitInternalWrite(name(2),bytes,true))return bad(ENOSPC);writer=::open(path(2).c_str(),O_WRONLY|O_CREAT|O_TRUNC,0600);expected=bytes;written=0;return writer>=0||bad();
 }
 bool writeSnapshot(const uint8_t*b,size_t n){if(writer<0||n>expected-written)return bad(EIO);if(!writeAll(writer,b,n))return false;written+=n;return true;}
 bool publishSnapshot(unsigned target){if(writer<0||written!=expected)return bad(EIO);int fd=writer;writer=-1;if(!finish(fd,true))return false;closeRead();return ::rename(path(2).c_str(),path(target).c_str())==0||bad();}
 bool adoptPending(unsigned target){close();return ::rename(path(2).c_str(),path(target).c_str())==0||bad();}
 bool truncate(unsigned s,uint32_t bytes){closeRead();int fd=::open(path(s).c_str(),O_WRONLY);if(fd<0)return bad();bool ok=::ftruncate(fd,bytes)==0;if(!ok)bad();return finish(fd,ok);}
 bool append(unsigned s,uint32_t at,const uint8_t*h,size_t hn,const uint8_t*b,size_t n,const uint8_t*seal,size_t sn){
  closeRead();lastError=0;if(!admitInternalWrite(name(s),at+hn+n+sn,true))return bad(ENOSPC);int fd=::open(path(s).c_str(),O_WRONLY);if(fd<0)return bad();struct stat st;
  bool ok=::fstat(fd,&st)==0&&st.st_size==at&&::lseek(fd,at,SEEK_SET)>=0;if(!ok)bad(EIO);
  return finish(fd,ok&&writeAll(fd,h,hn)&&writeAll(fd,b,n)&&writeAll(fd,seal,sn));
 }
};
}
