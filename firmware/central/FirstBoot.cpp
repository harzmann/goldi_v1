#include "goldi.h"
#include "OnboardingPolicy.h"
#include <esp_partition.h>
#include <esp_random.h>
#include <mbedtls/pk.h>
#include <mbedtls/x509_crt.h>
#include <mbedtls/oid.h>
#include <memory>
#include <vector>
namespace {
int randomBytes(void*,unsigned char*out,size_t n){esp_fill_random(out,n);return 0;}
bool certificate(String&cert,String&key,const String&hostname){
 mbedtls_pk_context pk;mbedtls_pk_init(&pk);mbedtls_x509write_cert crt;mbedtls_x509write_crt_init(&crt);
 std::unique_ptr<unsigned char[]> pem(new(std::nothrow) unsigned char[2048]);if(!pem)return false;
 bool ok=false;uint8_t serial[16];esp_fill_random(serial,sizeof serial);serial[0]=(serial[0]&0x7f)|1;
 String name="CN="+hostname;String dns=hostname+".local";
 std::vector<uint8_t> san{0x30,uint8_t(8+dns.length()),0x87,4,192,168,4,1,0x82,uint8_t(dns.length())};san.insert(san.end(),dns.c_str(),dns.c_str()+dns.length());
 do {
  if(mbedtls_pk_setup(&pk,mbedtls_pk_info_from_type(MBEDTLS_PK_ECKEY))||mbedtls_ecp_gen_key(MBEDTLS_ECP_DP_SECP256R1,mbedtls_pk_ec(pk),randomBytes,nullptr))break;
  mbedtls_x509write_crt_set_version(&crt,MBEDTLS_X509_CRT_VERSION_3);mbedtls_x509write_crt_set_md_alg(&crt,MBEDTLS_MD_SHA256);
  mbedtls_x509write_crt_set_subject_key(&crt,&pk);mbedtls_x509write_crt_set_issuer_key(&crt,&pk);
  if(mbedtls_x509write_crt_set_serial_raw(&crt,serial,sizeof serial)||mbedtls_x509write_crt_set_subject_name(&crt,name.c_str())||mbedtls_x509write_crt_set_issuer_name(&crt,name.c_str())||mbedtls_x509write_crt_set_validity(&crt,"20260101000000","20460101000000")||mbedtls_x509write_crt_set_basic_constraints(&crt,0,-1)||mbedtls_x509write_crt_set_key_usage(&crt,MBEDTLS_X509_KU_DIGITAL_SIGNATURE)||mbedtls_x509write_crt_set_extension(&crt,MBEDTLS_OID_SUBJECT_ALT_NAME,MBEDTLS_OID_SIZE(MBEDTLS_OID_SUBJECT_ALT_NAME),0,san.data(),san.size()))break;
  if(mbedtls_x509write_crt_pem(&crt,pem.get(),2048,randomBytes,nullptr))break;cert=reinterpret_cast<char*>(pem.get());
  if(mbedtls_pk_write_key_pem(&pk,pem.get(),2048))break;key=reinterpret_cast<char*>(pem.get());ok=true;
 }while(false);
 mbedtls_x509write_crt_free(&crt);mbedtls_pk_free(&pk);return ok;
}
}
bool mountInternalStorage(){
 if(LittleFS.begin(false))return !settings.getBool("fs_first_init",false)||settings.remove("fs_first_init");
 // Only an entirely erased partition is a new filesystem. Never format damaged data.
 auto part=esp_partition_find_first(ESP_PARTITION_TYPE_DATA,ESP_PARTITION_SUBTYPE_DATA_SPIFFS,"spiffs");if(!part)return false;
 if(!settings.getBool("fs_first_init",false)){
  uint8_t data[1024];for(size_t at=0;at<part->size;at+=sizeof data){size_t n=std::min(sizeof data,size_t(part->size-at));if(esp_partition_read(part,at,data,n)!=ESP_OK||!goldiSetup::erased(data,n))return false;}
  if(settings.putBool("fs_first_init",true)!=1)return false;
 }
 // Resume an interrupted first format; this marker predates every filesystem write.
 if(!LittleFS.format()||!LittleFS.begin(false))return false;return settings.remove("fs_first_init");
}
bool onboardingActive(){DeviceGuard guard;return (provision["onboarding_pending"]|false)&&!provision.containsKey("local_password_hash")&&!provision.containsKey("local_salt")&&!provision.containsKey("local_totp")&&!String(provision["device_id"]|"").length()&&!String(provision["device_token"]|"").length();}
bool prepareLocalIdentity(){
 DeviceGuard guard;
 if(String(provision["local_certificate"]|"").length()&&String(provision["local_private_key"]|"").length())return true;
 bool auth=provision.containsKey("local_salt")||provision.containsKey("local_password_hash")||provision.containsKey("local_totp");
 bool cloud=String(provision["device_id"]|"").length()||String(provision["device_token"]|"").length();
 if(!goldiSetup::fresh(auth,cloud,String(provision["local_certificate"]|"").length()||String(provision["local_private_key"]|"").length()))return false;
 String cert,key;if(!certificate(cert,key,provision["hostname"]|"goldi-local"))return false;
 JsonDocument next;next.set(provision);next["local_certificate"]=cert;next["local_private_key"]=key;next["onboarding_pending"]=true;String text;serializeJson(next,text);
 if(text.length()>24000||settings.putString("provision",text)!=text.length())return false;provision.set(next);return true;
}
