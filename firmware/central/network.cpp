#include "goldi.h"
#include <esp_random.h>
namespace {std::atomic<bool> ap{false};uint32_t disconnectedAt=0,nextRetry=0,trialAt=0;JsonDocument wifiTrial;bool trialStarted=false;String wifiResult;}
void setupNetwork(){
 if(!String(provision["hostname"]|"").length()){char name[24];snprintf(name,sizeof name,"goldi-%06llx",(unsigned long long)((ESP.getEfuseMac()>>24)&0xffffff));provision["hostname"]=name;}
 if(!provision["ap_password"].is<String>()){
  String password=settings.getString("ap_password",GOLDI_DEFAULT_AP_PASSWORD);
  provision["ap_password"]=password;
 }
 WiFi.mode(WIFI_STA);WiFi.setAutoReconnect(true);String hostname=provision["hostname"]|"goldi-local";WiFi.setHostname(hostname.c_str());
 String ssid=provision["wifi_ssid"]|"";if(ssid.length())WiFi.begin(ssid.c_str(),provision["wifi_password"]|"");disconnectedAt=millis();
 String pending=settings.getString("wifi_trial","");if(pending.length()){settings.remove("wifi_trial");wifiResult="WLAN-Versuch durch Neustart beendet; bisherige Einstellungen aktiv.";}
}
bool accessPointActive(){return ap;}
void keepAccessPoint(){
 if(ap)return;String ssid=provision["ap_ssid"]|"";if(!ssid.length())ssid=String(provision["hostname"]|"goldi-local")+"-Setup";
 String password=provision["ap_password"]|"";if(password.length()<8||password.length()>63)return;
 WiFi.mode(WIFI_AP_STA);ap=WiFi.softAP(ssid.c_str(),password.c_str(),1,false,2);
 if(ap)Serial.println("goldi: fallback WLAN active; local HTTPS at https://192.168.4.1 (access via private commissioning file).");
}
void serviceNetwork(){
 DeviceGuard guard;uint32_t now=millis();
 if(!wifiTrial.isNull()){
  if(!trialStarted&&uint32_t(now-trialAt)>=1500){
   keepAccessPoint();trialStarted=true;trialAt=now;WiFi.disconnect(false);WiFi.begin(wifiTrial["ssid"].as<const char*>(),wifiTrial["password"].as<const char*>());
  }else if(trialStarted){
   if(WiFi.status()==WL_CONNECTED&&WiFi.SSID()==String(wifiTrial["ssid"]|"")&&uint32_t(now-trialAt)>5000){
    JsonDocument next;next.set(provision);next["wifi_ssid"]=wifiTrial["ssid"];next["wifi_password"]=wifiTrial["password"];String text;serializeJson(next,text);
    if(settings.putString("provision",text)==text.length()){provision.set(next);settings.remove("wifi_trial");wifiTrial.clear();wifiResult="WLAN verbunden und gespeichert.";}
   }else if(uint32_t(now-trialAt)>60000){
    WiFi.disconnect(false);String ssid=provision["wifi_ssid"]|"";if(ssid.length())WiFi.begin(ssid.c_str(),provision["wifi_password"]|"");settings.remove("wifi_trial");wifiTrial.clear();wifiResult="WLAN nicht erreichbar; bisherige Einstellungen wiederhergestellt.";
   }
  }
  return;
 }
 if(WiFi.status()==WL_CONNECTED){disconnectedAt=now;return;}
 if(uint32_t(now-disconnectedAt)>=15000)keepAccessPoint();
 if(int32_t(now-nextRetry)>=0){nextRetry=now+30000;String ssid=provision["wifi_ssid"]|"";if(ssid.length())WiFi.reconnect();}
 // Keep an activated AP until reboot: reconnection must not evict local users.
}
bool stageLocalWifi(JsonObject input,String& error){
 DeviceGuard guard;if(settingsBusy()||!wifiTrial.isNull()){error="Ein Einstellungsversuch läuft bereits.";return false;}
 String ssid=input["ssid"]|"",password=input["password"]|"";if(!password.length()&&!(input["clear_password"]|false)&&ssid==String(provision["wifi_ssid"]|""))password=provision["wifi_password"]|"";
 if(!password.length()&&!(input["clear_password"]|false)&&ssid!=String(provision["wifi_ssid"]|"")){error="WLAN-Passwort eintragen oder offenes WLAN ausdrücklich auswählen.";return false;}
 if(ssid.isEmpty()||ssid.length()>32||(password.length()>0&&password.length()<8)||password.length()>63){error="WLAN-Name oder Passwort ungültig (8 bis 63 Zeichen oder offenes WLAN).";return false;}
 JsonDocument staged;staged["ssid"]=ssid;staged["password"]=password;String text;serializeJson(staged,text);
 if(settings.putString("wifi_trial",text)!=text.length()){error="WLAN-Versuch konnte nicht gespeichert werden.";return false;}
 wifiTrial.set(staged);trialStarted=false;trialAt=millis();wifiResult="WLAN-Versuch ausstehend.";return true;
}
String localWifiStatus(){DeviceGuard guard;return !wifiTrial.isNull()?String("WLAN wird geprüft; Rückfall-AP bleibt erreichbar."):wifiResult;}
