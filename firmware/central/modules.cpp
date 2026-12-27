#include "goldi.h"
#include "ModuleProtocol.h"
#include <BLEDevice.h>
#include <BLEClient.h>
using namespace goldiModule;
void resumeReceiver();
namespace {
bool exchange(BLERemoteCharacteristic*control,const uint8_t*key,JsonDocument& command,String& detail){
 JsonDocument challenge;if(deserializeJson(challenge,control->readValue()))return false;
 String body;serializeJson(command,body);String text=challenge["nonce"].as<String>()+"\n"+body;uint8_t tag[32];hmac(key,(uint8_t*)text.c_str(),text.length(),tag);
 JsonDocument request;request["nonce"]=challenge["nonce"];request["body"]=body;request["mac"]=toHex(tag,32);String wire;serializeJson(request,wire);
 if(wire.length()>500){detail="Command exceeds module MTU";return false;}
 control->writeValue((uint8_t*)wire.c_str(),wire.length(),true);JsonDocument response;if(deserializeJson(response,control->readValue()))return false;
 detail=response["detail"]|"No result";return response["ok"]|false;
}
}
void decodeModule(const char*mac,const uint8_t*p,size_t n){
 if(n!=26||p[0]!=255||p[1]!=255||p[2]!='G'||p[3]!=1)return;
 uint16_t id=le(p+4,2);uint32_t boot=le(p+6,4),seq=le(p+10,4);
 for(JsonObject m:sensorConfig["modules"].as<JsonArray>()){
  if(m["id"].as<uint16_t>()!=id||!String(m["mac"]|"").equalsIgnoreCase(mac))continue;
  uint8_t key[32],tag[32];if(!hex(m["key"]|"",key,32))return;hmac(key,p,18,tag);if(!equal(tag,p+18,8))return;
  String pref="m"+String(id);uint64_t cursor=(uint64_t(boot)<<32)|seq;
  if(cursor<=settings.getULong64(pref.c_str(),0))return;
  JsonDocument batch;batch["event_id"]="m-"+String(id)+"-"+String(boot)+"-"+String(seq);
  auto v=batch["metrics"]["module:"+String(id)].to<JsonObject>();v["name"]=m["name"]|"Modul";v["source"]="goldi-module";v["data_type"]=le(p+14,2);v["value"]=int16_t(le(p+16,2));v["boot"]=boot;v["sequence"]=seq;
  v["synthetic"]=le(p+14,2)==0x7f01;v["time_basis"]="central-reception";batch["events"].to<JsonArray>();batch["status"].to<JsonObject>();
  if(enqueue(batch)){
   settings.putULong64(pref.c_str(),cursor);
   xSemaphoreTake(readingsLock,portMAX_DELAY);readings["module:"+String(id)].set(v);xSemaphoreGive(readingsLock);
  }return;
 }
}
bool sendModuleCommand(JsonObject payload,String& detail){
 JsonObject selected;for(JsonObject m:sensorConfig["modules"].as<JsonArray>())if(String(m["id"].as<unsigned>())==payload["module_id"].as<String>())selected=m;
 if(selected.isNull()){detail="Module is not provisioned";return false;}
 uint8_t key[32];if(!hex(selected["key"]|"",key,32)){detail="Module key missing";return false;}
 BLEDevice::getScan()->stop();BLEClient*client=BLEDevice::createClient();bool ok=false;
 if(client->connect(BLEAddress(selected["mac"].as<String>()),0,10000)){
  client->setMTU(517);
  auto service=client->getService(SERVICE);auto control=service?service->getCharacteristic(CONTROL):nullptr;
  if(control){
   JsonDocument challenge;if(!deserializeJson(challenge,control->readValue())){
    String nonce=challenge["nonce"]|"";String body;serializeJson(payload,body);String signedText=nonce+"\n"+body;uint8_t tag[32];hmac(key,(uint8_t*)signedText.c_str(),signedText.length(),tag);
    JsonDocument request;request["nonce"]=nonce;request["body"]=body;request["mac"]=toHex(tag,32);String wire;serializeJson(request,wire);
    if(wire.length()<=500){control->writeValue((uint8_t*)wire.c_str(),wire.length(),true);JsonDocument response;
     if(!deserializeJson(response,control->readValue())){ok=response["ok"]|false;detail=response["detail"]|"No result";}
    }else detail="Command exceeds module MTU";
   }
  }client->disconnect();
 }else detail="Module unavailable";
 delete client;resumeReceiver();return ok;
}
bool updateModule(JsonObject payload,String& detail){
 JsonObject selected;for(JsonObject m:sensorConfig["modules"].as<JsonArray>())if(String(m["id"].as<unsigned>())==payload["module_id"].as<String>())selected=m;
 uint8_t key[32];if(selected.isNull()||!hex(selected["key"]|"",key,32)){detail="Module not provisioned";return false;}
 String release=payload["release_id"]|"",result;if(!api("GET","/api/device/releases/"+release+"/manifest","",result))return false;
 JsonDocument manifest;if(deserializeJson(manifest,result)||manifest["target"]!="esp32s3-module"){detail="Wrong module target";return false;}
 BLEDevice::getScan()->stop();BLEClient*client=BLEDevice::createClient();bool ok=false;
 if(client->connect(BLEAddress(selected["mac"].as<String>()),0,10000)){
  client->setMTU(517);
  auto service=client->getService(SERVICE);auto ctl=service?service->getCharacteristic(CONTROL):nullptr;auto data=service?service->getCharacteristic(DATA):nullptr;
  if(ctl&&data){
   JsonDocument command;command["operation"]="ota_begin";command["manifest"].set(manifest);command["manifest"].remove("id");
   if(exchange(ctl,key,command,detail)){
    WiFiClientSecure secure;String ca=provision["server_ca"]|"";secure.setCACert(ca.c_str());HTTPClient http;http.setTimeout(15000);
    String url=provision["server_url"].as<String>()+"/api/device/releases/"+release+"/image";
    if(http.begin(secure,url)){
     http.addHeader("Authorization","Bearer "+provision["device_token"].as<String>());http.addHeader("X-Goldi-Device-Id",provision["device_id"].as<String>());
     size_t size=manifest["size"]|0,offset=0;
     if(http.GET()==200&&http.getSize()==int(size)){
      auto stream=http.getStreamPtr();uint8_t chunk[184];ok=true;
      while(offset<size){size_t want=min(size_t(180),size-offset);int n=stream->readBytes(chunk+4,want);if(n!=int(want)){ok=false;break;}
       put(chunk,offset,4);data->writeValue(chunk,n+4,true);JsonDocument ack;if(deserializeJson(ack,ctl->readValue())||!ack["ok"].as<bool>()||ack["offset"].as<size_t>()!=offset+n){ok=false;break;}offset+=n;delay(1);
      }
      if(ok){command.clear();command["operation"]="ota_finish";ok=exchange(ctl,key,command,detail);}
     }http.end();
    }
   }
  }client->disconnect();
 }delete client;resumeReceiver();return ok;
}
