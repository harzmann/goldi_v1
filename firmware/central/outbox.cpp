#include "goldi.h"
#include "SdStore.h"
#include "BoundedQueue.h"
#include "FlashFallback.h"
#include <SD.h>
#include <esp_random.h>

namespace {
enum class Phase:uint8_t {Starting,Ready,Unavailable,IO,Full,Corrupt,Foreign,Paused};
const char* phaseName(Phase p){switch(p){case Phase::Ready:return "ready";case Phase::Unavailable:return "missing_or_unreadable";case Phase::IO:return "io_error";case Phase::Full:return "full";case Phase::Corrupt:return "corrupt";case Phase::Foreign:return "foreign_card";case Phase::Paused:return "paused";default:return "starting";}}
SemaphoreHandle_t journalLock=nullptr,bufferLock=nullptr;
portMUX_TYPE statsMux=portMUX_INITIALIZER_UNLOCKED;
struct Stats {uint64_t records=0,pending=0,lost=0,budget=1073741824,total=0,free=0;uint32_t ramCount=0,ramPending=0,ramBytes=0;uint64_t ramLost=0,ramDiscarded=0,abandoned=0;bool migration=false,migrationError=false;} cached;
std::atomic<Phase> phase{Phase::Starting};std::atomic<unsigned> command{0};std::atomic<uint32_t> ioErrors{0};
goldiSD::Buffer<> buffer;
bool mounted=false;uint32_t bootCRC=0,nextAttempt=0,retryDelay=5000,lastProbe=0,lastPersist=0;uint32_t budgetMiB=1024;String boundCard;
uint64_t abandoned=0,priorLost=0,carriedLoss=0;uint8_t migrationSource=0;bool migrationFailed=false,bindingValid=true;
Stats snapshot(){portENTER_CRITICAL(&statsMux);Stats s=cached;portEXIT_CRITICAL(&statsMux);return s;}
void ramStats(){portENTER_CRITICAL(&statsMux);cached.ramCount=buffer.count;cached.ramPending=buffer.pending();cached.ramBytes=buffer.bytes;cached.ramLost=buffer.lost;cached.ramDiscarded=buffer.discarded;portEXIT_CRITICAL(&statsMux);}
bool mediaOK(){uint8_t sector[512];return mounted&&SD.readRAW(sector,0)&&goldiJournal::checksum(sector,sizeof sector)==bootCRC;}
uint64_t available(){
 if(!mediaOK())return UINT64_MAX;uint64_t total=SD.totalBytes(),used=SD.usedBytes();if(!total||used>total)return UINT64_MAX;
 portENTER_CRITICAL(&statsMux);cached.total=total;cached.free=total-used;portEXIT_CRITICAL(&statsMux);return total-used;
}
void relinquish(){vTaskDelay(pdMS_TO_TICKS(1));}
goldiSD::FileStore disk("/sd/goldi/journal-v2",available,relinquish);
goldiSD::Journal<goldiSD::FileStore> journal(disk);
void publish(){const auto&s=journal.snapshot();portENTER_CRITICAL(&statsMux);cached.records=s.next-s.head;cached.pending=s.pending;cached.lost=s.lost+priorLost+carriedLoss;cached.budget=uint64_t(s.segments)*s.segmentBytes;cached.abandoned=abandoned;cached.migration=migrationSource<3;cached.migrationError=migrationFailed;portEXIT_CRITICAL(&statsMux);}
void fault(Phase reason){storageOK=false;phase=reason;++ioErrors;}
void journalFault(){switch(journal.error()){case goldiSD::Error::Full:fault(Phase::Full);break;case goldiSD::Error::Corrupt:fault(Phase::Corrupt);break;default:fault(Phase::IO);break;}publish();}
void disconnect(){disk.close();unmountStorageCard();mounted=false;storageOK=false;}
bool syncFile(const char*path,const String& text){int fd=::open(path,O_WRONLY|O_CREAT|O_TRUNC,0600);if(fd<0)return false;bool ok=::write(fd,text.c_str(),text.length())==ssize_t(text.length())&&::fsync(fd)==0;int closed=::close(fd);return ok&&closed==0;}
bool blankCard(){return !SD.exists("/goldi/journal-v2")&&!SD.exists("/goldi/ring")&&!SD.exists("/ring")&&!SD.exists("/outbox");}
bool saveBinding(const String&id,uint64_t pending,uint64_t lost,uint64_t abandonedValue,uint64_t carried){
 JsonDocument d;d["id"]=id;d["pending"]=pending;d["lost"]=lost;d["abandoned"]=abandonedValue;d["carried"]=carried;String text;serializeJson(d,text);return settings.putString("sd_binding",text)==text.length();
}
bool bindCard(bool replace){
 if(boundCard.length()&&!replace&&!SD.exists("/goldi")){fault(Phase::Foreign);return false;}
 if(!SD.exists("/goldi")&&!SD.mkdir("/goldi")){fault(errno==ENOSPC?Phase::Full:Phase::IO);return false;}
 String id;
 if(SD.exists("/goldi/card-id")){File f=SD.open("/goldi/card-id");if(!f||f.size()!=32){fault(Phase::Corrupt);return false;}id=f.readString();f.close();if(id.length()!=32){fault(Phase::IO);return false;}for(char c:id)if(!isxdigit(c)){fault(Phase::Corrupt);return false;}}
 if(replace){
  if(!blankCard()){fault(Phase::Foreign);return false;}
 }else if(boundCard.length()&&id!=boundCard){fault(Phase::Foreign);return false;}
 else if(!boundCard.length()&&!blankCard()){fault(Phase::Foreign);return false;}
 if(!id.length()){
  if(!blankCard()){fault(Phase::Foreign);return false;}uint8_t random[16];esp_fill_random(random,sizeof random);char hex[33];for(unsigned n=0;n<16;++n)sprintf(hex+n*2,"%02x",random[n]);id=hex;
  if(!syncFile("/sd/goldi/card-id",id)){fault(errno==ENOSPC?Phase::Full:Phase::IO);return false;}
 }
 if(replace||!boundCard.length()){
  uint64_t nextAbandoned=abandoned,nextCarried=carriedLoss;
  if(replace&&boundCard.length()&&boundCard!=id){auto old=snapshot();nextAbandoned+=old.pending;nextCarried=old.lost>=priorLost?old.lost-priorLost:carriedLoss;}
  // Binding and retirement counters form one atomic NVS value.
  if(!saveBinding(id,0,0,nextAbandoned,nextCarried)){fault(Phase::IO);return false;}boundCard=id;abandoned=nextAbandoned;carriedLoss=nextCarried;
 }
 return true;
}
void connect(bool replace){
 disconnect();phase=Phase::Starting;
 if(!bindingValid){fault(Phase::Corrupt);return;}
 if(!mountStorageCard()){fault(Phase::Unavailable);return;}mounted=true;uint8_t sector[512];
 if(!SD.readRAW(sector,0)){fault(Phase::IO);return;}bootCRC=goldiJournal::checksum(sector,sizeof sector);
 if(!bindCard(replace))return;
 uint64_t free=available();auto s=snapshot();if(free==UINT64_MAX||!s.total){fault(Phase::IO);return;}
 // Index layout stays on the card. Initial capacity adapts to small cards, max 32 MiB.
 uint32_t cap=uint32_t(std::max(uint64_t(4096),std::min(uint64_t(1048576),s.total/512)));
 if(!disk.prepare()){fault(disk.full()?Phase::Full:Phase::IO);return;}
 if(!journal.begin(budgetMiB,cap,1048576)){journalFault();return;}
 phase=Phase::Ready;storageOK=true;retryDelay=5000;lastProbe=millis();publish();
}
// V1 migration walks one record per service call, retaining original files for rollback.
struct Cursor {uint64_t segment=0;uint32_t offset=0;};
const char* migrationKey(){return migrationSource==0?"mig_int_v2":"mig_sd_v2";}
bool loadCursor(Cursor& c){uint8_t b[16];size_t n=settings.getBytesLength(migrationKey());if(!n)return true;if(n!=sizeof b||settings.getBytes(migrationKey(),b,sizeof b)!=sizeof b||goldiJournal::get(b+12,4)!=goldiJournal::checksum(b,12))return false;c.segment=goldiJournal::get(b,8);c.offset=goldiJournal::get(b+8,4);return true;}
bool saveCursor(const Cursor& c){uint8_t b[16];goldiJournal::put(b,c.segment,8);goldiJournal::put(b+8,c.offset,4);goldiJournal::put(b+12,goldiJournal::checksum(b,12),4);return settings.putBytes(migrationKey(),b,sizeof b)==sizeof b;}
String oldPath(const char*root,uint64_t id,const char*ext){char s[64];snprintf(s,sizeof s,"%s/%016llx.%s",root,(unsigned long long)id,ext);return s;}
bool migrateSegment(){
 fs::FS& fs=migrationSource==0?static_cast<fs::FS&>(LittleFS):static_cast<fs::FS&>(SD);const char*root=migrationSource==0?"/ring":"/goldi/ring";
 if(migrationSource==0&&!internalStorageOK){++migrationSource;return true;}
 uint64_t evicted=0;const char*stateKey=migrationSource==0?"ring_state":"mini_ring";size_t sn=settings.getBytesLength(stateKey);
 if(sn){uint8_t b[28];if(sn!=sizeof b||settings.getBytes(stateKey,b,sizeof b)!=sizeof b||goldiJournal::get(b+24,4)!=goldiJournal::checksum(b,24))return false;evicted=goldiJournal::get(b,8);}
 Cursor c;if(!loadCursor(c))return false;if(c.segment&&c.segment<=evicted)c={};
 if(!c.segment){
  uint64_t next=UINT64_MAX;File dir=fs.open(root);if(!dir){++migrationSource;return true;}
  for(File f=dir.openNextFile();f;f=dir.openNextFile()){String name=f.name();f.close();int slash=name.lastIndexOf('/');if(slash>=0)name=name.substring(slash+1);if(name.length()==20&&name.endsWith(".bin")){char*end=nullptr;uint64_t n=strtoull(name.c_str(),&end,16);if(end==name.c_str()+16&&n>evicted)next=std::min(next,n);}}
  if(next==UINT64_MAX){++migrationSource;return true;}c.segment=next;
 }
 File f=fs.open(oldPath(root,c.segment,"bin"));if(!f)return false;
 if(c.offset==f.size()){
  f.close();uint64_t next=UINT64_MAX;File dir=fs.open(root);
  for(File item=dir.openNextFile();item;item=dir.openNextFile()){String name=item.name();item.close();int slash=name.lastIndexOf('/');if(slash>=0)name=name.substring(slash+1);if(name.length()==20&&name.endsWith(".bin")){char*end=nullptr;uint64_t n=strtoull(name.c_str(),&end,16);if(end==name.c_str()+16&&n>c.segment)next=std::min(next,n);}}
  if(next==UINT64_MAX){++migrationSource;return true;}c={next,0};return saveCursor(c);
 }
 uint8_t h[20];if(c.offset>f.size()||f.size()-c.offset<20||!f.seek(c.offset)||f.read(h,sizeof h)!=sizeof h)return false;
 uint32_t n=goldiJournal::get(h+4,4);uint64_t seq=goldiJournal::get(h+8,8);
 if(goldiJournal::get(h,4)!=0x314a4447||!n||n>8192||n>f.size()-c.offset-20)return false;
 std::string body(n,'\0');if(f.read(reinterpret_cast<uint8_t*>(&body[0]),n)!=n)return false;f.close();
 if(goldiJournal::get(h+16,4)!=goldiJournal::checksum(reinterpret_cast<const uint8_t*>(body.data()),body.size(),goldiJournal::checksum(h,16)))return false;
 JsonDocument valid;if(deserializeJson(valid,body)||!valid["event_id"].is<String>())return false;
 bool ack=false;File a=fs.open(oldPath(root,c.segment,"ack"));if(a){uint8_t b[12];while(a.read(b,sizeof b)==sizeof b){if(goldiJournal::get(b+8,4)!=goldiJournal::checksum(b,8))break;if(goldiJournal::get(b,8)==seq){ack=true;break;}}a.close();}
 if(!journal.matchesLast(body)&&!journal.append(body,ack)){journalFault();return true;}c.offset+=20+n;return saveCursor(c);
}
bool migrateJSON(){
 if(!internalStorageOK){migrationSource=3;return true;}String previous=settings.getString("mig_json_v2",""),chosen;File dir=LittleFS.open("/outbox");
 if(dir)for(File f=dir.openNextFile();f;f=dir.openNextFile()){String name=f.name();f.close();int slash=name.lastIndexOf('/');if(slash>=0)name=name.substring(slash+1);if(name.endsWith(".json")&&name.length()<80&&name>previous&&(!chosen.length()||name<chosen))chosen=name;}
 if(!chosen.length()){migrationSource=3;return true;}File f=LittleFS.open("/outbox/"+chosen);if(!f||f.size()>8192)return false;String raw=f.readString();f.close();JsonDocument parsed;if(deserializeJson(parsed,raw)||!parsed["event_id"].is<String>())return false;
 std::string body(raw.c_str(),raw.length());if(!journal.matchesLast(body)&&!journal.append(body)){journalFault();return true;}return settings.putString("mig_json_v2",chosen)==chosen.length();
}
bool peekBuffer(goldiSD::Buffer<>::Item&item,bool unsent){
 xSemaphoreTake(bufferLock,portMAX_DELAY);bool found=false;for(size_t n=0;n<buffer.count;++n)if(!unsent||!buffer.items[n].delivered){item=buffer.items[n];buffer.items[n].inflight=true;found=true;break;}xSemaphoreGive(bufferLock);return found;
}
void finishBuffer(uint32_t ticket,bool remove,bool delivered){xSemaphoreTake(bufferLock,portMAX_DELAY);for(size_t n=0;n<buffer.count;++n)if(buffer.items[n].ticket==ticket){if(remove)buffer.remove(n);else{buffer.items[n].inflight=false;if(delivered)buffer.items[n].delivered=true;}break;}ramStats();xSemaphoreGive(bufferLock);}
}
uint32_t queuedCount(){auto s=snapshot();return uint32_t(std::min(uint64_t(UINT32_MAX),s.pending+s.ramPending+fallbackPending()));}
void setupOutbox(){
 journalLock=xSemaphoreCreateMutex();bufferLock=xSemaphoreCreateMutex();storageOK=false;
 if(!journalLock||!bufferLock){fault(Phase::IO);return;}
 setupFlashFallback();
 budgetMiB=std::max(16u,std::min(8192u,provision["sd_history_mib"]|1024u));boundCard=settings.getString("sd_card_id",settings.getString("mini_sd_id",""));
 abandoned=settings.getULong64("sd_abandoned",0);buffer.lost=settings.getULong64("sd_ram_lost",0);buffer.discarded=settings.getULong64("sd_ram_drop",0);
 uint64_t oldPending=settings.getULong64("sd_last_pending",0),oldLost=0;String binding=settings.getString("sd_binding","");
 if(binding.length()){JsonDocument d;bindingValid=binding.length()<512&&!deserializeJson(d,binding)&&d["id"].is<String>()&&d["id"].as<String>().length()==32&&d["pending"].is<uint64_t>()&&d["lost"].is<uint64_t>()&&d["abandoned"].is<uint64_t>()&&d["carried"].is<uint64_t>();if(bindingValid){boundCard=d["id"].as<String>();oldPending=d["pending"];oldLost=d["lost"];abandoned=d["abandoned"];carriedLoss=d["carried"];}}
#ifdef GOLDI_MINI
 const char*oldKey="mini_ring";
#else
 const char*oldKey="ring_state";
#endif
 uint8_t prior[28];if(settings.getBytesLength(oldKey)==sizeof prior&&settings.getBytes(oldKey,prior,sizeof prior)==sizeof prior&&goldiJournal::get(prior+24,4)==goldiJournal::checksum(prior,24))priorLost=goldiJournal::get(prior+8,8);
 portENTER_CRITICAL(&statsMux);cached.pending=oldPending;cached.budget=uint64_t(budgetMiB)*1048576;cached.abandoned=abandoned;cached.lost=priorLost+carriedLoss+oldLost;portEXIT_CRITICAL(&statsMux);ramStats();
}
void finalizeLegacyJournal(){} // Original files stay intact; migration cursors prevent replay.
bool enqueue(JsonDocument&p){
 if(!bufferLock)return false;uint8_t random[16];esp_fill_random(random,sizeof random);char id[33];for(unsigned n=0;n<16;++n)sprintf(id+n*2,"%02x",random[n]);if(!p["event_id"].is<String>())p["event_id"]=id;
 p["version"]=1;p["time_valid"]=validTime();if(validTime())p["measured_at"]=utcNow();else p["measured_at"]=nullptr;p["uptime_ms"]=uint64_t(esp_timer_get_time()/1000);p["status"]["time_source"]=timeSource();
 if(measureJson(p)>8192){++queueFull;return false;}String raw;serializeJson(p,raw);
 std::string body(raw.c_str(),raw.length());
 bool overflow=false;if(xSemaphoreTake(bufferLock,pdMS_TO_TICKS(20))==pdTRUE){overflow=buffer.count==8||buffer.bytes+body.size()>32768;xSemaphoreGive(bufferLock);}
 if((phase!=Phase::Ready||overflow)&&persistFallback(body))return true;
 if(xSemaphoreTake(bufferLock,pdMS_TO_TICKS(20))!=pdTRUE){++queueFull;return false;}uint64_t before=buffer.lost;bool ok=buffer.push(std::move(body));queueFull+=uint32_t(buffer.lost-before);ramStats();xSemaphoreGive(bufferLock);return ok;
}
void serviceStorage(){
 if(!journalLock||!bufferLock)return;uint32_t now=millis();
 if(xSemaphoreTake(journalLock,pdMS_TO_TICKS(20))!=pdTRUE)return;unsigned op=command.exchange(0);
 if(op==2){disconnect();phase=Phase::Paused;}
 if(op==1||op==3){disconnect();nextAttempt=0;phase=Phase::Starting;retryDelay=5000;}
 if(phase!=Phase::Ready&&phase!=Phase::Paused&&phase!=Phase::Corrupt&&int32_t(now-nextAttempt)>=0){connect(op==3);nextAttempt=millis()+retryDelay;retryDelay=std::min<uint32_t>(60000,retryDelay*2);}
 if(phase==Phase::Ready){
  if(uint32_t(now-lastProbe)>15000){lastProbe=now;if(!mediaOK())fault(Phase::IO);}
  if(phase==Phase::Ready){auto moved=drainFallback(journal);if(moved==goldiFlash::Handoff::SDError)journalFault();publish();}
  goldiSD::Buffer<>::Item item;
  if(phase==Phase::Ready&&peekBuffer(item,false)){
   bool done=journal.matchesLast(item.body)||journal.append(item.body,item.delivered);finishBuffer(item.ticket,done,false);if(!done)journalFault();publish();
  }
  if(phase==Phase::Ready&&!migrationFailed&&migrationSource<3){bool ok=migrationSource<2?migrateSegment():migrateJSON();if(!ok){migrationFailed=true;++queueCorrupt;}publish();}
 }
 if(phase!=Phase::Ready){goldiSD::Buffer<>::Item item;for(unsigned n=0;n<8&&peekBuffer(item,false);++n){bool done=persistFallback(item.body,item.delivered);finishBuffer(item.ticket,done,false);if(!done)break;}}
 if(phase!=Phase::Ready&&phase!=Phase::Paused&&mounted)disconnect();
 if(uint32_t(now-lastPersist)>=15000){lastPersist=now;auto s=snapshot();settings.putULong64("sd_ram_lost",s.ramLost);settings.putULong64("sd_ram_drop",s.ramDiscarded);if(bindingValid&&boundCard.length())saveBinding(boundCard,s.pending,s.lost>=priorLost+carriedLoss?s.lost-priorLost-carriedLoss:0,abandoned,carriedLoss);}
 xSemaphoreGive(journalLock);
}
void sendOutbox(){
 if(!journalLock||!validTime()||WiFi.status()!=WL_CONNECTED)return;
 uint64_t selected=0;std::string stored;bool fromSD=false,fromFlash=false;uint64_t flashEpoch=0;goldiSD::Buffer<>::Item item;
 if(phase==Phase::Ready&&xSemaphoreTake(journalLock,pdMS_TO_TICKS(50))==pdTRUE){
  if(mediaOK()){fromSD=journal.nextPending(selected,stored);if(!fromSD&&journal.error()!=goldiSD::Error::None)journalFault();}else fault(Phase::IO);xSemaphoreGive(journalLock);
 }
 if(!fromSD){fromFlash=pendingFallback(flashEpoch,selected,stored);if(!fromFlash){if(!peekBuffer(item,true))return;stored=item.body;}}
 JsonDocument original;if(deserializeJson(original,stored)||!original["event_id"].is<String>()){++queueCorrupt;if(fromSD)fault(Phase::Corrupt);else if(!fromFlash)finishBuffer(item.ticket,false,false);return;}
 String result;bool accepted=api("POST","/api/device/batches",String(stored.c_str()),result);JsonDocument reply;accepted=accepted&&!deserializeJson(reply,result)&&reply["ack"].as<String>()==original["event_id"].as<String>();
 if(fromFlash){if(accepted)deliverFallback(flashEpoch,selected);return;}
 if(!fromSD){finishBuffer(item.ticket,false,accepted);return;}if(!accepted)return;
 xSemaphoreTake(journalLock,portMAX_DELAY);if(phase==Phase::Ready){if(!mediaOK())fault(Phase::IO);else if(!journal.acknowledge(selected))journalFault();publish();}xSemaphoreGive(journalLock);
}
void journalStatus(JsonObject out){
 auto s=snapshot();out["storage_state"]=phaseName(phase.load());out["storage_medium"]="sd";out["sd_mounted"]=storageOK.load();out["sd_io_errors"]=ioErrors.load();out["history_records"]=s.records;out["queue_depth"]=s.pending+s.ramPending+fallbackPending();out["lost_untransmitted"]=s.lost+s.ramLost+s.abandoned+fallbackLost();
 out["journal_budget_bytes"]=s.budget;out["filesystem_total_bytes"]=s.total;out["filesystem_used_bytes"]=s.total-s.free;out["sd_free_bytes"]=s.free;out["ram_buffer_records"]=s.ramCount;out["ram_buffer_bytes"]=s.ramBytes;out["ram_buffer_limit_bytes"]=32768;out["ram_history_discarded"]=s.ramDiscarded;out["abandoned_pending_estimate"]=s.abandoned;out["storage_migration"]=s.migration;out["storage_migration_error"]=s.migrationError;fallbackStatus(out);
}
void journalHistory(uint64_t before,unsigned limit,JsonDocument& result){
 result["records"].to<JsonArray>();if(!journalLock||phase!=Phase::Ready){result["error"]="SD-Historie ist derzeit nicht verfügbar.";return;}
 if(xSemaphoreTake(journalLock,pdMS_TO_TICKS(50))!=pdTRUE){result["error"]="SD-Historie wird gerade bearbeitet. Bitte erneut versuchen.";return;}
 const auto&s=journal.snapshot();uint64_t seq=before?std::min(before,s.next):s.next;uint64_t cursor=0;limit=std::min(10u,limit);
 if(!mediaOK())fault(Phase::IO);
 while(phase==Phase::Ready&&seq>s.head&&result["records"].size()<limit){--seq;std::string body;bool ack=false;if(!journal.read(seq,body,ack)){journalFault();break;}JsonDocument parsed;if(deserializeJson(parsed,body)){fault(Phase::Corrupt);break;}auto row=result["records"].add<JsonObject>();row["sequence"]=String((unsigned long long)seq);row["acknowledged"]=ack;row["data"].set(parsed);cursor=seq;}
 if(phase!=Phase::Ready)result["error"]="SD-Lesefehler. Daten bleiben erhalten; Wiederanlauf wird versucht.";
 result["next_before"]=cursor&&seq>s.head?String((unsigned long long)cursor):String("");xSemaphoreGive(journalLock);
}
bool requestStorage(const String&op,bool confirmed,String&error){
 if(!journalLock||!bufferLock){error="Speicherverwaltung nicht verfügbar. Bitte neu starten.";return false;}
 unsigned code=op=="retry"?1:op=="eject"?2:op=="replace"?3:0;if(!code){error="Unbekannte Speicheraktion.";return false;}
 if(code==3&&!confirmed){error="Die Verwendung einer leeren Ersatzkarte muss bestätigt werden.";return false;}
 if(code==3&&phase==Phase::Ready){error="Karte zuerst aushängen und austauschen.";return false;}unsigned expected=0;if(!command.compare_exchange_strong(expected,code)){error="Eine Speicheraktion läuft bereits.";return false;}return true;
}
