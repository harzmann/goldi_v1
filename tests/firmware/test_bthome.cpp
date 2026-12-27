#include "BTHomeValues.h"
#include <cassert>
#include <cmath>
#include <random>
int main(){
 using namespace goldiBTHome;Values v;
 // Public BTHome temperature/humidity encoding example: 25.00 C, 50.55 %.
 uint8_t sample[]={0x02,0xc4,0x09,0x03,0xbf,0x13};assert(parse(sample,sizeof sample,v));assert(v.temperature&&v.humidity&&v.temperatureC==25&&fabs(v.humidityPercent-50.55)<.001);
 uint8_t negative[]={0x02,0x2e,0xfb};assert(parse(negative,sizeof negative,v)&&v.temperatureC==-12.34f);
 uint8_t door[]={0x00,0x7f,0x01,0x64,0x2d,0x01,0x3f,0x84,0x03};assert(parse(door,sizeof door,v)&&v.packetId==127&&v.batteryPercent==100&&v.open&&v.rotationDegrees==90);
 uint8_t closed[]={0x2d,0};assert(parse(closed,2,v)&&!v.open);
 uint8_t truncated[]={2,0};assert(!parse(truncated,2,v));
 uint8_t invalid[]={1,101,0x2d,2};assert(!parse(invalid,4,v));
 // All prefixes, arbitrary unknown objects and bounded random frames under sanitizers.
 std::mt19937 rng(12345);uint8_t random[64];for(int i=0;i<100000;++i){for(auto& byte:random)byte=rng();parse(random,rng()%65,v);}
}
