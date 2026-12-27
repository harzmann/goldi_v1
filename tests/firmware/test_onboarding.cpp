// Host contract tests execute the production setup handlers; SDK IO/crypto are doubles.
#include <string>
#include <map>
#include <variant>
#include <cassert>
#include <cstring>
#include <cstdio>
#include <iostream>
#include <vector>
#include <netinet/in.h>
#include "OnboardingPolicy.h"
struct String:std::string{using std::string::string;String(const std::string&s):std::string(s){}String()=default;bool isEmpty()const{return empty();}};
struct Value {
 std::variant<String,bool,uint64_t> data=String{};
 Value&operator=(const String&s){data=s;return *this;}Value&operator=(const char*s){data=String(s);return *this;}Value&operator=(bool b){data=b;return *this;}Value&operator=(uint64_t v){data=v;return *this;}
 String operator|(const char*s)const{auto p=std::get_if<String>(&data);return p?*p:String(s);}String operator|(const String&s)const{return *this|s.c_str();}
 bool operator|(bool d)const{auto p=std::get_if<bool>(&data);return p?*p:d;}uint64_t operator|(uint64_t d)const{auto p=std::get_if<uint64_t>(&data);return p?*p:d;}
};
struct JsonDocument {std::map<std::string,Value> values;Value&operator[](const char*s){return values[s];}bool containsKey(const char*s){return values.count(s);}void set(const JsonDocument&d){values=d.values;}};
JsonDocument provision,input,serialized,committed;void serializeJson(JsonDocument&d,String&s){serialized=d;s="serialized-config";}
struct DeviceGuard{};bool apActive=true,otpValid=true;uint32_t now=100;uint32_t millis(){return now;}
bool accessPointActive(){return apActive;}
bool equal(const uint8_t*a,const uint8_t*b,size_t n){return memcmp(a,b,n)==0;}
void esp_fill_random(void*p,size_t n){static uint8_t v=1;for(size_t i=0;i<n;++i)((uint8_t*)p)[i]=v++;}
struct Wifi {int begins=0;uint32_t softAPIP(){return 0x0104a8c0;}void begin(const char*,const char*){++begins;}}WiFi;
struct Settings {bool fail=false,intent=false;bool getBool(const char*,bool){return intent;}size_t putBool(const char*,bool v){if(fail)return 0;intent=v;return 1;}bool remove(const char*){if(fail)return false;intent=false;return true;}size_t putString(const char*,const String&s){if(fail)return 0;committed=serialized;return s.length();}}settings;
String session="old-session";uint32_t window=0,attempts=0;uint64_t browserTime=0;
bool otp(const String&,const String&,uint64_t,uint64_t&accepted){accepted=1;return otpValid;}
void acceptBrowserTime(uint64_t t){browserTime=t;}
constexpr int MBEDTLS_MD_SHA256=1;
int mbedtls_pkcs5_pbkdf2_hmac_ext(int,const uint8_t*,size_t,const uint8_t*,size_t,unsigned,unsigned,uint8_t*out){memset(out,7,32);return 0;}
using esp_err_t=int;constexpr int ESP_OK=0;static const char ONBOARDING_PAGE[]="wizard",GOLDI_PORTAL_CA[]="public-ca";
struct PowerCut{};std::vector<uint8_t> volume(2048,255);bool readFail=false;
struct Partition{size_t size=volume.size();}partition;
constexpr int ESP_PARTITION_TYPE_DATA=1,ESP_PARTITION_SUBTYPE_DATA_SPIFFS=2;
Partition*esp_partition_find_first(int,int,const char*){return &partition;}
int esp_partition_read(Partition*,size_t at,uint8_t*out,size_t n){if(readFail)return -1;memcpy(out,volume.data()+at,n);return 0;}
struct FS{bool mounted=false,cut=false;int formats=0;bool begin(bool){return mounted;}bool format(){++formats;volume[0]=0;if(cut)throw PowerCut{};mounted=true;return true;}}LittleFS;
#include "MountProduction.h"
struct httpd_req_t {std::map<std::string,std::string> headers{{"Host","192.168.4.1"},{"Origin","https://192.168.4.1"}};bool ap=true;int status=0;String response;};
httpd_req_t*active=nullptr;int httpd_req_to_sockfd(httpd_req_t*r){active=r;return 0;}
int fakeGetSockName(int,sockaddr*addr,socklen_t*){auto*a=(sockaddr_in*)addr;a->sin_family=AF_INET;a->sin_addr.s_addr=active->ap?WiFi.softAPIP():0x0100007f;return 0;}
int httpd_req_get_hdr_value_str(httpd_req_t*r,const char*k,char*out,size_t n){auto it=r->headers.find(k);if(it==r->headers.end()||it->second.size()>=n)return -1;strcpy(out,it->second.c_str());return 0;}
size_t httpd_req_get_hdr_value_len(httpd_req_t*r,const char*k){return r->headers[k].size();}
void httpd_resp_set_status(httpd_req_t*,const char*){}void httpd_resp_set_type(httpd_req_t*,const char*){}void httpd_resp_set_hdr(httpd_req_t*,const char*,const char*){}
int httpd_resp_send(httpd_req_t*r,const char*s,size_t n){r->response=std::string(s,n);return 0;}
int json(httpd_req_t*r,int code,const String&s){r->status=code;r->response=s;return 0;}
int document(httpd_req_t*r,JsonDocument&){r->status=200;return 0;}
bool body(httpd_req_t*,JsonDocument&d,size_t){d.set(input);return true;}
#define getsockname fakeGetSockName
#include "OnboardingHandlers.h"
#undef getsockname
void reset(){provision={};provision["onboarding_pending"]=true;provision["hostname"]="goldi-test";provision["ap_password"]="goldi_service#1205";input={};window=now;attempts=0;setupToken="";setupSecret="";settings.fail=false;otpValid=true;apActive=true;}
int main(){
 using namespace goldiSetup;
 assert(fresh(false,false,false)&&!fresh(true,false,false)&&!fresh(false,true,false)&&!fresh(false,false,true));
 uint8_t bytes[]={255,255,255};assert(erased(bytes,3));bytes[1]=0;assert(!erased(bytes,3));
 assert(password("123456789012")&&!password("short")&&!password(std::string(129,'x'))&&!password(std::string("123456789012\0x",14)));
 assert(wifi("","")&&wifi("open","")&&wifi("ssid","12345678")&&!wifi("","12345678")&&!wifi(std::string(33,'x'),"")&&!wifi("ssid","short"));
 assert(portal("","")&&!portal("",std::string(32,'x'))&&!portal("not-a-uuid",std::string(32,'x'))&&portal("12345678-1234-1234-1234-123456789abc",std::string(32,'x')));
 reset();httpd_req_t r;r.ap=false;setupStart(&r);assert(r.status==409&&setupToken.empty());r.ap=true;r.headers["Origin"]="https://evil.example";setupStart(&r);assert(r.status==409);r.headers["Origin"]="https://192.168.4.1";
 input["ap_password"]="wrong";setupStart(&r);assert(r.status==401&&setupToken.empty());input["ap_password"]="goldi_service#1205";setupStart(&r);assert(r.status==200&&setupSecret.length()==32&&setupToken.length()==64);
 input={};input["password"]="a local password";input["ssid"]="Test";input["wifi_password"]="12345678";input["code"]="123456";input["browser_time"]=uint64_t(1800000000);r.headers["Authorization"]="Bearer "+setupToken;
 now+=60001;settings.fail=true;setupFinish(&r);assert(r.status==503&&onboardingActive()&&WiFi.begins==0&&!setupToken.empty());
 settings.fail=false;otpValid=false;setupFinish(&r);assert(r.status==400&&onboardingActive());otpValid=true;now+=60001;setupFinish(&r);assert(r.status==200&&!onboardingActive()&&setupToken.empty()&&setupSecret.empty()&&session.empty()&&WiFi.begins==1&&browserTime==1800000000);
 assert((committed["local_totp"]|"").length()==32&&(committed["local_password_hash"]|"").length()==64&&(committed["ap_password"]|"")=="goldi_service#1205");
 setupStart(&r);assert(r.status==409);setupFinish(&r);assert(r.status==409);
 reset();input["ap_password"]="goldi_service#1205";setupStart(&r);r.headers["Authorization"]="Bearer "+setupToken;now+=1800001;setupFinish(&r);assert(r.status==401&&onboardingActive());
 reset();input["ap_password"]="wrong";for(int i=0;i<4;++i)setupStart(&r);assert(r.status==429);
 reset();provision["local_password_hash"]="existing";assert(!onboardingActive());reset();provision["device_token"]="existing";assert(!onboardingActive());
 settings.fail=false;settings.intent=false;assert(mountInternalStorage()&&LittleFS.formats==1&&!settings.intent);
 LittleFS={};settings.intent=false;assert(!mountInternalStorage()&&LittleFS.formats==0); // Nonblank, unmountable data must survive.
 std::fill(volume.begin(),volume.end(),255);LittleFS={};LittleFS.cut=true;try{mountInternalStorage();assert(false);}catch(PowerCut&){}assert(settings.intent&&LittleFS.formats==1);
 LittleFS.cut=false;assert(mountInternalStorage()&&LittleFS.formats==2&&!settings.intent);
 settings.intent=true;settings.fail=true;assert(!mountInternalStorage()&&LittleFS.formats==2);settings.fail=false;assert(mountInternalStorage()&&!settings.intent&&LittleFS.formats==2);
 LittleFS={};std::fill(volume.begin(),volume.end(),255);readFail=true;assert(!mountInternalStorage()&&!settings.intent&&LittleFS.formats==0);
 std::cout<<"Setup handlers: AP/origin gate, password, expiry/rate limits, failed persistence, OTP gate, atomic completion and closed-after-completion; policy, interrupted first format and protected existing filesystem passed\n";
}
