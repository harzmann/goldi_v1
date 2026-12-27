#pragma once
#ifdef GOLDI_MINI
void setupBoard();
void serviceBoard();
uint32_t boardRtcTime();
void boardStatus(JsonObject out);
#else
void setupBoard();
inline void serviceBoard(){}
inline uint32_t boardRtcTime(){return 0;}
inline void boardStatus(JsonObject out){out["board_profile"]="c8-devkitc1";}
#endif
void setupSDInterface(int sck,int miso,int mosi,int cs,bool powered);
bool mountStorageCard();
void unmountStorageCard();
