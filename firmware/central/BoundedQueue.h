#pragma once
#include <array>
#include <string>
#include <utility>
namespace goldiSD {
template<size_t Slots=8,size_t Bytes=32768> class Buffer {
public:
 struct Item {std::string body;uint32_t ticket=0;bool delivered=false,inflight=false;};
 std::array<Item,Slots> items;size_t count=0,bytes=0;uint32_t serial=0;uint64_t lost=0,discarded=0;
 void remove(size_t i){bytes-=items[i].body.size();for(size_t n=i+1;n<count;++n)items[n-1]=std::move(items[n]);items[--count]=Item{};}
 bool push(std::string body){
  if(body.empty()||body.size()>Bytes)return false;
  while(count==Slots||bytes+body.size()>Bytes){size_t i=0;while(i<count&&items[i].inflight)++i;if(i==count)return false;if(!items[i].delivered)++lost;++discarded;remove(i);}
  bytes+=body.size();items[count++]={std::move(body),++serial,false,false};return true;
 }
 size_t pending()const{size_t n=0;for(size_t i=0;i<count;++i)if(!items[i].delivered)++n;return n;}
};
}
