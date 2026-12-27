#include "goldi.h"
#include "InternalStorage.h"
namespace {
JsonDocument transaction,backupReply;
uint32_t trialStart=0;
bool writeJson(const char*path,JsonDocument&doc){
 return writeInternalJSON(path,doc);
}
bool readJson(const char*path,JsonDocument&doc){InternalFsGuard guard;if(!guard.locked)return false;File f=LittleFS.open(path);if(!f||f.size()>50000)return false;bool ok=!deserializeJson(doc,f);f.close();return ok;}
bool persistCurrent(uint32_t revision){String p,s;serializeJson(provision,p);serializeJson(sensorConfig,s);return settings.putString("provision",p)==p.length()&&settings.putString("sensors",s)==s.length()&&commitRemoteConfiguration(sensorConfig.as<JsonObject>(),revision,true,true);}
void rollback(){
 provision.set(transaction["previous"]["provision"]);sensorConfig.set(transaction["previous"]["sensors"]);
 if(!persistCurrent(transaction["previous"]["revision"]|0u)){internalStorageOK=false;storageOK=false;return;}
 transaction["phase"]="rolled_back";if(!writeJson("/settings-restore.json",transaction))return;delay(100);ESP.restart();
}
bool postReply(const String&id,JsonDocument&reply){String body,result;serializeJson(reply,body);return api("POST","/api/device/jobs/"+id+"/result",body,result);}
}
bool settingsBusy(){DeviceGuard guard;return !transaction.isNull()&&transaction["job"].is<String>();}
void setupSettingsTransport(){
 DeviceGuard guard;
 if(!internalStorageOK)return;
 if(readJson("/settings-backup.json",backupReply)&&!backupReply["job"].is<String>())backupReply.clear();
 if(!readJson("/settings-restore.json",transaction)){transaction.clear();return;}
 String phase=transaction["phase"]|"";
 if(phase=="trial"){
  unsigned boots=transaction["boots"]|0;transaction["boots"]=boots+1;
  if(boots||!writeJson("/settings-restore.json",transaction)){rollback();return;}
  auto next=transaction["settings"];
  provision["wifi_ssid"]=next["wifi"]["ssid"];provision["wifi_password"]=next["wifi"]["password"];
  // Hostname belongs to the target TLS identity; never copy it from a replacement source.
  sensorConfig.set(next["sensors"]);
  if(!persistCurrent(transaction["revision"]|0u)){rollback();return;}
  settings.putUInt("cfg_revision",transaction["revision"]|0);trialStart=millis();
 }
}
void serviceSettingsTransport(){
 DeviceGuard guard;
 if(!internalStorageOK||(!settingsBusy()&&!backupReply["job"].is<String>()))return;
 static uint32_t nextCheck=0;if(int32_t(millis()-nextCheck)<0)return;nextCheck=millis()+5000;
 if(backupReply["job"].is<String>()){
  JsonDocument reply;reply["state"]="applied";reply["result"].set(backupReply["result"]);
  if(postReply(backupReply["job"]|"",reply)){removeInternalFile("/settings-backup.json");backupReply.clear();}
 }
 if(settingsBusy()){
  String phase=transaction["phase"]|"";
  if(phase=="trial"){
   String probe;
   // Prove connectivity with the target's unchanged identity BEFORE reporting application.
   if(validTime()&&WiFi.status()==WL_CONNECTED&&api("GET","/api/device/config","",probe)){
    transaction["phase"]="confirmed";if(!writeJson("/settings-restore.json",transaction))return;phase="confirmed";
   }else if(uint32_t(millis()-trialStart)>120000){rollback();return;}
  }
  if(phase=="confirmed"||phase=="rolled_back"){
   JsonDocument reply;reply["state"]=phase=="confirmed"?"applied":"failed";reply["result"]["revision"]=transaction["revision"];
   reply["result"]["detail"]=phase=="confirmed"?"Einstellungen angewendet und Verbindung bestätigt":"Verbindung nicht bestätigt; vorherige Einstellungen wiederhergestellt";
   if(postReply(transaction["job"]|"",reply)){removeInternalFile("/settings-restore.json");transaction.clear();}
  }
 }

}
bool processSettingsJob(JsonObject job){
 DeviceGuard guard;
 String kind=job["kind"]|"",id=job["id"]|"";if(kind!="settings_backup"&&kind!="settings_restore")return false;
 if(kind=="settings_restore"&&configurationDirty()){
  JsonDocument rejected;rejected["state"]="rejected";rejected["result"]["detail"]="Lokale Änderung ausstehend; Wiederherstellung nicht ausgeführt.";postReply(id,rejected);return true;
 }
 if(settingsBusy()||backupReply["job"].is<String>())return true;
 String expires=job["expires"]|"";
 if(expires.length()<19||expires.substring(0,19).compareTo(utcNow().substring(0,19))<0){JsonDocument error;error["state"]="rejected";error["result"]["detail"]="Auftrag vor Ausführung abgelaufen";postReply(id,error);return true;}
 if(kind=="settings_backup"){
  JsonDocument reply;reply["job"]=id;auto result=reply["result"].to<JsonObject>();result["firmware"]=GOLDI_VERSION;result["captured_at"]=utcNow();
  auto portable=result["settings"].to<JsonObject>();portable["version"]=1;portable["wifi"]["ssid"]=provision["wifi_ssid"]|"";
  portable["wifi"]["password"]=provision["wifi_password"]|"";portable["local"]["hostname"]=provision["hostname"]|"goldi-local";portable["sensors"].set(sensorConfig);
  if(internalStorageOK&&measureJson(reply)<40000&&writeJson("/settings-backup.json",reply)){backupReply.set(reply);serviceSettingsTransport();}
  else{JsonDocument error;error["state"]="failed";error["result"]["detail"]="Sicherung konnte nicht dauerhaft gespeichert werden";postReply(id,error);}return true;
 }
 JsonObject portable=job["payload"]["settings"];
 String ssid=portable["wifi"]["ssid"]|"",password=portable["wifi"]["password"]|"",hostname=portable["local"]["hostname"]|"";
 bool valid=portable["version"]==1&&portable["sensors"].is<JsonObject>()&&ssid.length()>0&&ssid.length()<=32&&password.length()<=64&&hostname.length()>0&&hostname.length()<=63&&measureJson(portable["sensors"])<=20000;
 if(!valid||!internalStorageOK){JsonDocument error;error["state"]="rejected";error["result"]["detail"]="Nicht unterstützte Einstellungen";postReply(id,error);return true;}
 JsonDocument staged;staged["job"]=id;staged["revision"]=job["payload"]["revision"];staged["phase"]="trial";staged["boots"]=0;staged["settings"].set(portable);
 staged["previous"]["provision"].set(provision);staged["previous"]["sensors"].set(sensorConfig);JsonDocument current;configurationReport(current.to<JsonObject>());staged["previous"]["revision"]=current["applied_revision"];
 if(measureJson(staged)<=50000&&writeJson("/settings-restore.json",staged)){delay(100);ESP.restart();}
 else{JsonDocument error;error["state"]="failed";error["result"]["detail"]="Restore konnte nicht vorgemerkt werden";postReply(id,error);}return true;
}
