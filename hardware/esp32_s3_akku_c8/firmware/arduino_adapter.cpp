#include <Arduino.h>
#include <Wire.h>
#include "c3_status_leds.h"
struct WireBus {
 bool write(uint8_t a,uint8_t r,uint8_t v){ Wire.beginTransmission(a);Wire.write(r);Wire.write(v);return Wire.endTransmission()==0; }
 bool read(uint8_t a,uint8_t r,uint8_t& v){Wire.beginTransmission(a);Wire.write(r);if(Wire.endTransmission(false)!=0)return false;if(Wire.requestFrom(a,uint8_t(1))!=1)return false;v=Wire.read();return true;}
};
WireBus bus; C3Leds<WireBus> leds(bus);
// Integrate these functions into the existing application; this file is an adapter example.
bool c3StatusBegin(){Wire.begin(8,9,100000);return leds.begin();}
bool c3StatusTick(bool confirmedFull,bool softwareFault,bool wifiConnected,bool bleConnected){
 C3Status s;
 s.charging=digitalRead(21)==LOW && digitalRead(16)==LOW;
 s.full=confirmedFull; // supply a verified end-of-charge state from the application
 s.fault=softwareFault;s.wifi=wifiConnected;s.bluetooth=bleConnected;
 return leds.update(millis(),s);
}
// Application must configure GPIO16 and21 as INPUT (external 100k pullups on carrier).
// Do not call Wire.begin again when reusing an already configured shared I2C bus.
