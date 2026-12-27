#include "InternalStorage.h"
#include <fcntl.h>
#include <unistd.h>
SemaphoreHandle_t internalFsLock=nullptr;
namespace {
const char*const banks[]={"/fallback-a.bin","/fallback-b.bin","/fallback-pending.bin"};
const char*const transactions[]={"/settings-restore.json","/settings-restore.json.tmp","/settings-backup.json","/settings-backup.json.tmp"};
uint32_t blocked=0;
uint64_t sizeOf(const char*path){File f=LittleFS.open(path);return f?f.size():0;}
template<size_t N>uint64_t occupied(const char*const(&paths)[N]){uint64_t total=0;for(auto p:paths)total+=goldiFlash::rounded(sizeOf(p));return total;}
bool known(const char*path,bool flash){if(flash){for(auto p:banks)if(!strcmp(p,path))return true;}else for(auto p:transactions)if(!strcmp(p,path))return true;return false;}
}
const goldiFlash::Limits&flashLimits(){
#ifdef GOLDI_MINI
 return goldiFlash::Mini;
#else
 return goldiFlash::Standard;
#endif
}
bool setupInternalStorage(){
 internalFsLock=xSemaphoreCreateRecursiveMutex();if(!internalFsLock||!internalStorageOK)return false;InternalFsGuard guard;
 // A .tmp file was never published by rename. Committed .json files are untouched.
 for(const char*p:{"/settings-restore.json.tmp","/settings-backup.json.tmp"})if(LittleFS.exists(p))LittleFS.remove(p);
 return true;
}
bool admitInternalWrite(const char*path,uint32_t bytes,bool flash){
 if(!internalStorageOK||!known(path,flash))return false;
 uint64_t total=LittleFS.totalBytes(),used=LittleFS.usedBytes();bool ok=used<=total&&goldiFlash::admits(total-used,occupied(banks),occupied(transactions),sizeOf(path),bytes,flash,flashLimits());
 if(!ok)++blocked;return ok;
}
bool writeInternalJSON(const char*path,JsonDocument&doc){
 InternalFsGuard guard;if(!guard.locked||!internalStorageOK)return false;uint32_t bytes=measureJson(doc);String temp=String(path)+".tmp";
 if((!strcmp(path,"/settings-restore.json")&&bytes>50000)||(!strcmp(path,"/settings-backup.json")&&bytes>=40000)||!admitInternalWrite(temp.c_str(),bytes,false))return false;
 String body;serializeJson(doc,body);int fd=::open((String("/littlefs")+temp).c_str(),O_WRONLY|O_CREAT|O_TRUNC,0600);if(fd<0)return false;
 size_t done=0;bool ok=true;while(done<body.length()){ssize_t n=::write(fd,body.c_str()+done,body.length()-done);if(n<=0){ok=false;break;}done+=n;}
 if(ok&&::fsync(fd)!=0)ok=false;if(::close(fd)!=0)ok=false;
 if(!ok){LittleFS.remove(temp);return false;}return LittleFS.rename(temp,path);
}
bool removeInternalFile(const char*path){InternalFsGuard guard;return guard.locked&&(!LittleFS.exists(path)||LittleFS.remove(path));}
void internalSpaceStatus(JsonObject out){out["flash_file_budget_bytes"]=uint64_t(flashLimits().bank)*2;out["transaction_budget_bytes"]=goldiFlash::TransactionBudget;out["internal_guard_bytes"]=flashLimits().guard;InternalFsGuard guard(pdMS_TO_TICKS(5));if(!guard.locked){out["internal_space_busy"]=true;return;}out["internal_total_bytes"]=LittleFS.totalBytes();out["internal_used_bytes"]=LittleFS.usedBytes();out["internal_reservation_denials"]=blocked;}
