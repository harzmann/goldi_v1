// Compile/link measurement only. Never flash this probe image onto a device.
#include "goldi.h"
#ifndef GOLDI_FOOTPRINT
#define GOLDI_FOOTPRINT 0
#endif
#if GOLDI_FOOTPRINT
#include <Wire.h>
#include <SPI.h>
#include <SD.h>
#include <RtcPCF8563.h>
#include <SSD1306Ascii.h>
#include <SSD1306AsciiWire.h>
namespace {
RtcPCF8563<TwoWire> rtc(Wire);
SSD1306AsciiWire oled(Wire);
bool card=false,clockOK=false;
uint32_t lastTick=0;
bool regWrite(uint8_t reg,uint8_t value){Wire.beginTransmission(0x20);Wire.write(reg);Wire.write(value);return Wire.endTransmission()==0;}
uint8_t regRead(uint8_t reg){Wire.beginTransmission(0x20);Wire.write(reg);if(Wire.endTransmission()!=0||Wire.requestFrom(uint8_t(0x20),uint8_t(1))!=1)return 0xff;return Wire.read();}
}
#endif
void hardwareFootprintSetup(){
 Serial.println("goldi library footprint probe: DO NOT FLASH");
#if GOLDI_FOOTPRINT
 Wire.begin(12,11);Wire.setClock(100000);
 // Include the B5 expander path needed to power the SD card, preserving other bits.
 uint8_t output=regRead(0x03);regWrite(0x03,output&~0x02);regWrite(0x07,regRead(0x07)&~0x02);regWrite(0x03,output|0x02);
 rtc.Begin(12,11);clockOK=rtc.IsDateTimeValid()&&rtc.GetIsRunning();
 oled.begin(Serial.peek()=='h'?&SH1106_128x64:&Adafruit128x64,0x3c);oled.setFont(System5x7);oled.clear();oled.println("goldi status");
 SPI.begin(8,7,9,44);card=SD.begin(44,SPI,4000000,"/sd",5,false);
 if(card){Serial.println(SD.cardSize());Serial.println(SD.totalBytes());Serial.println(SD.usedBytes());}
#endif
}
void hardwareFootprintTick(){
#if GOLDI_FOOTPRINT
 if(uint32_t(millis()-lastTick)<1000)return;lastTick=millis();
 RtcDateTime date=rtc.GetDateTime();clockOK=rtc.IsDateTimeValid()&&rtc.GetIsRunning();
 if(validTime()&&Serial.peek()=='T'){RtcDateTime next;next.InitWithUnix32Time(uint32_t(time(nullptr)));rtc.SetDateTime(next);rtc.SetIsRunning(true);}
 oled.setCursor(0,0);oled.print(clockOK?"RTC OK ":"RTC ?? ");oled.print(date.Hour());oled.print(':');oled.println(date.Minute());oled.print(card?"SD OK ":"SD ?? ");oled.println(regRead(0x00));oled.println(regRead(0x01));
 if(!card)return;
 File file=SD.open("/goldi-footprint.tmp",FILE_APPEND);
 if(file){file.write(reinterpret_cast<const uint8_t*>("sample\n"),7);file.flush();file.close();}
 file=SD.open("/goldi-footprint.tmp",FILE_READ);uint8_t block[512];if(file){Serial.println(file.size());file.seek(0);Serial.write(block,file.read(block,sizeof block));file.close();}
 if(SD.exists("/goldi-footprint.bin"))SD.remove("/goldi-footprint.bin");SD.rename("/goldi-footprint.tmp","/goldi-footprint.bin");
 File dir=SD.open("/");if(dir){File entry=dir.openNextFile();if(entry)Serial.println(entry.name());}
#endif
}
