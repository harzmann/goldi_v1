#pragma once
#include <stdint.h>

// Host supplies its confirmed states. CHG_N HIGH alone does not establish FULL.
struct C3Status {
  bool full = false;
  bool charging = false;
  bool fault = false;
  bool wifi = false;
  bool bluetooth = false;
};

inline uint8_t c3LedOutputs(uint32_t now_ms, const C3Status& s) {
  const bool battery = s.fault ? ((now_ms / 125u) % 2u == 0u)
                     : s.charging ? ((now_ms / 500u) % 2u == 0u)
                     : s.full;
  // PCA9536 P0 battery, P1 WiFi, P2 Bluetooth: LOW lights LED.
  return uint8_t(0xF8u | (battery ? 0u : 1u)
                      | (s.wifi ? 0u : 2u)
                      | (s.bluetooth ? 0u : 4u));
}

// Bus must implement write(address, register, value), read(address, register, value&).
// Return false on I2C failure; a failed expander cannot reliably display its own fault.
template<class Bus> class C3Leds {
 public:
  explicit C3Leds(Bus& bus) : bus_(bus) {}
  bool begin() {
    ready_ = bus_.write(0x41, 1, 0xFF) // outputs OFF before enabling output drivers
          && bus_.write(0x41, 2, 0x00) // no input polarity inversion
          && bus_.write(0x41, 3, 0xF8); // P0..2 output; P3 input
    return ready_;
  }
  bool update(uint32_t now, C3Status state) {
    if (!ready_) return false;
    uint8_t input;
    if (!bus_.read(0x41, 0, input)) return false;
    state.fault = state.fault || !(input & 0x08); // Q2: NTC stop active LOW
    return bus_.write(0x41, 1, c3LedOutputs(now, state));
  }
 private:
  Bus& bus_;
  bool ready_ = false;
};
