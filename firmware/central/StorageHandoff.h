#pragma once
#include <string>
#include <cstdint>
namespace goldiFlash {
enum class Handoff {Empty,Moved,FlashError,SDError};
// Caller holds both journals' locks. The SD marker is part of the same checkpoint
// as the copied record, so a reset before flash retirement cannot duplicate it.
template<class Flash,class SD>Handoff moveOldest(Flash&flash,SD&sd){
 if(!flash.snapshot().count)return Handoff::Empty;uint64_t seq=0;std::string body;bool ack=false;
 if(!flash.front(seq,body,ack))return Handoff::FlashError;
 uint64_t epoch=flash.snapshot().epoch;
 if(!sd.transferred(epoch,seq)&&!sd.append(body,ack,epoch,seq))return Handoff::SDError;
 if(!flash.retire(seq))return Handoff::FlashError;return Handoff::Moved;
}
}
