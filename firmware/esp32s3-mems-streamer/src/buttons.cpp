#include "buttons.h"

#include <Arduino.h>
#include <esp_timer.h>

#include "amh5_pins.h"

namespace {
struct Button {
  uint8_t pin;
  uint16_t kind;
  uint16_t pulse_ms;
  bool down;
  uint32_t changed_ms; /* when *down* last changed */
};

Button g_buttons[] = {
    {AMH5_PIN_SYNC_BUTTON, AMH5_EVENT_SYNC, AMH5_SYNC_PULSE_MS, false, 0},
    {AMH5_PIN_MARK_BUTTON, AMH5_EVENT_MARK, AMH5_MARK_PULSE_MS, false, 0},
};
uint32_t g_event_seq = 0;
esp_timer_handle_t g_pulse_end = nullptr;

/* A timer ends the pulse, so a slow USB host cannot stretch it. */
void endPulse(void *) { digitalWrite(AMH5_PIN_PULSE, LOW); }

void press(const Button &button) {
  esp_timer_stop(g_pulse_end); /* harmless if no pulse is running */
  digitalWrite(AMH5_PIN_PULSE, HIGH);
  const uint32_t at = micros();
  esp_timer_start_once(g_pulse_end, button.pulse_ms * 1000ULL);

  AMH5Event event = {};
  event.magic = AMH5_EVENT_MAGIC;
  event.seq = g_event_seq++;
  event.micros = at;
  event.kind = button.kind;
  event.pulse_us = button.pulse_ms * 1000;
  Serial.write(reinterpret_cast<const uint8_t *>(&event), sizeof(event));
}
}  // namespace

void buttonsBegin() {
  for (const Button &button : g_buttons) {
    pinMode(button.pin, INPUT_PULLUP);
  }
  pinMode(AMH5_PIN_LED, OUTPUT);
  digitalWrite(AMH5_PIN_LED, LOW);
  pinMode(AMH5_PIN_PULSE, OUTPUT);
  digitalWrite(AMH5_PIN_PULSE, LOW);
  esp_timer_create_args_t args = {};
  args.callback = endPulse;
  args.name = "sync-pulse";
  ESP_ERROR_CHECK(esp_timer_create(&args, &g_pulse_end));
}

void buttonsPoll() {
  const uint32_t now = millis();
  for (Button &button : g_buttons) {
    const bool down = digitalRead(button.pin) == LOW;
    /* The first contact counts at once; bounces after any change are ignored. */
    if (down == button.down || now - button.changed_ms < AMH5_DEBOUNCE_MS) {
      continue;
    }
    button.down = down;
    button.changed_ms = now;
    if (down) {
      press(button);
    }
  }
}
