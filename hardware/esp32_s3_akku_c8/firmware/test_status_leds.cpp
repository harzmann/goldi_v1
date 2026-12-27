#include "c3_status_leds.h"
#include <assert.h>
struct Bus {
  bool ok=true; uint8_t input=0xFF, last=0;
  bool write(uint8_t a,uint8_t r,uint8_t v){assert(a==0x41); if(r==1)last=v; return ok;}
  bool read(uint8_t a,uint8_t r,uint8_t& v){assert(a==0x41 && r==0);v=input;return ok;}
};
int main(){
 C3Status s; assert(c3LedOutputs(0,s)==0xFF);
 s.full=true;assert(!(c3LedOutputs(600,s)&1));
 s.charging=true; assert(!(c3LedOutputs(0,s)&1));assert(c3LedOutputs(500,s)&1);
 s.fault=true;assert(c3LedOutputs(125,s)&1);assert(!(c3LedOutputs(250,s)&1));
 s.wifi=true;s.bluetooth=true;assert(!(c3LedOutputs(0,s)&6));
 Bus b;C3Leds<Bus> leds(b);assert(leds.begin());assert(b.last==0xFF);
 b.input=0xF7;s={};assert(leds.update(0,s));assert(!(b.last&1));
 assert(leds.update(125,s));assert(b.last&1);b.ok=false;assert(!leds.update(0,s));
 Bus bad;bad.ok=false;C3Leds<Bus> fail(bad);assert(!fail.begin());assert(!fail.update(0,s));
}
