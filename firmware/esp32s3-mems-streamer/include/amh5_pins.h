/*
 * Project AMH5 — verified ESP32-S3 pin map and binary framing protocol.
 *
 * Path A: ESP32-S3 <-> 3-axis MEMS accelerometer over the default SPI2 bus.
 *
 * SAFETY (non-negotiable):
 *   - 3.3 V logic ONLY. Never apply 5 V to the MEMS breakout: it exceeds the
 *     absolute maximum supply (LIS3DH 4.8 V, ADXL345 3.9 V).
 *   - Avoid PSRAM pins (GPIO 35-37) and strapping pins (0, 3, 45, 46).
 *   - Use the native USB-CDC port for streaming (ARDUINO_USB_CDC_ON_BOOT=1).
 *
 * The Python-side decoder (src/amh5/capture/mems_reader.py) must stay in step
 * with AMH5_FRAME_MAGIC and the AMH5Frame layout below.
 */

#ifndef AMH5_PINS_H
#define AMH5_PINS_H

#include <stdint.h>

/* ---- SPI2 pin map (verified) ---- */
#define AMH5_PIN_CS 10   /* chip select            */
#define AMH5_PIN_MOSI 11 /* master out / SDA / SDI */
#define AMH5_PIN_SCK 12  /* serial clock / SCL     */
#define AMH5_PIN_MISO 13 /* master in  / SDO / SA0 */

/* ---- Buttons, status light and sync pulse (ControlSpec in config.py) ---- */
#define AMH5_PIN_SYNC_BUTTON 5  /* to GND when pressed; internal pull-up */
#define AMH5_PIN_MARK_BUTTON 6  /* to GND when pressed; internal pull-up */
#define AMH5_PIN_LED 7          /* through 1 kOhm */
#define AMH5_PIN_PULSE 15       /* through 10 kOhm / 1 kOhm to the sync socket */
#define AMH5_DEBOUNCE_MS 40
#define AMH5_SYNC_PULSE_MS 10   /* the length tells the two buttons apart */
#define AMH5_MARK_PULSE_MS 2

/* ---- Sample-rate presets (output data rate, Hz) ---- */
/* LIS3DH: 1.344 kHz in 12-bit High-Resolution mode (fallback sensor).      */
/* High-Resolution bandwidth is only ODR/9 (~149 Hz), inside the haptic band.  */
/* Do NOT use the 5.376 kHz 8-bit Low-Power mode for ML-grade data.           */
#define AMH5_ODR_LIS3DH_HZ 1344
/* ADXL345: 3.2 kHz in Full-Resolution mode (10-13 bit, 3.9 mg/LSB),          */
/* 1.6 kHz bandwidth. The default. At this rate bit 0 of every sample is 0, so  */
/* the smallest real step is 2 counts (7.8 mg).                               */
#define AMH5_ODR_ADXL345_HZ 3200
#define AMH5_ADXL345_FULL_SCALE_G 16
/* ADXL345 bus: 3,200 Hz needs at least 2 MHz; the sensor allows at most 5 MHz. */
#define AMH5_ADXL345_SPI_HZ 5000000
#define AMH5_ADXL345_SPI_MODE 3
#define AMH5_ADXL345_DEVICE_ID 0xE5
#define AMH5_ADXL345_DATA_FORMAT 0x0B /* FULL_RES, right-justified, +/-16 g */

/* ---- Binary framing protocol ---- */
/* Frame sync word; must match FRAME_MAGIC in mems_reader.py.                  */
#define AMH5_FRAME_MAGIC 0xA3D5u

/*
 * One streamed sample frame (little-endian, packed = 16 bytes):
 *   magic  : uint16  frame sync word (AMH5_FRAME_MAGIC)
 *   seq    : uint32  monotonic counter; a gap means samples were lost
 *   micros : uint32  ESP32 micros() when the sample was taken
 *   ax,ay,az : int16 right-justified acceleration counts
 *
 * The LIS3DH left-justifies samples in its 16-bit registers: pass them through
 * amh5RightJustify(raw, AMH5_LIS3DH_SHIFT) before sending. The host never shifts.
 */
#pragma pack(push, 1)
typedef struct {
  uint16_t magic;
  uint32_t seq;
  uint32_t micros;
  int16_t ax;
  int16_t ay;
  int16_t az;
} AMH5Frame;
#pragma pack(pop)

/* A button press: same size as a sample, so the host can step through both. */
#define AMH5_EVENT_MAGIC 0xA3D6u
#define AMH5_EVENT_SYNC 1
#define AMH5_EVENT_MARK 2
#pragma pack(push, 1)
typedef struct {
  uint16_t magic;
  uint32_t seq;
  uint32_t micros;   /* when the sync pulse rose */
  uint16_t kind;
  uint16_t pulse_us;
  uint16_t spare;
} AMH5Event;
#pragma pack(pop)
#ifdef __cplusplus
static_assert(sizeof(AMH5Event) == sizeof(AMH5Frame), "one size for every frame");
#endif

/* Bits by which each sensor left-justifies a sample; must match left_shift_bits
 * in src/amh5/config.py. The ADXL345 is right-justified by default. */
#define AMH5_LIS3DH_SHIFT 4 /* 12-bit High-Resolution mode */
#define AMH5_ADXL345_SHIFT 0

/* Arithmetic shift down that keeps the sign. */
static inline int16_t amh5RightJustify(int16_t raw, uint8_t shift) {
  return (int16_t)(raw >> shift);
}

#endif /* AMH5_PINS_H */
