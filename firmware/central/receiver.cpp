#include "goldi.h"
#include <BLEDevice.h>
#include <BLEAdvertisedDevice.h>
#include <mbedtls/aes.h>
#include <atomic>
#include <vector>
#include <mbedtls/ccm.h>
#include <mbedtls/sha256.h>
#include "BTHomeValues.h"
void decodeModule(const char*,const uint8_t*,size_t);
namespace {
struct Frame {char mac[18];uint8_t bytes[64],len;int rssi;uint32_t ms;bool service;};
QueueHandle_t incoming;BLEScan* scan;std::atomic<bool> finished{true};
struct Device {String mac,name,id;uint8_t key[16],type;bool enabled=false,seen=false;uint16_t nonce=0;uint32_t ms=0,maxAge=300;};
std::vector<Device> victron;JsonDocument eye;
struct Home {String id,mac,name,key;bool seen=false;uint8_t packet=0;uint32_t maxAge=300;};
std::vector<Home> homes;
std::atomic<uint32_t> dropped{0};
uint16_t le16(const uint8_t*p){return p[0]|uint16_t(p[1])<<8;}
uint32_t le32(const uint8_t*p){return le16(p)|uint32_t(le16(p+2))<<16;}
uint32_t bits(const uint8_t*p,unsigned start,unsigned n){uint32_t r=0;for(unsigned i=0;i<n;++i)r|=uint32_t((p[(start+i)/8]>>((start+i)%8))&1)<<i;return r;}
bool keyFromHex(String text,uint8_t* key){if(text.length()!=32)return false;for(int i=0;i<32;++i)if(!isxdigit(text[i]))return false;for(int i=0;i<16;++i)key[i]=strtoul(text.substring(i*2,i*2+2).c_str(),nullptr,16);return true;}
class Callbacks:public BLEAdvertisedDeviceCallbacks{
 void onResult(BLEAdvertisedDevice d)override{
  auto queue=[&](String data,bool service){
   if(data.length()<1||data.length()>64)return;
   Frame f{};strlcpy(f.mac,d.getAddress().toString().c_str(),sizeof f.mac);
   f.len=data.length();memcpy(f.bytes,data.c_str(),f.len);f.ms=millis();f.rssi=d.getRSSI();f.service=service;if(xQueueSend(incoming,&f,0)!=pdTRUE)++dropped;
  };
  if(d.haveManufacturerData())queue(d.getManufacturerData(),false);
  for(int i=0;i<d.getServiceDataCount();++i)if(d.getServiceDataUUID(i).equals(BLEUUID(uint16_t(0xfcd2))))queue(d.getServiceData(i),true);
 }
}callbacks;
void done(BLEScanResults){finished=true;}
void decodeVictron(const Frame& f){
 const uint8_t*p=f.bytes;if(f.len<10||p[0]!=0xe1||p[1]!=0x02||p[2]!=0x10)return;
 for(auto& d:victron){
  if(!d.enabled||!d.mac.equalsIgnoreCase(f.mac)||p[6]!=d.type||p[9]!=d.key[0])continue;
  if(d.seen&&d.nonce==le16(p+7))return;
  uint8_t plain[22]={},ctr[16]={p[7],p[8]},stream[16]={};size_t off=0,n=f.len-10;
  mbedtls_aes_context aes;mbedtls_aes_init(&aes);int rc=mbedtls_aes_setkey_enc(&aes,d.key,128);
  if(!rc)rc=mbedtls_aes_crypt_ctr(&aes,n,&off,ctr,stream,p+10,plain);mbedtls_aes_free(&aes);
  if(rc||n<(d.type==2?15:10))return;
  JsonDocument value;auto v=value.to<JsonObject>();v["source"]="victron";v["name"]=d.name;v["record_type"]=d.type;
  v["received_at"]=receivedAt(f.ms);v["received_uptime_ms"]=f.ms;v["stale_after_s"]=d.maxAge;
  int16_t voltage=int16_t(le16(plain+2));
  if(d.type==2){
   if(voltage!=0x7fff)v["voltage_v"]=voltage/100.0;
   uint32_t current=bits(plain,66,22);if(current!=0x3fffff)v["current_a"]=(current&0x200000?int32_t(current)-0x400000:int32_t(current))/1000.0;
   uint32_t soc=bits(plain,108,10);if(soc!=0x3ff)v["soc_percent"]=soc/10.0;
   v["alarm_reason"]=le16(plain+4);
  }else if(d.type==1){
   if(voltage!=0x7fff)v["voltage_v"]=voltage/100.0;
   uint16_t current=le16(plain+4),yield=le16(plain+6),power=le16(plain+8);
   if(current!=0x7fff)v["current_a"]=int16_t(current)/10.0;
   if(yield!=0xffff)v["yield_today_kwh"]=yield/100.0;if(power!=0xffff)v["pv_power_w"]=power;
   v["state"]=plain[0];v["error"]=plain[1];
  }else if(d.type==4){
   uint16_t input=le16(plain+2);int16_t output=le16(plain+4);
   if(input!=0xffff)v["input_voltage_v"]=input/100.0;if(output!=0x7fff)v["output_voltage_v"]=output/100.0;
   v["state"]=plain[0];v["error"]=plain[1];v["off_reason"]=le32(plain+6);
  }
  d.seen=true;d.nonce=le16(p+7);d.ms=f.ms;
  storeReading(String("victron:")+(d.id.length()?d.id:d.mac),value);
 }
}
void decodeEye(const Frame& f){
 const uint8_t*p=f.bytes;if(f.len<4||p[0]!=0x9a||p[1]!=0x08||p[2]!=1)return;
 uint32_t maxAge=300;String name,id;for(JsonObject e:eye.as<JsonArray>())if(String(e["mac"]|"").equalsIgnoreCase(f.mac)){name=e["name"]|"EYE";id=e["id"]|f.mac;maxAge=e["stale_after_s"]|300;}
 if(!name.length())return;
 uint8_t flags=p[3];size_t pos=4;JsonDocument value;auto v=value.to<JsonObject>();v["source"]="teltonika-eye";v["name"]=name;
 v["received_at"]=receivedAt(f.ms);v["received_uptime_ms"]=f.ms;v["stale_after_s"]=maxAge;
 if(flags&1){if(pos+2>f.len)return;int16_t t=int16_t(uint16_t(p[pos])<<8|p[pos+1]);pos+=2;if(t!=25000&&t!=25001)v["temperature_c"]=t/100.0;}
 if(flags&2){if(pos+1>f.len)return;uint8_t h=p[pos++];if(h<=100)v["humidity_percent"]=h;}
 if(flags&4)v["magnet"]=bool(flags&8);
 if(flags&16){if(pos+2>f.len)return;uint16_t movement=uint16_t(p[pos])<<8|p[pos+1];pos+=2;v["moving"]=bool(movement&0x8000);v["movement_count"]=movement&0x7fff;}
 if(flags&32){if(pos+3>f.len)return;pos+=3;}
 v["low_battery"]=bool(flags&64);
 if(flags&128){if(pos+1>f.len)return;v["battery_mv"]=2000+p[pos++]*10;}
 storeReading(String("eye:")+id,value);
}
void decodeBeacon(const Frame& f){
 const uint8_t*p=f.bytes;if(f.len!=25||p[0]!=0x4c||p[1]!=0||p[2]!=2||p[3]!=0x15)return;
 for(JsonObject beacon:sensorConfig["beacons"].as<JsonArray>()){
  if(!(beacon["enabled"]|true))continue;
  String configuredMac=beacon["mac"]|"";if(configuredMac.length()&&!configuredMac.equalsIgnoreCase(f.mac))continue;
  JsonDocument value;value["source"]="ibeacon";value["name"]=beacon["name"]|"Beacon";
  String uuid;char pair[3];for(int i=4;i<20;++i){snprintf(pair,3,"%02x",p[i]);uuid+=pair;}
  String expected=beacon["uuid"]|"";if(expected.length()&&expected!=uuid)continue;
  if(beacon["major"].is<unsigned>()&&(beacon["major"].as<unsigned>()!=(uint16_t(p[20])<<8|p[21])||beacon["minor"].as<unsigned>()!=(uint16_t(p[22])<<8|p[23])))continue;
  value["uuid"]=uuid;value["major"]=uint16_t(p[20])<<8|p[21];value["minor"]=uint16_t(p[22])<<8|p[23];value["rssi_dbm"]=f.rssi;
  value["received_at"]=receivedAt(f.ms);value["received_uptime_ms"]=f.ms;value["stale_after_s"]=beacon["stale_after_s"]|300;
  storeReading(String("beacon:")+String(beacon["id"]|f.mac),value);return;
 }
}
void decodeHome(const Frame& f){
 if(f.len<2||(f.bytes[0]>>5)!=2)return;
 for(auto& h:homes){
  if(!h.mac.equalsIgnoreCase(f.mac))continue;
  const uint8_t*p=f.bytes+1;size_t n=f.len-1;uint8_t plain[64];bool encrypted=f.bytes[0]&1;String counterKey;uint32_t counter=0;bool persist=false;
  if(h.key.length()&&!encrypted)return;
  if(encrypted){
   if(n<9)return;uint8_t key[16],nonce[13],keyHash[32];if(!keyFromHex(h.key,key))return;
   String mac=h.mac;mac.replace(":","");for(int i=0;i<6;++i)nonce[i]=strtoul(mac.substring(i*2,i*2+2).c_str(),nullptr,16);
   nonce[6]=0xd2;nonce[7]=0xfc;nonce[8]=f.bytes[0];memcpy(nonce+9,p+n-8,4);counter=le32(p+n-8);
   counterKey="b"+mac;mbedtls_sha256(key,16,keyHash,0);String tag;char pair[3];for(int i=0;i<8;++i){snprintf(pair,3,"%02x",keyHash[i]);tag+=pair;}
   String previous=settings.getString(counterKey.c_str(),"");int colon=previous.indexOf(':');
   if(colon>0&&previous.substring(0,colon)==tag&&counter<=strtoul(previous.substring(colon+1).c_str(),nullptr,10))return;
   mbedtls_ccm_context ctx;mbedtls_ccm_init(&ctx);int rc=mbedtls_ccm_setkey(&ctx,MBEDTLS_CIPHER_ID_AES,key,128);
   if(!rc)rc=mbedtls_ccm_auth_decrypt(&ctx,n-8,nonce,13,nullptr,0,p,plain,p+n-4,4);mbedtls_ccm_free(&ctx);if(rc)return;
   p=plain;n-=8;counterKey=counterKey+"|"+tag;persist=true;
  }
  goldiBTHome::Values parsed;if(!goldiBTHome::parse(p,n,parsed))return;
  if(!encrypted&&h.seen&&parsed.packet&&h.packet==parsed.packetId)return;
  if(persist){int split=counterKey.indexOf('|');String key=counterKey.substring(0,split),tag=counterKey.substring(split+1)+":"+String(counter);if(settings.putString(key.c_str(),tag)!=tag.length())return;}
  h.seen=true;h.packet=parsed.packetId;
  JsonDocument value;auto v=value.to<JsonObject>();v["name"]=h.name;v["source"]="bthome-v2";v["received_at"]=receivedAt(f.ms);v["received_uptime_ms"]=f.ms;v["rssi_dbm"]=f.rssi;v["stale_after_s"]=h.maxAge;
  if(parsed.temperature)v["temperature_c"]=parsed.temperatureC;if(parsed.humidity)v["humidity_percent"]=parsed.humidityPercent;
  if(parsed.battery)v["battery_percent"]=parsed.batteryPercent;if(parsed.contact)v["contact_open"]=parsed.open?1:0;
  if(parsed.rotation)v["rotation_degrees"]=parsed.rotationDegrees;if(parsed.light)v["light_level"]=parsed.lightLevel;
  storeReading(String("bthome:")+h.id,value);
 }
}

}
void receiverConfig(){
 victron.clear();homes.clear();
 for(JsonObject v:sensorConfig["victron"].as<JsonArray>()){
  if(!(v["enabled"]|true))continue;
  if(victron.size()>=32)break;Device d;
  d.mac=v["mac"]|"";d.mac.toLowerCase();d.id=v["id"]|"";d.name=v["name"]|"Victron";d.type=v["record_type"]|0;d.maxAge=v["stale_after_s"]|300;
  d.enabled=d.mac.length()==17&&keyFromHex(v["key"]|"",d.key);d.seen=false;victron.push_back(d);
 }
 for(JsonObject v:sensorConfig["bthome"].as<JsonArray>()){
  if(!(v["enabled"]|true))continue;
  if(homes.size()>=32)break;Home h;h.id=v["id"]|"";h.mac=v["mac"]|"";h.mac.toLowerCase();h.name=v["name"]|"BTHome";h.key=v["key"]|"";h.maxAge=v["stale_after_s"]|300;
  if(h.mac.length()==17)homes.push_back(h);
 }
 xSemaphoreTake(readingsLock,portMAX_DELAY);readings.clear();xSemaphoreGive(readingsLock);
 eye.clear();auto list=eye.to<JsonArray>();for(JsonObjectConst e:sensorConfig["eye"].as<JsonArrayConst>())if(e["enabled"]|true)list.add(e);
}
void setupReceiver(){
 incoming=xQueueCreate(32,sizeof(Frame));if(!incoming)return;
 receiverConfig();BLEDevice::init("goldi-central");scan=BLEDevice::getScan();scan->setAdvertisedDeviceCallbacks(&callbacks,true);
 scan->setActiveScan(true); // EYE sensor fields may be carried in scan responses.
 scan->setInterval(160);scan->setWindow(80);
}
void resumeReceiver(){finished=true;}
bool receiverHealthy(){return incoming&&scan;}
uint32_t droppedFrames(){return dropped.load();}
void storeReading(const String& id,JsonDocument& value){
 JsonDocument event;bool changed=false;
 xSemaphoreTake(readingsLock,portMAX_DELAY);
 if(readings[id].is<JsonObject>())for(const char* field:{"contact_open","magnet","moving","low_battery","state","error","alarm_reason"}){
  if(!value[field].isNull()&&!readings[id][field].isNull()&&value[field]!=readings[id][field]){auto e=event["events"].add<JsonObject>();e["kind"]="state_change";e["sensor"]=id;e["field"]=field;e["value"].set(value[field]);changed=true;}
 }
 readings[id].set(value);xSemaphoreGive(readingsLock);
 if(changed){event["metrics"][id].set(value);event["status"]["firmware"]=GOLDI_VERSION;enqueue(event);}
}
void serviceReceiver(){
 if(!incoming)return;Frame f;while(xQueueReceive(incoming,&f,0)==pdTRUE){if(f.service)decodeHome(f);else{decodeVictron(f);decodeEye(f);decodeBeacon(f);decodeModule(f.mac,f.bytes,f.len);}}
 if(finished){scan->clearResults();finished=false;if(!scan->start(3,done,false))finished=true;}
}
