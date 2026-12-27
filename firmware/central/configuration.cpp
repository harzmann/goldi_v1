#include "goldi.h"
#include <esp_random.h>
#include <set>
namespace {
JsonDocument configState;
String randomId(){uint8_t b[16];esp_fill_random(b,sizeof b);char s[33];for(unsigned i=0;i<16;++i)sprintf(s+i*2,"%02x",b[i]);return s;}
bool persist(JsonDocument& state){String text;serializeJson(state,text);return text.length()<=22000&&settings.putString("active_cfg",text)==text.length();}
void canonical(JsonDocument& out){
 out["version"]=2;out["sample_interval_s"]=sampleInterval();auto rows=out["devices"].to<JsonArray>();
 for(const char*group:{"victron","eye","bthome","beacons"})for(JsonObjectConst row:sensorConfig[group].as<JsonArrayConst>()){
  auto target=rows.add<JsonObject>();target.set(row);String type=target["template"]|"";
  if(!type.length())target["template"]=String(group)=="victron"?(row["record_type"]==1?"victron-solar":"victron-shunt"):String(group)=="eye"?"teltonika-eye":String(group)=="bthome"?"shelly-ht-zb":"ibeacon";
  target.remove("record_type");
 }
}
bool hex(const String& text,unsigned n){if(text.length()!=n)return false;for(char c:text)if(!isxdigit(c))return false;return true;}
bool validId(const String& id){if(id.isEmpty()||id.length()>64)return false;for(char c:id)if(!isalnum(c)&&c!='.'&&c!='_'&&c!=':'&&c!='-')return false;return true;}
}
void setupConfiguration(){
 String state=settings.getString("active_cfg","");
 if(state.length()&&!deserializeJson(configState,state)&&configState["config"].is<JsonObject>())sensorConfig.set(configState["config"]);
 else {configState.clear();configState["config"].set(sensorConfig);configState["revision"]=settings.getUInt("cfg_revision",0);configState["base_revision"]=configState["revision"];}
}
uint32_t sampleInterval(){uint32_t seconds=sensorConfig["sample_interval_s"]|60;return constrain(seconds,10u,3600u);}
bool configurationDirty(){DeviceGuard guard;return String(configState["change_id"]|"").length()>0;}
void configurationReport(JsonObject status){DeviceGuard guard;status["applied_revision"]=configState["revision"]|0;status["config_pending_local"]=String(configState["change_id"]|"").length()>0;status["sample_interval_s"]=sampleInterval();}
void publicConfiguration(JsonDocument& result){
 DeviceGuard guard;canonical(result);
 for(JsonObject row:result["devices"].as<JsonArray>()){row["has_key"]=String(row["key"]|"").length()>0;row.remove("key");}
 result["revision"]=configState["revision"]|0;result["edit_id"]=configState["change_id"]|"";result["pending_local"]=String(configState["change_id"]|"").length()>0;result["conflict"]=configState["conflict"]|false;
 result["wifi"]["ssid"]=provision["wifi_ssid"]|"";result["wifi"]["has_password"]=String(provision["wifi_password"]|"").length()>0;
}
bool saveLocalConfiguration(JsonObject input,String& error){
 DeviceGuard guard;if(settingsBusy()){error="Wiederherstellung läuft; bitte später erneut versuchen.";return false;}
 if(input["revision"].as<uint32_t>()!=(configState["revision"]|0u)){error="Konfiguration wurde geändert. Bitte neu laden.";return false;}
 if(String(input["edit_id"]|"")!=String(configState["change_id"]|"")){error="Lokale Konfiguration wurde geändert. Bitte neu laden.";return false;}
 uint32_t interval=input["sample_interval_s"]|0u;if(interval<10||interval>3600||!input["devices"].is<JsonArray>()||input["devices"].size()>32){error="10 bis 3600 Sekunden und höchstens 32 Geräte sind möglich.";return false;}
 JsonDocument previous;canonical(previous);JsonDocument next;next["version"]=2;next["sample_interval_s"]=interval;next["modules"].set(sensorConfig["modules"]);
 for(const char* group:{"victron","eye","bthome","beacons"})next[group].to<JsonArray>();
 std::set<String> ids,macs;
 for(JsonObject source:input["devices"].as<JsonArray>()){
  String id=source["id"]|"",type=source["template"]|"",name=source["name"]|"",mac=source["mac"]|"";mac.toUpperCase();name.trim();bool enabled=source["enabled"]|true;
  const char* group=nullptr;unsigned record=0;bool needsKey=false;
  if(type=="victron-shunt"||type=="victron-bmv"){group="victron";record=2;needsKey=true;}else if(type=="victron-solar"){group="victron";record=1;needsKey=true;}else if(type=="victron-orion"){group="victron";record=4;needsKey=true;}else if(type=="teltonika-eye")group="eye";else if(type=="shelly-ht-zb"||type=="shelly-door-zb")group="bthome";else if(type=="ibeacon")group="beacons";
  bool macOK=mac.length()==17;for(unsigned i=0;i<mac.length();++i)if(i%3==2?mac[i]!=':':!isxdigit(mac[i]))macOK=false;
  uint32_t age=source["stale_after_s"]|300u;
  if(!group||!validId(id)||!ids.insert(id).second||name.isEmpty()||name.length()>80||age<30||age>86400||(mac.length()&&!macOK)||(enabled&&type!="ibeacon"&&!macOK)||(enabled&&mac.length()&&!macs.insert(mac).second)){error="Gerätevorlage, Kennung, Name, Adresse oder Messwertalter ungültig.";return false;}
  for(char c:name)if(uint8_t(c)<32){error="Bezeichnung enthält Steuerzeichen.";return false;}
  String key=source["key"]|"";
  if(!key.length()&&!(source["clear_key"]|false))for(JsonObjectConst old:previous["devices"].as<JsonArrayConst>())if(String(old["id"]|"")==id&&String(old["template"]|"")==type)key=old["key"]|"";
  if((key.length()&&!hex(key,32))||(enabled&&needsKey&&!key.length())||(key.length()&&String(group)!="victron"&&String(group)!="bthome")){error="Geräteschlüssel fehlt oder ist ungültig.";return false;}
  auto row=next[group].add<JsonObject>();row["id"]=id;row["template"]=type;row["name"]=name;row["mac"]=mac;row["enabled"]=enabled;row["stale_after_s"]=age;if(record)row["record_type"]=record;if(key.length())row["key"]=key;
  if(type=="ibeacon"){String uuid=source["uuid"]|"";uuid.replace("-","");uuid.toLowerCase();if(!hex(uuid,32)||!source["major"].is<uint16_t>()||!source["minor"].is<uint16_t>()){error="Beacon-UUID, Major oder Minor ungültig.";return false;}row["uuid"]=uuid;row["major"]=source["major"];row["minor"]=source["minor"];}
 }
 if(measureJson(next)>16000){error="Gerätekonfiguration überschreitet 16 KiB.";return false;}
 JsonDocument state;state.set(configState);state["config"].set(next);state["change_id"]=randomId();state["conflict"]=false;
 if(!String(configState["change_id"]|"").length())state["base_revision"]=configState["revision"]|0u;
 if(!persist(state)){error="Konfiguration konnte nicht dauerhaft gespeichert werden.";return false;}
 configState.set(state);sensorConfig.set(next);receiverConfig();return true;
}
bool commitRemoteConfiguration(JsonObject config,uint32_t revision,bool resolve,bool rollback){
 DeviceGuard guard;if(!resolve&&configurationDirty())return false;
 uint32_t current=configState["revision"]|0u;if((revision<current&&!rollback)||measureJson(config)>16000)return false;
 JsonDocument next;next["config"].set(config);next["revision"]=revision;next["base_revision"]=revision;
 String oldText,newText;serializeJson(configState,oldText);serializeJson(next,newText);if(oldText==newText)return true;
 if(!persist(next))return false;configState.set(next);sensorConfig.set(next["config"]);settings.putUInt("cfg_revision",revision);receiverConfig();return true;
}
void syncConfiguration(){
 JsonDocument request;String change;
 {DeviceGuard guard;change=configState["change_id"]|"";if(!change.length()||settingsBusy())return;request["change_id"]=change;request["base_revision"]=configState["base_revision"]|0u;JsonDocument value;canonical(value);request["config"].set(value);}
 String body,result;serializeJson(request,body);if(!api("POST","/api/device/config-sync",body,result))return;
 JsonDocument reply;if(deserializeJson(reply,result))return;DeviceGuard guard;if(String(configState["change_id"]|"")!=change)return;
 if(reply["state"]=="conflict"){if(!(configState["conflict"]|false)){JsonDocument next;next.set(configState);next["conflict"]=true;if(persist(next))configState.set(next);}return;}
 if(reply["state"]=="applied"&&reply["config"].is<JsonObject>())commitRemoteConfiguration(reply["config"],reply["revision"]|0u,true);
}
