#include "goldi.h"
#include <SPI.h>
#include <SD.h>
namespace {int sdCS=-1;bool sdPower=false;}
void setupSDInterface(int sck,int miso,int mosi,int cs,bool powered){sdCS=cs;sdPower=powered;if(powered)SPI.begin(sck,miso,mosi,cs);}
bool mountStorageCard(){return sdPower&&sdCS>=0&&SD.begin(sdCS,SPI,4000000,"/sd",6,false);}
void unmountStorageCard(){SD.end();}
#ifndef GOLDI_MINI
void setupBoard(){
 // C8 J4: CS IO10, MOSI IO11, SCK IO12, MISO IO13, TPS22919 ON IO14.
 digitalWrite(14,LOW);pinMode(14,OUTPUT);pinMode(10,INPUT);pinMode(11,INPUT);pinMode(12,INPUT);pinMode(13,INPUT);
 digitalWrite(14,HIGH);delay(30);setupSDInterface(12,13,11,10,true);
}
#endif
