/*
 * ADXL345 over 4-wire SPI, sampled through its own FIFO.
 *
 * The sensor's clock sets the sample rate. The FIFO holds 32 samples (10 ms at
 * 3,200 Hz), so the main loop may be late without losing any, and no interrupt
 * wire is needed. Register details: Analog Devices ADXL345 datasheet.
 */

#ifndef ADXL345_H
#define ADXL345_H

#include <Arduino.h>
#include <SPI.h>

class Adxl345 {
 public:
  static const uint8_t kFifoDepth = 32;

  Adxl345(SPIClass &spi, int csPin) : spi_(spi), cs_(csPin) {}

  /* Configure 3,200 Hz, Full-Resolution, +/-16 g, FIFO in stream mode.
   * Returns false if the sensor does not answer or a setting did not stick. */
  bool begin();

  /* Samples waiting to be read (0 to 32). */
  uint8_t available();

  /* Read the oldest waiting sample as right-justified counts. */
  void read(int16_t &x, int16_t &y, int16_t &z);

 private:
  uint8_t readRegister(uint8_t reg);
  void writeRegister(uint8_t reg, uint8_t value);

  SPIClass &spi_;
  int cs_;
};

#endif /* ADXL345_H */
