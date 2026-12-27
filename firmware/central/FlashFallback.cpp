#include "goldi.h"
#include "FlashJournal.h"
#include "FlashStore.h"
#include "FlashFallback.h"
#include <esp_random.h>
namespace {
goldiFlash::FileStore store;
goldiFlash::Journal<goldiFlash::FileStore> journal(store,flashLimits());
portMUX_TYPE cacheLock=portMUX_INITIALIZER_UNLOCKED;
struct Stats {uint32_t count=0,bytes=0,pending=0;uint64_t lost=0,dropped=0,moved=0;goldiFlash::Error error=goldiFlash::Error::IO;bool ready=false;} cached;
void publish(){const auto&s=journal.snapshot();bool ready=journal.healthy();Stats next{s.count,s.bytes,ready?journal.pending():0,s.lost,s.dropped,s.moved,journal.error(),ready};portENTER_CRITICAL(&cacheLock);if(ready)cached=next;else{cached.error=next.error;cached.ready=false;}portEXIT_CRITICAL(&cacheLock);}
Stats snapshot(){portENTER_CRITICAL(&cacheLock);Stats s=cached;portEXIT_CRITICAL(&cacheLock);return s;}
bool prepare(){
 if(!internalStorageOK)return false;if(journal.healthy())return true;if(journal.error()==goldiFlash::Error::Corrupt||journal.error()==goldiFlash::Error::Memory)return false;
 store.close();uint64_t epoch=0;esp_fill_random(&epoch,sizeof epoch);bool ok=journal.begin(epoch);publish();return ok;
}
}
void setupFlashFallback(){InternalFsGuard guard;if(guard.locked)prepare();}
bool persistFallback(const std::string&body,bool ack){InternalFsGuard guard;if(!guard.locked||!prepare())return false;bool ok=journal.push(body,ack);publish();return ok;}
bool pendingFallback(uint64_t&epoch,uint64_t&seq,std::string&body){InternalFsGuard guard;if(!guard.locked||!prepare())return false;epoch=journal.snapshot().epoch;bool ok=journal.nextPending(seq,body);publish();return ok;}
bool deliverFallback(uint64_t epoch,uint64_t seq){InternalFsGuard guard;if(!guard.locked||!prepare()||epoch!=journal.snapshot().epoch)return false;bool ok=journal.delivered(seq);publish();return ok;}
goldiFlash::Handoff drainFallback(goldiSD::Journal<goldiSD::FileStore>&sd){
 InternalFsGuard guard;if(!guard.locked||!prepare())return goldiFlash::Handoff::FlashError;
 auto result=goldiFlash::moveOldest(journal,sd);publish();return result;
}
uint32_t fallbackPending(){return snapshot().pending;}
uint64_t fallbackLost(){return snapshot().lost;}
void fallbackStatus(JsonObject out){
 auto s=snapshot();const char*state=s.ready?"ready":s.error==goldiFlash::Error::Full?"full_or_reserved":s.error==goldiFlash::Error::Corrupt?"corrupt":s.error==goldiFlash::Error::Memory?"memory_error":"unavailable";
 out["flash_state"]=state;out["flash_available"]=s.ready;out["flash_records"]=s.count;out["flash_payload_bytes"]=s.bytes;out["flash_payload_limit_bytes"]=flashLimits().payload;out["flash_pending"]=s.pending;out["flash_lost_unconfirmed"]=s.lost;out["flash_history_discarded"]=s.dropped;out["flash_transferred"]=s.moved;
 internalSpaceStatus(out);
}
