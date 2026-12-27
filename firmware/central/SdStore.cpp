#include "SdStore.h"
#include <dirent.h>
bool goldiSD::FileStore::emptyDirectory(const std::string&path){
 DIR*d=::opendir(path.c_str());if(!d)return bad();bool empty=true;errno=0;
 while(auto*e=::readdir(d)){if(strcmp(e->d_name,".")&&strcmp(e->d_name,"..")){empty=false;break;}}
 int error=errno;::closedir(d);if(error)return bad(error);return empty;
}
