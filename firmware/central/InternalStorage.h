#pragma once
#include "goldi.h"
#include "InternalBudget.h"
extern SemaphoreHandle_t internalFsLock;
struct InternalFsGuard {
 bool locked=false;
 explicit InternalFsGuard(uint32_t wait=portMAX_DELAY){locked=internalFsLock&&xSemaphoreTakeRecursive(internalFsLock,wait)==pdTRUE;}
 ~InternalFsGuard(){if(locked)xSemaphoreGiveRecursive(internalFsLock);}
};
const goldiFlash::Limits&flashLimits();
bool setupInternalStorage();
bool admitInternalWrite(const char*path,uint32_t bytes,bool flash);
bool writeInternalJSON(const char*path,JsonDocument&doc);
bool removeInternalFile(const char*path);
void internalSpaceStatus(JsonObject out);
