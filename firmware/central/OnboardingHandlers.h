// Included inside local.cpp's namespace; shares the existing JSON, OTP and body helpers.
String setupToken,setupSecret;uint32_t setupUntil=0;
bool setupInterface(httpd_req_t*r){
 sockaddr_in address{};socklen_t n=sizeof address;
 if(getsockname(httpd_req_to_sockfd(r),reinterpret_cast<sockaddr*>(&address),&n)!=0||address.sin_family!=AF_INET||address.sin_addr.s_addr!=uint32_t(WiFi.softAPIP())||!accessPointActive())return false;
 char host[100]={},origin[128]={};if(httpd_req_get_hdr_value_str(r,"Host",host,sizeof host)!=ESP_OK)return false;
 String name=String(provision["hostname"]|"goldi-local")+".local",h=host;
 if(h!="192.168.4.1"&&h!="192.168.4.1:443"&&h!=name&&h!=name+":443")return false;
 if(httpd_req_get_hdr_value_len(r,"Origin")){if(httpd_req_get_hdr_value_str(r,"Origin",origin,sizeof origin)!=ESP_OK||String(origin)!="https://"+h)return false;}
 return true;
}
bool setupAllowed(httpd_req_t*r){return onboardingActive()&&setupInterface(r);}
esp_err_t setupPage(httpd_req_t*r){
 if(!onboardingActive()){httpd_resp_set_status(r,"302 Found");httpd_resp_set_hdr(r,"Location","/");return httpd_resp_send(r,"",0);}
 if(!setupInterface(r))return json(r,400,"{\"error\":\"Bitte direkt mit dem Rückfall-WLAN verbinden.\"}");
 httpd_resp_set_type(r,"text/html; charset=utf-8");httpd_resp_set_hdr(r,"Cache-Control","no-store");httpd_resp_set_hdr(r,"X-Content-Type-Options","nosniff");httpd_resp_set_hdr(r,"Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'");return httpd_resp_send(r,ONBOARDING_PAGE,sizeof ONBOARDING_PAGE-1);
}
bool setupRate(){if(millis()-window>60000){window=millis();attempts=0;}return ++attempts<=3;}
String setupRandom(size_t bytes){uint8_t b[32];esp_fill_random(b,bytes);char text[65];for(size_t i=0;i<bytes;++i)sprintf(text+i*2,"%02x",b[i]);return text;}
esp_err_t setupStart(httpd_req_t*r){
 DeviceGuard guard;if(!setupAllowed(r))return json(r,409,"{\"error\":\"Einrichtung nicht verfügbar.\"}");
 if(!setupRate())return json(r,429,"{\"error\":\"Bitte eine Minute warten.\"}");JsonDocument p;if(!body(r,p,256))return json(r,400,"{}");String input=p["ap_password"]|"",expected=provision["ap_password"]|"";
 if(input.length()!=expected.length()||!equal((const uint8_t*)input.c_str(),(const uint8_t*)expected.c_str(),expected.length()))return json(r,401,"{\"error\":\"WLAN-Passwort ungültig.\"}");
 setupToken=setupRandom(32);setupSecret="";uint8_t random[32];esp_fill_random(random,32);for(uint8_t b:random)setupSecret+="ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"[b&31];setupUntil=millis()+1800000;
 JsonDocument reply;reply["token"]=setupToken;reply["totp_secret"]=setupSecret;reply["totp_uri"]="otpauth://totp/goldi:"+String(provision["hostname"]|"goldi-local")+"?secret="+setupSecret+"&issuer=goldi&digits=6&period=30";String defaultSsid=String(provision["hostname"]|"goldi-local")+"-Setup";reply["ap_ssid"]=provision["ap_ssid"]|defaultSsid;return document(r,reply);
}
esp_err_t setupFinish(httpd_req_t*r){
 DeviceGuard guard;if(!setupAllowed(r))return json(r,409,"{\"error\":\"Einrichtung bereits abgeschlossen oder nicht verfügbar.\"}");
 char auth[80]={};httpd_req_get_hdr_value_str(r,"Authorization",auth,sizeof auth);String expected="Bearer "+setupToken;
 if(setupToken.isEmpty()||int32_t(millis()-setupUntil)>=0||strlen(auth)!=expected.length()||!equal((uint8_t*)auth,(const uint8_t*)expected.c_str(),expected.length()))return json(r,401,"{\"error\":\"Einrichtung bitte neu starten.\"}");
 if(!setupRate())return json(r,429,"{\"error\":\"Bitte eine Minute warten.\"}");JsonDocument p;if(!body(r,p,2048))return json(r,400,"{}");
 String password=p["password"]|"",ssid=p["ssid"]|"",wifi=p["wifi_password"]|"",id=p["device_id"]|"",token=p["device_token"]|"";uint64_t seconds=p["browser_time"]|uint64_t(0),accepted=0;
 if(!goldiSetup::password(std::string(password.c_str(),password.length()))||!goldiSetup::wifi(std::string(ssid.c_str(),ssid.length()),std::string(wifi.c_str(),wifi.length()))||!goldiSetup::portal(std::string(id.c_str(),id.length()),std::string(token.c_str(),token.length())))return json(r,400,"{\"error\":\"Passwort, WLAN oder Portalzugang ungültig.\"}");
 if(seconds<1767225600ull||seconds>4102444800ull||!otp(setupSecret,p["code"]|"",seconds,accepted))return json(r,400,"{\"error\":\"Authenticator-Code und Browserzeit prüfen.\"}");
 uint8_t salt[16],hash[32];esp_fill_random(salt,sizeof salt);if(mbedtls_pkcs5_pbkdf2_hmac_ext(MBEDTLS_MD_SHA256,(const uint8_t*)password.c_str(),password.length(),salt,16,100000,32,hash))return json(r,503,"{}");
 char saltHex[33],hashHex[65];for(unsigned i=0;i<16;++i)sprintf(saltHex+i*2,"%02x",salt[i]);for(unsigned i=0;i<32;++i)sprintf(hashHex+i*2,"%02x",hash[i]);
 JsonDocument next;next.set(provision);next["local_salt"]=saltHex;next["local_password_hash"]=hashHex;next["local_totp"]=setupSecret;next["wifi_ssid"]=ssid;next["wifi_password"]=wifi;next["onboarding_pending"]=false;
 if(id.length()){next["device_id"]=id;next["device_token"]=token;next["server_url"]="https://goldi.fleeton.info";next["server_ca"]=GOLDI_PORTAL_CA;}
 String text;serializeJson(next,text);if(text.length()>24000||settings.putString("provision",text)!=text.length())return json(r,503,"{\"error\":\"Einstellungen konnten nicht dauerhaft gespeichert werden. Bitte erneut versuchen.\"}");
 provision.set(next);setupToken=setupSecret="";session="";acceptBrowserTime(seconds);if(ssid.length())WiFi.begin(ssid.c_str(),wifi.c_str());return json(r,200,"{\"ok\":true}");
}
