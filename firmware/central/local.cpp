#include "goldi.h"
#include "web_assets.h"
#include <esp_https_server.h>
#include <mbedtls/md.h>
#include <mbedtls/pkcs5.h>
#include <esp_random.h>
#include <lwip/sockets.h>
#include "OnboardingPolicy.h"
#include "OnboardingPage.h"
#include "PortalRootCA.h"
namespace {
String cert,key,session;uint32_t sessionUntil=0,window=0,attempts=0;uint64_t lastStep=0;
bool equal(const uint8_t*a,const uint8_t*b,size_t n){uint8_t x=0;for(size_t i=0;i<n;++i)x|=a[i]^b[i];return x==0;}
bool unhex(String s,uint8_t*out,size_t n){if(s.length()!=2*n)return false;for(size_t i=0;i<n*2;++i)if(!isxdigit(s[i]))return false;for(size_t i=0;i<n;++i)out[i]=strtoul(s.substring(i*2,i*2+2).c_str(),nullptr,16);return true;}
bool otp(const String& secret,const String& code,uint64_t seconds,uint64_t& accepted){
 if(secret.length()!=32||code.length()!=6)return false;for(char c:code)if(c<'0'||c>'9')return false;
 uint8_t bytes[20]={};uint32_t acc=0;int count=0,pos=0;
 for(char c:secret){const char* alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";const char* p=strchr(alphabet,c);if(!p)return false;acc=(acc<<5)|uint32_t(p-alphabet);count+=5;if(count>=8){count-=8;bytes[pos++]=acc>>count;}}
 uint64_t current=seconds/30;
 for(int delta=-1;delta<=1;++delta){uint64_t step=current+delta;if(step<=lastStep)continue;uint8_t msg[8],mac[20];uint64_t n=step;
  for(int i=7;i>=0;--i){msg[i]=n&255;n>>=8;}
  if(mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA1),bytes,20,msg,8,mac))return false;
  int o=mac[19]&15;uint32_t v=((mac[o]&127)<<24)|(mac[o+1]<<16)|(mac[o+2]<<8)|mac[o+3];char expected[7];snprintf(expected,sizeof expected,"%06lu",(unsigned long)(v%1000000));
  if(equal((uint8_t*)expected,(const uint8_t*)code.c_str(),6)){accepted=step;return true;}
 }return false;
}
esp_err_t json(httpd_req_t*r,int code,const String& body){
 const char*status=code==200?"200 OK":code==401?"401 Unauthorized":code==409?"409 Conflict":code==413?"413 Payload Too Large":code==429?"429 Too Many Requests":code==503?"503 Service Unavailable":"400 Bad Request";
 httpd_resp_set_status(r,status);httpd_resp_set_type(r,"application/json");httpd_resp_set_hdr(r,"Cache-Control","no-store");httpd_resp_set_hdr(r,"X-Content-Type-Options","nosniff");return httpd_resp_send(r,body.c_str(),body.length());
}
esp_err_t document(httpd_req_t*r,JsonDocument& d){String out;serializeJson(d,out);return json(r,200,out);}
bool body(httpd_req_t*r,JsonDocument& d,size_t maximum){
 if(r->content_len<1||r->content_len>maximum)return false;String text;text.reserve(r->content_len);size_t left=r->content_len;char buffer[256];while(left){int n=httpd_req_recv(r,buffer,min(left,sizeof buffer));if(n<=0)return false;text.concat(buffer,n);left-=n;}return !deserializeJson(d,text)&&d.is<JsonObject>();
}
bool authorized(httpd_req_t*r){char auth[80]={};httpd_req_get_hdr_value_str(r,"Authorization",auth,sizeof auth);String expected="Bearer "+session;return !session.isEmpty()&&int32_t(millis()-sessionUntil)<0&&strlen(auth)==expected.length()&&equal((uint8_t*)auth,(const uint8_t*)expected.c_str(),expected.length());}
esp_err_t login(httpd_req_t*r){
 if(millis()-window>60000){window=millis();attempts=0;}if(++attempts>3)return json(r,429,"{\"error\":\"Bitte eine Minute warten\"}");
 JsonDocument p;if(!body(r,p,1024))return json(r,400,"{\"error\":\"Anfrage ungültig\"}");
 String saltHex,hashHex,secret;{DeviceGuard guard;saltHex=provision["local_salt"]|"";hashHex=provision["local_password_hash"]|"";secret=provision["local_totp"]|"";}
 uint64_t seconds=String(timeSource())=="ntp"?uint64_t(time(nullptr)):(p["browser_time"]|uint64_t(0));
 if(seconds<1767225600ull||seconds>4102444800ull)return json(r,400,"{\"error\":\"Browserzeit prüfen und erneut anmelden\"}");
 String password=p["password"]|"";uint8_t salt[16],expected[32],actual[32];uint64_t accepted=0;
 if(password.length()>200||!unhex(saltHex,salt,16)||!unhex(hashHex,expected,32))return json(r,401,"{}");
 int rc=mbedtls_pkcs5_pbkdf2_hmac_ext(MBEDTLS_MD_SHA256,(const uint8_t*)password.c_str(),password.length(),salt,16,100000,32,actual);
 if(rc||!equal(expected,actual,32)||!otp(secret,p["code"]|"",seconds,accepted))return json(r,401,"{\"error\":\"Zugangsdaten, Uhrzeit oder 2FA-Code ungültig\"}");
 if(settings.putULong64("otp_step",accepted)!=sizeof(uint64_t))return json(r,503,"{\"error\":\"Anmeldung konnte nicht gespeichert werden\"}");
 lastStep=accepted;acceptBrowserTime(seconds);
 uint8_t random[32];esp_fill_random(random,32);char token[65];for(int i=0;i<32;++i)sprintf(token+i*2,"%02x",random[i]);session=token;sessionUntil=millis()+900000;
 return json(r,200,"{\"token\":\""+session+"\"}");
}
esp_err_t logout(httpd_req_t*r){if(!authorized(r))return json(r,401,"{}");session="";return json(r,200,"{}");}
esp_err_t status(httpd_req_t*r){
 if(!authorized(r))return json(r,401,"{}");JsonDocument d;d["version"]=GOLDI_VERSION;d["time_valid"]=validTime();d["time_source"]=timeSource();if(validTime())d["utc"]=utcNow();d["queue_full"]=queueFull.load();d["queue_corrupt"]=queueCorrupt.load();d["storage_ok"]=storageOK.load();d["ble_dropped_frames"]=droppedFrames();
 d["wifi_connected"]=WiFi.status()==WL_CONNECTED;d["wifi_notice"]=localWifiStatus();d["access_point"]=accessPointActive();d["target"]=GOLDI_TARGET;boardStatus(d.as<JsonObject>());journalStatus(d.as<JsonObject>());
 {DeviceGuard guard;d["sample_interval_s"]=sampleInterval();}
 xSemaphoreTake(readingsLock,portMAX_DELAY);d["metrics"].set(readings);xSemaphoreGive(readingsLock);
 for(JsonPair item:d["metrics"].as<JsonObject>()){auto v=item.value();if(v["received_uptime_ms"].is<uint32_t>())v["stale"]=uint32_t(millis()-v["received_uptime_ms"].as<uint32_t>())>min(v["stale_after_s"]|300u,86400u)*1000;}
 return document(r,d);
}
esp_err_t history(httpd_req_t*r){
 if(!authorized(r))return json(r,401,"{}");char query[100]={},before[32]={};uint64_t cursor=0;
 if(httpd_req_get_url_query_str(r,query,sizeof query)==ESP_OK&&httpd_query_key_value(query,"before",before,sizeof before)==ESP_OK){for(char c:String(before))if(c<'0'||c>'9')return json(r,400,"{}");cursor=strtoull(before,nullptr,10);}
 JsonDocument d;journalHistory(cursor,5,d);if(d["error"].is<String>()){String text;serializeJson(d,text);return json(r,503,text);}return document(r,d);
}
esp_err_t storageAction(httpd_req_t*r){
 if(!authorized(r))return json(r,401,"{}");JsonDocument d;if(!body(r,d,256))return json(r,400,"{}");String error;
 if(!requestStorage(d["operation"]|"",d["confirm"]|false,error)){JsonDocument reply;reply["error"]=error;String text;serializeJson(reply,text);return json(r,409,text);}return json(r,202,"{\"ok\":true}");
}
esp_err_t getConfig(httpd_req_t*r){
 if(!authorized(r))return json(r,401,"{}");JsonDocument d;publicConfiguration(d);
 JsonDocument templates;deserializeJson(templates,R"([{"id":"victron-shunt","name":"Victron SmartShunt","key":true},{"id":"victron-solar","name":"Victron SmartSolar","key":true},{"id":"victron-bmv","name":"Victron BMV-712","key":true},{"id":"victron-orion","name":"Victron Orion-Tr Smart","key":true},{"id":"teltonika-eye","name":"Teltonika EYE Sensor"},{"id":"shelly-ht-zb","name":"Shelly BLU H&T ZB","key":true,"optional_key":true},{"id":"shelly-door-zb","name":"Shelly BLU Door/Window ZB","key":true,"optional_key":true},{"id":"ibeacon","name":"iBeacon"}])");d["templates"].set(templates);return document(r,d);
}
esp_err_t setConfig(httpd_req_t*r){
 if(!authorized(r))return json(r,401,"{}");JsonDocument d;if(!body(r,d,20000))return json(r,400,"{\"error\":\"Konfiguration ungültig oder zu groß\"}");String error;
 if(!saveLocalConfiguration(d.as<JsonObject>(),error)){JsonDocument reply;reply["error"]=error;String text;serializeJson(reply,text);return json(r,409,text);}return json(r,200,"{\"ok\":true}");
}
esp_err_t setWifi(httpd_req_t*r){
 if(!authorized(r))return json(r,401,"{}");JsonDocument input;if(!body(r,input,512))return json(r,400,"{}");String error;
 if(!stageLocalWifi(input.as<JsonObject>(),error)){JsonDocument reply;reply["error"]=error;String text;serializeJson(reply,text);return json(r,409,text);}return json(r,200,"{\"ok\":true,\"notice\":\"WLAN wird geprüft. Der lokale AP bleibt erreichbar.\"}");
}
#include "OnboardingHandlers.h"
esp_err_t asset(httpd_req_t*r){
 if(onboardingActive())return setupPage(r);
 for(const auto&a:WEB_ASSETS){if(String(r->uri)==a.path){httpd_resp_set_type(r,a.mime);httpd_resp_set_hdr(r,"Content-Encoding","gzip");httpd_resp_set_hdr(r,"X-Content-Type-Options","nosniff");httpd_resp_set_hdr(r,"Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'");return httpd_resp_send(r,(const char*)a.data,a.size);}}
 return httpd_resp_send_err(r,HTTPD_404_NOT_FOUND,"Not found");
}
}
bool setupLocal(){
 if(!prepareLocalIdentity())return false;
 cert=provision["local_certificate"]|"";key=provision["local_private_key"]|"";lastStep=settings.getULong64("otp_step",0);
 if(cert.isEmpty()||key.isEmpty()){Serial.println("goldi: local HTTPS needs commissioned certificate and MFA credentials");return false;}
 httpd_ssl_config_t cfg=HTTPD_SSL_CONFIG_DEFAULT();cfg.httpd.max_open_sockets=2;cfg.httpd.max_uri_handlers=16;cfg.httpd.stack_size=12288;cfg.httpd.uri_match_fn=httpd_uri_match_wildcard;
 cfg.servercert=(const uint8_t*)cert.c_str();cfg.servercert_len=cert.length()+1;cfg.prvtkey_pem=(const uint8_t*)key.c_str();cfg.prvtkey_len=key.length()+1;
 httpd_handle_t server=nullptr;if(httpd_ssl_start(&server,&cfg)!=ESP_OK){Serial.println("goldi: local HTTPS startup failed; will retry");return false;}
 struct Route{const char*path;httpd_method_t method;esp_err_t(*handler)(httpd_req_t*);};
 const Route routes[]={{"/local/login",HTTP_POST,login},{"/local/logout",HTTP_POST,logout},{"/local/status",HTTP_GET,status},{"/local/history",HTTP_GET,history},{"/local/configuration",HTTP_GET,getConfig},{"/local/configuration",HTTP_POST,setConfig},{"/local/wifi",HTTP_POST,setWifi},{"/local/storage",HTTP_POST,storageAction},{"/setup",HTTP_GET,setupPage},{"/setup/start",HTTP_POST,setupStart},{"/setup/finish",HTTP_POST,setupFinish},{"/*",HTTP_GET,asset}};
 for(const auto& route:routes){httpd_uri_t u={};u.uri=route.path;u.method=route.method;u.handler=route.handler;if(httpd_register_uri_handler(server,&u)!=ESP_OK){httpd_ssl_stop(server);return false;}}
 return true;
}
