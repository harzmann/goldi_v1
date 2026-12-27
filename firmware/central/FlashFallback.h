#pragma once
#include "SdStore.h"
#include "StorageHandoff.h"
void setupFlashFallback();
bool persistFallback(const std::string&body,bool delivered=false);
bool pendingFallback(uint64_t&epoch,uint64_t&seq,std::string&body);
bool deliverFallback(uint64_t epoch,uint64_t seq);
goldiFlash::Handoff drainFallback(goldiSD::Journal<goldiSD::FileStore>&sd);
uint32_t fallbackPending();
uint64_t fallbackLost();
void fallbackStatus(JsonObject out);
