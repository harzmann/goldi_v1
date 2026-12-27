#pragma once
#include <cstdint>
namespace goldiFlash {
constexpr uint32_t Block=4096,TransactionBudget=112*1024;
struct Limits {uint32_t payload,entries,bank,guard;};
constexpr Limits Mini{32768,384,48*1024,32*1024};
constexpr Limits Standard{256*1024,3072,336*1024,64*1024};
inline uint64_t rounded(uint64_t bytes){return (bytes+Block-1)/Block*Block;}
// Account for both bank slots even while one is absent, and both transaction copies.
inline bool admits(uint64_t free,uint64_t flashUsed,uint64_t txnUsed,uint64_t oldSize,uint64_t newSize,bool flash,const Limits&l){
 uint64_t used=flash?flashUsed:txnUsed,budget=flash?uint64_t(l.bank)*2:TransactionBudget;
 uint64_t old=rounded(oldSize),fresh=rounded(newSize);if(used<old||used-old+fresh>budget)return false;
 uint64_t delta=fresh>old?fresh-old:0,other=flash?txnUsed:flashUsed,otherBudget=flash?TransactionBudget:uint64_t(l.bank)*2;
 uint64_t missing=otherBudget>other?otherBudget-other:0;return free>=delta+missing+l.guard;
}
}
