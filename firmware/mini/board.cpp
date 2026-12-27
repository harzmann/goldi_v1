#include "goldi.h"
#include "MiniPins.h"
#include <Wire.h>
#include <SPI.h>
#include <RtcPCF8563.h>
#include <SSD1306Ascii.h>
#include <SSD1306AsciiWire.h>

namespace {
RtcPCF8563<TwoWire> rtc(Wire);
SSD1306AsciiWire oled(Wire);
bool expander=false,rtcPresent=false,oledPresent=false;
std::atomic<bool> rtcValid{false};
uint8_t outputs=0xff;
uint32_t lastDisplay=0,lastRtcCheck=0;
bool regWrite(uint8_t reg,uint8_t value){Wire.beginTransmission(MINI_EXPANDER);Wire.write(reg);Wire.write(value);return Wire.endTransmission()==0;}
bool regRead(uint8_t reg,uint8_t& value){Wire.beginTransmission(MINI_EXPANDER);Wire.write(reg);if(Wire.endTransmission()!=0||Wire.requestFrom(MINI_EXPANDER,uint8_t(1))!=1)return false;value=Wire.read();return true;}
bool present(uint8_t address){Wire.beginTransmission(address);return Wire.endTransmission()==0;}

}

void setupBoard(){
 Wire.begin(MINI_SDA,MINI_SCL,100000);Wire.setTimeOut(50);
 uint8_t direction;
 expander=regRead(3,outputs)&&regRead(7,direction);
 if(expander){
  // LEDs inactive before output enable. P10 remains a button input. Other port untouched.
  outputs=(outputs|0xfc)&~0x02;
  expander=regWrite(3,outputs)&&regWrite(7,(direction|0x01)&~0xfe);
  if(expander){outputs|=0x02;expander=regWrite(3,outputs);delay(30);}
 }
 rtcPresent=present(MINI_RTC);if(rtcPresent)rtc.Begin(MINI_SDA,MINI_SCL);
 String display=provision["mini_oled"]|"ssd1306";
 uint8_t address=present(0x3c)?0x3c:present(0x3d)?0x3d:0;
 oledPresent=address&&(display=="ssd1306"||display=="sh1106");
 if(oledPresent){oled.begin(display=="sh1106"?&SH1106_128x64:&Adafruit128x64,address);oled.setFont(System5x7);oled.clear();oled.println("goldi Mini");}
 setupSDInterface(MINI_SCK,MINI_MISO,MINI_MOSI,MINI_SD_CS,expander);
}
uint32_t boardRtcTime(){
 if(!rtcPresent||!rtc.IsDateTimeValid()||!rtc.GetIsRunning()){rtcValid=false;return 0;}
 RtcDateTime value=rtc.GetDateTime();uint32_t seconds=value.Unix32Time();
 rtcValid=rtc.LastError()==0&&value.IsValid()&&seconds>1767225600u&&seconds<4102444800u;
 return rtcValid?seconds:0;
}
void serviceBoard(){
 uint32_t now=millis();
 if(rtcPresent&&uint32_t(now-lastRtcCheck)>=60000){
  lastRtcCheck=now;uint32_t stored=boardRtcTime();
  if(validTime()&&(strcmp(timeSource(),"ntp")==0||strcmp(timeSource(),"browser")==0)){
   uint32_t seconds=uint32_t(time(nullptr));
   if(!stored||llabs(int64_t(seconds)-stored)>2){RtcDateTime value;value.InitWithUnix32Time(seconds);rtc.SetDateTime(value);bool written=rtc.LastError()==0;rtc.SetIsRunning(true);rtcValid=written&&rtc.LastError()==0;}
  }
 }
 if(uint32_t(now-lastDisplay)<2000)return;lastDisplay=now;
 if(expander){uint8_t next=outputs|0xfc;if(WiFi.status()==WL_CONNECTED||accessPointActive())next&=~0x40;if(receiverHealthy())next&=~0x80;if(storageOK)next&=~0x04;if(next!=outputs&&regWrite(3,next))outputs=next;}
 if(oledPresent){oled.home();oled.clearToEOL();oled.println("goldi Mini");oled.clearToEOL();oled.println(accessPointActive()?"WLAN AP":WiFi.status()==WL_CONNECTED?"WLAN online":"WLAN offline");oled.clearToEOL();oled.println(storageOK?"SD bereit":"SD FEHLER");oled.clearToEOL();oled.print("Zeit: ");oled.println(timeSource());oled.clearToEOL();oled.print("Puffer: ");oled.println(queuedCount());oled.clearToEOL();oled.print("BLE: ");oled.println(receiverHealthy()?"bereit":"Fehler");}
}
void boardStatus(JsonObject out){out["board_profile"]="b5-s3-zero-assumed";out["rtc_present"]=rtcPresent;out["rtc_valid"]=rtcValid.load();out["oled_present"]=oledPresent;out["internal_storage_ok"]=internalStorageOK.load();}
