#pragma once
#include <stdint.h>
#include <stddef.h>
// BTHome v2 object parser. Authentication is performed by the receiver before this call.
namespace goldiBTHome {
struct Values {bool temperature=false,humidity=false,battery=false,contact=false,rotation=false,light=false,packet=false;float temperatureC=0,humidityPercent=0,rotationDegrees=0;uint8_t batteryPercent=0,lightLevel=0,packetId=0;bool open=false;};
inline uint16_t u16(const uint8_t*p){return uint16_t(p[0])|(uint16_t(p[1])<<8);}
inline bool parse(const uint8_t*p,size_t n,Values& out){
 Values v;size_t i=0;
 while(i<n){uint8_t id=p[i++];size_t len=0;
  switch(id){case 0:case 1:case 0x15:case 0x1e:case 0x2d:case 0x2e:case 0x3a:case 0x64:len=1;break;
   case 2:case 3:case 0x3f:case 0x45:case 0xf0:len=2;break;
   case 5:case 0xf2:len=3;break;case 0xf1:len=4;break;default:out=v;return v.temperature||v.humidity||v.contact||v.battery;}
  if(i+len>n)return false;
  const uint8_t*q=p+i;
  switch(id){
   case 0:v.packet=true;v.packetId=q[0];break;
   case 1:if(q[0]<=100){v.battery=true;v.batteryPercent=q[0];}break;
   case 2:v.temperature=true;v.temperatureC=int16_t(u16(q))/100.0f;break;
   case 0x45:v.temperature=true;v.temperatureC=int16_t(u16(q))/10.0f;break;
   case 3:if(u16(q)<=10000){v.humidity=true;v.humidityPercent=u16(q)/100.0f;}break;
   case 0x2e:if(q[0]<=100){v.humidity=true;v.humidityPercent=q[0];}break;
   case 0x2d:if(q[0]<=1){v.contact=true;v.open=q[0]!=0;}break;
   case 0x3f:v.rotation=true;v.rotationDegrees=int16_t(u16(q))/10.0f;break;
   case 0x64:if(q[0]<=2){v.light=true;v.lightLevel=q[0];}break;
  }i+=len;
 }out=v;return v.temperature||v.humidity||v.contact||v.battery;
}
}
