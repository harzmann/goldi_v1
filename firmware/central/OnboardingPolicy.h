#pragma once
#include <string>
#include <cstddef>
#include <cstdint>
namespace goldiSetup {
inline bool erased(const uint8_t*p,size_t n){for(size_t i=0;i<n;++i)if(p[i]!=255)return false;return true;}
inline bool printable(const std::string&s){for(unsigned char c:s)if(c<32||c==127)return false;return true;}
inline bool password(const std::string&s){return s.size()>=12&&s.size()<=128&&printable(s);}
inline bool wifi(const std::string&ssid,const std::string&pass){return printable(ssid)&&printable(pass)&&ssid.size()<=32&&((ssid.empty()&&pass.empty())||(!ssid.empty()&&(pass.empty()||(pass.size()>=8&&pass.size()<=63))));}
inline bool portal(const std::string&id,const std::string&token){if(id.empty()&&token.empty())return true;if(id.size()!=36||token.size()<16||token.size()>256)return false;for(size_t i=0;i<id.size();++i){char c=id[i];if(i==8||i==13||i==18||i==23){if(c!='-')return false;}else if(!((c>='0'&&c<='9')||(c>='a'&&c<='f')||(c>='A'&&c<='F')))return false;}return true;}
inline bool fresh(bool credentials,bool cloud,bool certificate){return !credentials&&!cloud&&!certificate;}
}
