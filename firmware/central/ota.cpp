#include "goldi.h"
#include "ota_public_key.h"
#include <Update.h>
#include <mbedtls/pk.h>
#include <mbedtls/sha256.h>
#include <mbedtls/base64.h>
bool sendModuleCommand(JsonObject,String&);
bool updateModule(JsonObject,String&);
bool performOTA(const String& release){
 String result;if(!api("GET","/api/device/releases/"+release+"/manifest","",result))return false;
 JsonDocument m;if(deserializeJson(m,result))return false;
 String target=m["target"]|"",version=m["version"]|"",sha=m["sha256"]|"",signature=m["signature"]|"";
 size_t size=m["size"]|0;if(target!=GOLDI_TARGET||size<1000||size>GOLDI_OTA_MAX||sha.length()!=64||version==GOLDI_VERSION)return false;
 String canonical=target+"\n"+version+"\n"+String(size)+"\n"+sha;uint8_t digest[32],sig[100];size_t sigSize=0;
 mbedtls_sha256((const uint8_t*)canonical.c_str(),canonical.length(),digest,0);
 if(mbedtls_base64_decode(sig,sizeof sig,&sigSize,(const uint8_t*)signature.c_str(),signature.length()))return false;
 mbedtls_pk_context pk;mbedtls_pk_init(&pk);int rc=mbedtls_pk_parse_public_key(&pk,(const uint8_t*)OTA_PUBLIC_KEY,strlen(OTA_PUBLIC_KEY)+1);
 if(!rc)rc=mbedtls_pk_verify(&pk,MBEDTLS_MD_SHA256,digest,32,sig,sigSize);mbedtls_pk_free(&pk);if(rc)return false;
 String ca,base,token,deviceId;{DeviceGuard guard;ca=provision["server_ca"]|"";base=provision["server_url"]|"";token=provision["device_token"]|"";deviceId=provision["device_id"]|"";}
 WiFiClientSecure client;client.setCACert(ca.c_str());HTTPClient http;http.setTimeout(15000);
 String url=base+"/api/device/releases/"+release+"/image";
 if(!http.begin(client,url))return false;
 http.addHeader("Authorization","Bearer "+token);http.addHeader("X-Goldi-Device-Id",deviceId);
 if(http.GET()!=200||http.getSize()!=int(size)||!Update.begin(size)){http.end();return false;}
 mbedtls_sha256_context hash;mbedtls_sha256_init(&hash);mbedtls_sha256_starts(&hash,0);size_t total=0;uint8_t buffer[2048];uint32_t last=millis();bool good=true;
 auto stream=http.getStreamPtr();while(total<size){
  int n=stream->readBytes(buffer,min(sizeof buffer,size-total));
  if(n>0){last=millis();mbedtls_sha256_update(&hash,buffer,n);if(Update.write(buffer,n)!=size_t(n)){good=false;break;}total+=n;}
  else if(millis()-last>15000){good=false;break;}
  delay(1);
 }
 mbedtls_sha256_finish(&hash,digest);mbedtls_sha256_free(&hash);http.end();char hex[65];for(int i=0;i<32;++i)sprintf(hex+i*2,"%02x",digest[i]);
 if(!good||total!=size||sha!=hex){Update.abort();return false;}
 return Update.end(false)&&Update.isFinished(); // Caller records pending result before restart.
}
void serviceJobs(){
 String pending=settings.getString("ota_job","");String reply;
 if(pending.length()){
  bool changed=settings.getString("ota_from","")!=GOLDI_VERSION;
  bool healthy=internalStorageOK;
  String r=String("{\"state\":\"")+(changed&&healthy?"applied":"failed")+"\",\"result\":{\"boot_version\":\""+GOLDI_VERSION+"\"}}";
  if(api("POST","/api/device/jobs/"+pending+"/result",r,reply))settings.remove("ota_job");else return;
 }
 String result;if(!api("GET","/api/device/jobs","",result))return;JsonDocument jobs;if(deserializeJson(jobs,result))return;
 for(JsonObject job:jobs.as<JsonArray>()){
  if(processSettingsJob(job))return;
  String id=job["id"]|"",kind=job["kind"]|"";bool success=false;
  if(kind=="firmware_update"&&job["payload"]["module_id"].isNull())success=performOTA(job["payload"]["release_id"]|"");
  JsonDocument r;r["state"]=success?"delivered":"rejected";r["result"]["detail"]=success?"Image geprüft; Neustart ausstehend":"Nicht unterstützter oder fehlgeschlagener Zentralen-Auftrag";String body;serializeJson(r,body);
  if(success){settings.putString("ota_job",id);settings.putString("ota_from",GOLDI_VERSION);}
  api("POST","/api/device/jobs/"+id+"/result",body,result);
  if(success){delay(100);ESP.restart();}
 }
}
