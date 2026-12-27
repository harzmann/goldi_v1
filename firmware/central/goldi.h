#pragma once
#include <Arduino.h>
#include <ArduinoJson.h>
#include <Preferences.h>
#include <LittleFS.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <time.h>
#include <atomic>
#ifdef GOLDI_MINI
constexpr const char* GOLDI_VERSION="0.6.0-mini.1";
constexpr const char* GOLDI_TARGET="esp32s3-mini";
constexpr size_t GOLDI_FLASH_MIN=4*1024*1024,GOLDI_PSRAM_MIN=2*1024*1024,GOLDI_OTA_MAX=0x1c0000;
#else
constexpr const char* GOLDI_VERSION="0.6.0";
constexpr const char* GOLDI_TARGET="esp32s3-central";
constexpr size_t GOLDI_FLASH_MIN=16*1024*1024,GOLDI_PSRAM_MIN=8*1024*1024,GOLDI_OTA_MAX=3*1024*1024;
#endif
extern std::atomic<bool> internalStorageOK;
#include "Hardware.h"
extern JsonDocument provision, sensorConfig, readings;
extern Preferences settings;
extern SemaphoreHandle_t readingsLock;
extern std::atomic<bool> storageOK;
extern std::atomic<uint32_t> queueFull, queueCorrupt;
bool validTime();
String utcNow();
String receivedAt(uint32_t uptime);
bool api(const String& method,const String& path,const String& body,String& result);
void setupReceiver();
bool receiverHealthy();
void serviceReceiver();
void receiverConfig();
bool setupLocal();
bool prepareLocalIdentity();
bool onboardingActive();
bool mountInternalStorage();
constexpr const char* GOLDI_DEFAULT_AP_PASSWORD="goldi_service#1205";
void serviceJobs();
bool performOTA(const String& release);
void setupOutbox();
void serviceStorage();
bool requestStorage(const String&op,bool confirmed,String&error);
bool enqueue(JsonDocument& payload);
void sendOutbox();
uint32_t queuedCount();

void setupSettingsTransport();
void serviceSettingsTransport();
bool settingsBusy();
bool processSettingsJob(JsonObject job);

extern SemaphoreHandle_t deviceLock;
struct DeviceGuard {DeviceGuard(){xSemaphoreTakeRecursive(deviceLock,portMAX_DELAY);}~DeviceGuard(){xSemaphoreGiveRecursive(deviceLock);}};
void setupClock();
const char* timeSource();
void acceptBrowserTime(uint64_t seconds);
void setupNetwork();
void serviceNetwork();
bool accessPointActive();
void keepAccessPoint();
bool stageLocalWifi(JsonObject input,String& error);
String localWifiStatus();
void journalStatus(JsonObject out);
void journalHistory(uint64_t before,unsigned limit,JsonDocument& result);
void finalizeLegacyJournal();
void setupConfiguration();
uint32_t sampleInterval();
void publicConfiguration(JsonDocument& result);
bool saveLocalConfiguration(JsonObject input,String& error);
bool configurationDirty();
void configurationReport(JsonObject status);
void syncConfiguration();
bool commitRemoteConfiguration(JsonObject config,uint32_t revision,bool resolve=false,bool rollback=false);
void storeReading(const String& id,JsonDocument& value);
uint32_t droppedFrames();
