/*
 * Project AMH5 — ESP32-S3 MEMS Streamer (Path A) — compilable skeleton.
 *
 * Streams binary AMH5Frame packets (see include/amh5_pins.h) over the native
 * USB-CDC port. The sensor read is stubbed so this builds cleanly before a
 * concrete driver (e.g. Adafruit_LIS3DH) is wired in; replace readSensor().
 *
 * SAFETY: 3.3 V ONLY. Confirm the MEMS breakout is powered from 3V3, never 5V,
 * before connecting. See amh5_pins.h.
 */

#include <Arduino.h>
#include <SPI.h>

#include "amh5_pins.h"

/* Dedicated SPI2 (HSPI) instance on the verified pin map. */
static SPIClass amh5Spi(HSPI);

static uint32_t g_seq = 0;

/* --- Safety guard: refuse to proceed if the pin map is misconfigured. --- */
static bool pinsAreSafe() {
  const int reserved[] = {0, 3, 35, 36, 37, 45, 46};
  const int used[] = {AMH5_PIN_CS, AMH5_PIN_MOSI, AMH5_PIN_SCK, AMH5_PIN_MISO};
  for (int u : used) {
    for (int r : reserved) {
      if (u == r) {
        return false; /* using a PSRAM/strapping pin — abort */
      }
    }
  }
  return true;
}

/*
 * Read one 3-axis sample as right-justified counts. STUB: returns zeros.
 * Replace with a real SPI register read from the LIS3DH / ADXL345, passing each
 * axis through amh5RightJustify().
 */
static void readSensor(int16_t &ax, int16_t &ay, int16_t &az) {
  ax = 0;
  ay = 0;
  az = 0;
}

static void sendFrame(int16_t ax, int16_t ay, int16_t az) {
  AMH5Frame frame;
  frame.magic = AMH5_FRAME_MAGIC;
  frame.seq = g_seq++;
  frame.micros = micros();
  frame.ax = ax;
  frame.ay = ay;
  frame.az = az;
  Serial.write(reinterpret_cast<const uint8_t *>(&frame), sizeof(frame));
}

void setup() {
  Serial.begin(115200); /* native USB-CDC; baud is nominal */

  if (!pinsAreSafe()) {
    /* Hard stop: a reserved pin is in use. Do not drive SPI. */
    while (true) {
      delay(1000);
    }
  }

  pinMode(AMH5_PIN_CS, OUTPUT);
  digitalWrite(AMH5_PIN_CS, HIGH);
  amh5Spi.begin(AMH5_PIN_SCK, AMH5_PIN_MISO, AMH5_PIN_MOSI, AMH5_PIN_CS);

  /* TODO: configure the sensor for AMH5_ODR_LIS3DH_HZ (12-bit High-Resolution)
   *       or AMH5_ODR_ADXL345_HZ (Full-Resolution). Never select a low-power
   *       8-bit mode for ML-grade capture. */
}

void loop() {
  int16_t ax, ay, az;
  readSensor(ax, ay, az);
  sendFrame(ax, ay, az);

  /* Pace to the ADXL345 default ODR. Replace with an interrupt/DRDY-driven read
   * for jitter-free timing in production. */
  delayMicroseconds(1000000UL / AMH5_ODR_ADXL345_HZ);
}
