// Optional sensor module. No physical input/output pin is enabled by default.
#include <Arduino.h>
#include <ArduinoJson.h>
#include <Preferences.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEAdvertising.h>
#include <Update.h>
#include <esp_ota_ops.h>
#include <mbedtls/pk.h>
#include <mbedtls/base64.h>
#include <mbedtls/sha256.h>
#include "ModuleProtocol.h"
#include "ota_public_key.h"
using namespace goldiModule;
constexpr const char* VERSION="0.1.0";
extern "C" bool verifyRollbackLater(){return true;}
bool bootHealthy=false;
Preferences prefs;JsonDocument config;uint8_t moduleKey[32];uint32_t boot,seq=0,nextSample=0;
String currentNonce,expectedSHA,serialLine;uint32_t otaSize=0,otaOffset=0,otaDeadline=0;bool otaActive=false,reboot=false;
mbedtls_sha256_context otaHash;BLECharacteristic*control;BLEAdvertising*advertiser;
void reply(bool ok,const String& detail){currentNonce=nonce();JsonDocument d;d["ok"]=ok;d["detail"]=detail;d["nonce"]=currentNonce;d["offset"]=otaOffset;String wire;serializeJson(d,wire);control->setValue(wire);}
bool beginOTA(JsonObject m){
 if(!bootHealthy)return false;
 String target=m["target"]|"",version=m["version"]|"",sha=m["sha256"]|"",signature=m["signature"]|"";size_t size=m["size"]|0;
 if(target!="esp32s3-module"||version==VERSION||size<1000||size>3*1024*1024||sha.length()!=64)return false;
 String canonical=target+"\n"+version+"\n"+String(size)+"\n"+sha;uint8_t digest[32],sig[100];size_t sigSize;
 mbedtls_sha256((uint8_t*)canonical.c_str(),canonical.length(),digest,0);
 if(mbedtls_base64_decode(sig,sizeof sig,&sigSize,(uint8_t*)signature.c_str(),signature.length()))return false;
 mbedtls_pk_context pk;mbedtls_pk_init(&pk);int rc=mbedtls_pk_parse_public_key(&pk,(uint8_t*)OTA_PUBLIC_KEY,strlen(OTA_PUBLIC_KEY)+1);
 if(!rc)rc=mbedtls_pk_verify(&pk,MBEDTLS_MD_SHA256,digest,32,sig,sigSize);mbedtls_pk_free(&pk);if(rc)return false;
 if(otaActive){Update.abort();mbedtls_sha256_free(&otaHash);otaActive=false;}
 if(!Update.begin(size))return false;
 mbedtls_sha256_init(&otaHash);mbedtls_sha256_starts(&otaHash,0);otaSize=size;otaOffset=0;expectedSHA=sha;otaActive=true;otaDeadline=millis()+300000;return true;
}
class ControlCallbacks:public BLECharacteristicCallbacks{
 void onWrite(BLECharacteristic*c)override{
  String wire=c->getValue();JsonDocument request;if(wire.length()>512||deserializeJson(request,wire)){reply(false,"Bad command");return;}
  String challenge=request["nonce"]|"",body=request["body"]|"";uint8_t supplied[32],expected[32];String text=challenge+"\n"+body;
  hmac(moduleKey,(uint8_t*)text.c_str(),text.length(),expected);
  if(currentNonce.isEmpty()||challenge!=currentNonce||!hex(request["mac"]|"",supplied,32)||!equal(supplied,expected,32)){reply(false,"Authentication failed");return;}
  currentNonce="";JsonDocument command;if(deserializeJson(command,body)){reply(false,"Bad payload");return;}
  String op=command["operation"]|"";
  if(op=="read_status"){reply(true,String("version=")+VERSION+" boot="+String(boot));return;}
  if(op=="configure"){
   int seconds=command["sample_interval_s"]|60;if(seconds<60||seconds>3600){reply(false,"Interval out of bounds");return;}
   config["sample_interval_s"]=seconds;String saved;serializeJson(config,saved);prefs.putString("config",saved);reply(true,"Reporting interval stored");return;
  }
  if(op=="output_set"){
   int pin=config["output_pin"]|-1;if(pin<0||pin>48){reply(false,"No output commissioned");return;}
   bool enabled=command["value"]|false;digitalWrite(pin,enabled?HIGH:LOW);reply(true,enabled?"Output on":"Output off");return;
  }
  if(op=="ota_begin"){reply(beginOTA(command["manifest"].as<JsonObject>()),"OTA begin");return;}
  if(op=="ota_finish"){
   if(!otaActive||otaOffset!=otaSize){reply(false,"Incomplete image");return;}
   uint8_t hash[32];mbedtls_sha256_finish(&otaHash,hash);mbedtls_sha256_free(&otaHash);otaActive=false;
   if(toHex(hash,32)!=expectedSHA){Update.abort();reply(false,"Image hash mismatch");return;}
   reboot=Update.end(false)&&Update.isFinished();reply(reboot,"Verified; reboot pending");return;
  }
  reply(false,"Unsupported operation");
 }
};
class DataCallbacks:public BLECharacteristicCallbacks{
 void onWrite(BLECharacteristic*c)override{
  String wire=c->getValue();if(!otaActive||wire.length()<5||wire.length()>184)return;
  auto p=(const uint8_t*)wire.c_str();uint32_t offset=le(p,4);size_t n=wire.length()-4;
  if(offset!=otaOffset||otaOffset+n>otaSize){reply(false,"Unexpected chunk offset");return;}
  uint8_t bytes[180];memcpy(bytes,p+4,n);
  if(Update.write(bytes,n)!=n){Update.abort();otaActive=false;reply(false,"Flash write failed");return;}
  mbedtls_sha256_update(&otaHash,p+4,n);otaOffset+=n;otaDeadline=millis()+300000;reply(true,"Chunk stored");
 }
};
class ServerCallbacks:public BLEServerCallbacks{void onDisconnect(BLEServer*)override{if(otaActive){Update.abort();mbedtls_sha256_free(&otaHash);otaActive=false;}reply(true,"Ready");advertiser->start();}};
void setup(){
 Serial.begin(115200);prefs.begin("goldi-module",false);deserializeJson(config,prefs.getString("config","{}"));
 boot=prefs.getUInt("boot",0)+1;if(!boot){Serial.println("Boot counter exhausted; re-provision ID/key");while(true)delay(1000);}prefs.putUInt("boot",boot);
 if(!hex(config["key"]|"",moduleKey,32)||!(config["id"]|0)){Serial.println("Module provisioning required via USB JSON");return;}
 int output=config["output_pin"]|-1;if(output>=0&&output<=48){digitalWrite(output,LOW);pinMode(output,OUTPUT);}
 BLEDevice::init("goldi-module");BLEDevice::setMTU(517);auto server=BLEDevice::createServer();server->setCallbacks(new ServerCallbacks);
 auto service=server->createService(SERVICE);control=service->createCharacteristic(CONTROL,BLECharacteristic::PROPERTY_READ|BLECharacteristic::PROPERTY_WRITE);control->setCallbacks(new ControlCallbacks);
 auto data=service->createCharacteristic(DATA,BLECharacteristic::PROPERTY_WRITE);data->setCallbacks(new DataCallbacks);reply(true,"Ready");service->start();advertiser=BLEDevice::getAdvertising();
 // Connectable advertising allows optional commands; data fits a legacy frame.
}
void loop(){
 while(Serial.available()){char c=Serial.read();if(c=='\n'){JsonDocument d;if(!deserializeJson(d,serialLine)&&d["op"]=="provision"&&d["config"].is<JsonObject>()){String text;serializeJson(d["config"],text);prefs.putString("config",text);Serial.println("{\"ok\":true}");delay(100);ESP.restart();}serialLine="";}else if(serialLine.length()<3000)serialLine+=c;}
 if(!advertiser){delay(20);return;}
 if(!bootHealthy&&millis()>30000){esp_ota_mark_app_valid_cancel_rollback();bootHealthy=true;}
 if(reboot){delay(500);ESP.restart();}
 if(otaActive&&int32_t(millis()-otaDeadline)>=0){Update.abort();mbedtls_sha256_free(&otaHash);otaActive=false;reply(false,"OTA timeout");}
 if(!otaActive&&int32_t(millis()-nextSample)>=0){
  nextSample=millis()+1000UL*constrain(config["sample_interval_s"]|60,60,3600);uint16_t type=config["data_type"]|0x7f01;int pin=config["input_pin"]|-1;int16_t value;
  if(type==0x7f01)value=int16_t(seq%100);else if(pin>=0&&pin<=20)value=analogRead(pin);else{delay(20);return;}
  uint8_t frameBytes[26];frame(frameBytes,config["id"],boot,++seq,type,value,moduleKey);
  BLEAdvertisementData adv;adv.setFlags(6);adv.setManufacturerData(String((const char*)frameBytes,sizeof frameBytes));advertiser->stop();advertiser->setAdvertisementData(adv);advertiser->start();
 }
 delay(20);
}
