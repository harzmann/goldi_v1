#include "goldi.h"
#include "InternalStorage.h"
#include <esp_ota_ops.h>
#include <esp_heap_caps.h>
#include <ESPmDNS.h>
#include <atomic>
#include <vector>
JsonDocument provision,sensorConfig,readings;
Preferences settings;
std::atomic<bool> internalStorageOK{false};
SemaphoreHandle_t readingsLock,deviceLock;
std::atomic<bool> storageOK{false};std::atomic<uint32_t> queueFull{0},queueCorrupt{0};
extern "C" bool verifyRollbackLater(){return true;}
namespace {uint32_t nextSample=0,nextLocalAttempt=0;String serialLine;bool localStarted=false;std::atomic<bool> bootHealthy{false};TaskHandle_t cloudHandle=nullptr;}
bool validTime(){return time(nullptr)>1767225600&&strcmp(timeSource(),"unknown")!=0;}
String utcNow(){char text[25];time_t t=time(nullptr);struct tm value;gmtime_r(&t,&value);strftime(text,sizeof text,"%Y-%m-%dT%H:%M:%SZ",&value);return text;}
String receivedAt(uint32_t uptime){if(!validTime())return "";char text[25];time_t t=time(nullptr)-uint32_t(millis()-uptime)/1000;struct tm value;gmtime_r(&t,&value);strftime(text,sizeof text,"%Y-%m-%dT%H:%M:%SZ",&value);return text;}
bool api(const String& method,const String& path,const String& body,String& result){
 if(!validTime()||WiFi.status()!=WL_CONNECTED)return false;
 String base,ca,token,id;{DeviceGuard guard;base=provision["server_url"]|"";ca=provision["server_ca"]|"";token=provision["device_token"]|"";id=provision["device_id"]|"";}
 if(!base.startsWith("https://")||!ca.length()||!id.length()||!token.length())return false;
 WiFiClientSecure client;client.setCACert(ca.c_str());client.setHandshakeTimeout(10);
 HTTPClient http;http.setTimeout(10000);http.setConnectTimeout(5000);
 if(!http.begin(client,base+path))return false;
 http.addHeader("Authorization","Bearer "+token);http.addHeader("X-Goldi-Device-Id",id);http.addHeader("Content-Type","application/json");
 int code=method=="GET"?http.GET():http.sendRequest(method.c_str(),body);bool ok=code>=200&&code<300;
 if(ok){int len=http.getSize();if(len<0||len>65536)ok=false;else result=http.getString();}http.end();return ok;
}
void cloudTask(void*){
 uint32_t nextSend=0,nextConfig=0;
 for(;;){uint32_t now=millis();
  serviceStorage();
  if(int32_t(now-nextSend)>=0){nextSend=now+3000;sendOutbox();}
  serviceSettingsTransport();
  if(validTime()&&WiFi.status()==WL_CONNECTED&&int32_t(now-nextConfig)>=0){
   nextConfig=now+30000;syncConfiguration();String result;JsonDocument status;status["firmware"]=GOLDI_VERSION;
   auto features=status["capabilities"].to<JsonArray>();for(const char*feature:{"config-v2","bthome-v2","settings-backup-v1","config-sync-v1","ring-history-v1","sd-index-v2","flash-fallback-v1"})features.add(feature);
#ifdef GOLDI_MINI
   features.add("mini-b5-v1");
#endif
   configurationReport(status.as<JsonObject>());String report;serializeJson(status,report);api("POST","/api/device/state",report,result);
   if(!configurationDirty()&&!settingsBusy()&&api("GET","/api/device/config","",result)){
    JsonDocument config;if(!deserializeJson(config,result)&&config["config"].is<JsonObject>())commitRemoteConfiguration(config["config"],config["revision"]|0u);
   }
   if(bootHealthy&&!settingsBusy())serviceJobs();
  }
  vTaskDelay(pdMS_TO_TICKS(20));
 }
}
void setup(){
 Serial.begin(115200);deviceLock=xSemaphoreCreateRecursiveMutex();readingsLock=xSemaphoreCreateMutex();
 if(!deviceLock||!readingsLock){Serial.println("goldi: mutex initialization failed");return;}
 if(ESP.getPsramSize())heap_caps_malloc_extmem_enable(4096);
 settings.begin("goldi",false);internalStorageOK=mountInternalStorage();if(!setupInternalStorage())internalStorageOK=false;storageOK=internalStorageOK.load();
 deserializeJson(provision,settings.getString("provision","{}"));deserializeJson(sensorConfig,settings.getString("sensors","{}"));
 setupBoard();setupConfiguration();setupSettingsTransport();setupOutbox();setupNetwork();setupClock();setupReceiver();
 xTaskCreatePinnedToCore(cloudTask,"goldi-cloud",16384,nullptr,1,&cloudHandle,0);
 Serial.println("goldi: USB JSON provisioning available; use the private commissioning file for local access.");
}
void loop(){
 if(!deviceLock||!readingsLock){delay(1000);return;}
 while(Serial.available()){
  char c=Serial.read();if(c=='\n'){
   JsonDocument input;bool parsed=!deserializeJson(input,serialLine);
   if(parsed&&input["op"]=="provision"&&input["config"].is<JsonObject>()){
    DeviceGuard guard;String value;serializeJson(input["config"],value);
    if(value.length()<24000&&settings.putString("provision",value)==value.length()){if(String(input["config"]["local_totp"]|"")!=String(provision["local_totp"]|""))settings.remove("otp_step");Serial.println("{\"ok\":true,\"restart\":true}");delay(100);ESP.restart();}
    else Serial.println("{\"ok\":false}");
   }else if(parsed&&input["op"]=="format"&&!internalStorageOK){
    InternalFsGuard fsGuard;
    if(fsGuard.locked&&LittleFS.format()){
     Serial.println("{\"formatted\":true}");delay(100);ESP.restart();}
   }else if(parsed&&input["op"]=="ap_access"){
    // Explicit physical USB request only; never included in normal log output.
    DeviceGuard guard;JsonDocument access;String defaultSSID=String(provision["hostname"]|"goldi-local")+"-Setup";access["ssid"]=provision["ap_ssid"]|defaultSSID;access["password"]=provision["ap_password"];serializeJson(access,Serial);Serial.println();
   }else Serial.println("{\"ok\":false}");serialLine="";
  }else if(serialLine.length()<26000)serialLine+=c;else serialLine="";
 }
 serviceNetwork();serviceBoard();{DeviceGuard guard;serviceReceiver();}
 uint32_t now=millis();
 if(!localStarted&&(WiFi.status()==WL_CONNECTED||accessPointActive())&&int32_t(now-nextLocalAttempt)>=0){
  nextLocalAttempt=now+10000;DeviceGuard guard;localStarted=setupLocal();if(localStarted){String hostname=provision["hostname"]|"goldi-local";MDNS.begin(hostname.c_str());MDNS.addService("https","tcp",443);Serial.println("goldi: local HTTPS ready");}
 }
 if(!bootHealthy&&now>30000){
  if(internalStorageOK&&cloudHandle&&receiverHealthy()&&ESP.getPsramSize()>=GOLDI_PSRAM_MIN&&ESP.getFlashChipSize()>=GOLDI_FLASH_MIN
  ){
   if(esp_ota_mark_app_valid_cancel_rollback()==ESP_OK){bootHealthy=true;finalizeLegacyJournal();}
  }
  else{esp_ota_img_states_t state;auto running=esp_ota_get_running_partition();if(esp_ota_get_state_partition(running,&state)==ESP_OK&&state==ESP_OTA_IMG_PENDING_VERIFY)esp_ota_mark_app_invalid_rollback_and_reboot();}
 }
 if(int32_t(now-nextSample)>=0){
  JsonDocument payload;{DeviceGuard guard;nextSample=now+sampleInterval()*1000;}
  xSemaphoreTake(readingsLock,portMAX_DELAY);
  for(JsonPair item:readings.as<JsonObject>()){
   auto value=item.value();if(!value["received_uptime_ms"].is<uint32_t>())continue;
   uint32_t age=millis()-value["received_uptime_ms"].as<uint32_t>(),limit=value["stale_after_s"]|300;
   value["stale"]=age>min(limit,uint32_t(86400))*1000;
   if(validTime()&&!String(value["received_at"]|"").length())value["received_at"]=receivedAt(value["received_uptime_ms"]);
  }
  auto metrics=payload["metrics"].to<JsonObject>();for(JsonPair item:readings.as<JsonObject>())if(!(item.value()["stale"]|false))metrics[item.key()].set(item.value());xSemaphoreGive(readingsLock);
  payload["events"].to<JsonArray>();auto s=payload["status"].to<JsonObject>();s["firmware"]=GOLDI_VERSION;s["queue_full"]=queueFull.load();s["queue_corrupt"]=queueCorrupt.load();s["ble_dropped_frames"]=droppedFrames();
  s["psram_bytes"]=ESP.getPsramSize();s["free_heap"]=ESP.getFreeHeap();s["wifi_rssi"]=WiFi.RSSI();boardStatus(s);journalStatus(s);enqueue(payload);
 }
 delay(10);
}
