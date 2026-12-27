#include "goldi.h"
#include <esp_sntp.h>
#include <atomic>
#include <sys/time.h>
namespace { std::atomic<bool> ntp{false};std::atomic<bool> browser{false};bool rtc=false;SemaphoreHandle_t clockLock;
void synced(struct timeval* value){if(!clockLock)return;xSemaphoreTake(clockLock,portMAX_DELAY);settimeofday(value,nullptr);ntp=true;xSemaphoreGive(clockLock);}
}
void setupClock(){clockLock=xSemaphoreCreateMutex();uint32_t seconds=boardRtcTime();if(seconds){struct timeval value={time_t(seconds),0};rtc=settimeofday(&value,nullptr)==0;}sntp_set_time_sync_notification_cb(synced);configTime(0,0,"pool.ntp.org","time.cloudflare.com");}
const char* timeSource(){return ntp?"ntp":browser?"browser":rtc?"rtc":"unknown";}
void acceptBrowserTime(uint64_t seconds){
 if(!clockLock)return;xSemaphoreTake(clockLock,portMAX_DELAY);if(!ntp){struct timeval value={time_t(seconds),0};if(settimeofday(&value,nullptr)==0)browser=true;}xSemaphoreGive(clockLock);
}
