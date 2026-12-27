#pragma once
#include <Arduino.h>
#include <mbedtls/md.h>
#include <esp_random.h>
namespace goldiModule {
constexpr const char* SERVICE="99dd0001-4a34-4c8f-a51b-a4b16019ce08";
constexpr const char* CONTROL="99dd0002-4a34-4c8f-a51b-a4b16019ce08";
constexpr const char* DATA="99dd0003-4a34-4c8f-a51b-a4b16019ce08";
inline bool hex(String text,uint8_t* out,size_t n){if(text.length()!=n*2)return false;for(char c:text)if(!isxdigit(c))return false;for(size_t i=0;i<n;++i)out[i]=strtoul(text.substring(i*2,i*2+2).c_str(),nullptr,16);return true;}
inline String toHex(const uint8_t* p,size_t n){String s;s.reserve(n*2);char pair[3];for(size_t i=0;i<n;++i){snprintf(pair,3,"%02x",p[i]);s+=pair;}return s;}
inline bool equal(const uint8_t*a,const uint8_t*b,size_t n){uint8_t v=0;for(size_t i=0;i<n;++i)v|=a[i]^b[i];return v==0;}
inline void hmac(const uint8_t*key,const uint8_t*data,size_t n,uint8_t*out){mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),key,32,data,n,out);}
inline uint32_t le(const uint8_t*p,unsigned n){uint32_t v=0;for(unsigned i=0;i<n;++i)v|=uint32_t(p[i])<<(i*8);return v;}
inline void put(uint8_t*p,uint32_t v,unsigned n){for(unsigned i=0;i<n;++i)p[i]=v>>(i*8);}
// 26-byte manufacturer field fits legacy 31-byte advertising with Flags + AD headers.
// Lab company ID FFFF, G, v1, module16, boot32, seq32, type16, value16, HMAC-SHA256/64.
inline void frame(uint8_t*out,uint16_t id,uint32_t boot,uint32_t seq,uint16_t type,int16_t value,const uint8_t*key){
 out[0]=255;out[1]=255;out[2]='G';out[3]=1;put(out+4,id,2);put(out+6,boot,4);put(out+10,seq,4);put(out+14,type,2);put(out+16,uint16_t(value),2);uint8_t tag[32];hmac(key,out,18,tag);memcpy(out+18,tag,8);
}
inline String nonce(){uint8_t r[16];esp_fill_random(r,16);return toHex(r,16);}
}
