/*
 * Project AMH5 — ESP32-S3 MEMS Streamer (Path A), ADXL345.
 *
 * Streams binary AMH5Frame packets (see include/amh5_pins.h) over the native
 * USB-CDC port. The sensor's own clock and FIFO set the pace; this loop only
 * empties the FIFO. The host derives the true rate from the micros field.
 *
 * If the sensor does not answer, no frames are sent. A text line says so once a
 * second, which a serial monitor shows and the frame decoder rejects.
 *
 * SAFETY: 3.3 V ONLY. Confirm the MEMS breakout is powered from 3V3, never 5V,
 * before connecting. See amh5_pins.h.
 */

#include <Arduino.h>
#include <SPI.h>

#include "adxl345.h"
#include "amh5_pins.h"
#include "buttons.h"

/* On the ESP32-S3 the Arduino core calls SPI2 "FSPI"; "HSPI" would be SPI3. */
static SPIClass amh5Spi(FSPI);
static Adxl345 sensor(amh5Spi, AMH5_PIN_CS);

static bool g_streaming = false;
static uint32_t g_seq = 0;

/* --- Safety guard: refuse to proceed if the pin map is misconfigured. --- */
static bool pinsAreSafe() {
  const int reserved[] = {0, 3, 35, 36, 37, 45, 46};
  const int used[] = {AMH5_PIN_CS,          AMH5_PIN_MOSI,        AMH5_PIN_SCK,
                      AMH5_PIN_MISO,        AMH5_PIN_SYNC_BUTTON, AMH5_PIN_MARK_BUTTON,
                      AMH5_PIN_LED,         AMH5_PIN_PULSE};
  for (int u : used) {
    for (int r : reserved) {
      if (u == r) {
        return false; /* using a PSRAM/strapping pin — abort */
      }
    }
  }
  return true;
}

void setup() {
  Serial.setTxBufferSize(4096); /* about 80 ms of frames */
  Serial.begin(115200);         /* native USB-CDC; baud is nominal */
  Serial.setTxTimeoutMs(5);     /* a stalled host must not outlast the FIFO */

  if (!pinsAreSafe()) {
    /* Hard stop: a reserved pin is in use. Do not drive SPI. */
    while (true) {
      delay(1000);
    }
  }

  buttonsBegin();
  pinMode(AMH5_PIN_CS, OUTPUT);
  digitalWrite(AMH5_PIN_CS, HIGH);
  amh5Spi.begin(AMH5_PIN_SCK, AMH5_PIN_MISO, AMH5_PIN_MOSI);
}

void loop() {
  if (!g_streaming) {
    g_streaming = sensor.begin();
    digitalWrite(AMH5_PIN_LED, g_streaming ? HIGH : LOW); /* lit: samples are flowing */
    if (!g_streaming) {
      Serial.println("AMH5: no ADXL345 found. Check 3V3, GND and the SPI wires.");
      delay(1000);
    }
    return;
  }

  buttonsPoll();

  const uint8_t waiting = sensor.available();
  const uint32_t now = micros();
  if (waiting == 0) {
    return;
  }
  if (waiting >= Adxl345::kFifoDepth) {
    g_seq++; /* the FIFO filled, so samples may be lost: leave a gap for the host */
  }

  static AMH5Frame frames[Adxl345::kFifoDepth];
  const uint8_t count = min<uint8_t>(waiting, Adxl345::kFifoDepth);
  for (uint8_t i = 0; i < count; i++) {
    int16_t x, y, z;
    sensor.read(x, y, z);
    AMH5Frame &frame = frames[i];
    frame.magic = AMH5_FRAME_MAGIC;
    frame.seq = g_seq++;
    /* The newest sample is current; each older one is a sample period earlier. */
    frame.micros = now - (uint32_t)(count - 1 - i) * 1000000UL / AMH5_ODR_ADXL345_HZ;
    frame.ax = amh5RightJustify(x, AMH5_ADXL345_SHIFT);
    frame.ay = amh5RightJustify(y, AMH5_ADXL345_SHIFT);
    frame.az = amh5RightJustify(z, AMH5_ADXL345_SHIFT);
  }
  Serial.write(reinterpret_cast<const uint8_t *>(frames), count * sizeof(AMH5Frame));
}
