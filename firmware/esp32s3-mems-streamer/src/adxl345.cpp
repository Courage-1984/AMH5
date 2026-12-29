#include "adxl345.h"

#include "amh5_pins.h"

namespace {
/* 3,200 Hz needs at least 2 MHz; the sensor allows at most 5 MHz. Mode 3. */
const SPISettings kBus(5000000, MSBFIRST, SPI_MODE3);

const uint8_t kRead = 0x80, kMultiByte = 0x40;
const uint8_t DEVID = 0x00, BW_RATE = 0x2C, POWER_CTL = 0x2D, INT_ENABLE = 0x2E;
const uint8_t DATA_FORMAT = 0x31, DATAX0 = 0x32, FIFO_CTL = 0x38, FIFO_STATUS = 0x39;

const uint8_t kDeviceId = 0xE5;
const uint8_t kRate3200 = 0x0F;       /* normal power, 3,200 Hz */
const uint8_t kFullRes16g = 0x0B;     /* FULL_RES, right-justified, +/-16 g */
const uint8_t kFifoStream = 0x80;     /* keep the newest 32 samples */
const uint8_t kMeasure = 0x08;

static_assert(AMH5_ODR_ADXL345_HZ == 3200, "kRate3200 must match the header");
static_assert(AMH5_ADXL345_FULL_SCALE_G == 16, "kFullRes16g must match the header");
}  // namespace

uint8_t Adxl345::readRegister(uint8_t reg) {
  spi_.beginTransaction(kBus);
  digitalWrite(cs_, LOW);
  spi_.transfer(kRead | reg);
  const uint8_t value = spi_.transfer(0);
  digitalWrite(cs_, HIGH);
  spi_.endTransaction();
  return value;
}

void Adxl345::writeRegister(uint8_t reg, uint8_t value) {
  spi_.beginTransaction(kBus);
  digitalWrite(cs_, LOW);
  spi_.transfer(reg);
  spi_.transfer(value);
  digitalWrite(cs_, HIGH);
  spi_.endTransaction();
}

bool Adxl345::begin() {
  if (readRegister(DEVID) != kDeviceId) {
    return false;
  }
  writeRegister(POWER_CTL, 0); /* standby while configuring */
  writeRegister(INT_ENABLE, 0);
  writeRegister(BW_RATE, kRate3200);
  writeRegister(DATA_FORMAT, kFullRes16g);
  writeRegister(FIFO_CTL, 0); /* bypass empties the FIFO */
  writeRegister(FIFO_CTL, kFifoStream);
  const bool stuck = readRegister(BW_RATE) == kRate3200 &&
                     readRegister(DATA_FORMAT) == kFullRes16g &&
                     readRegister(FIFO_CTL) == kFifoStream;
  writeRegister(POWER_CTL, kMeasure);
  return stuck;
}

uint8_t Adxl345::available() { return readRegister(FIFO_STATUS) & 0x3F; }

void Adxl345::read(int16_t &x, int16_t &y, int16_t &z) {
  uint8_t raw[6] = {0};
  spi_.beginTransaction(kBus);
  digitalWrite(cs_, LOW);
  spi_.transfer(kRead | kMultiByte | DATAX0);
  /* All six bytes in one burst: a shorter read would lose the rest of the sample. */
  spi_.transfer(raw, sizeof(raw));
  digitalWrite(cs_, HIGH);
  spi_.endTransaction();
  delayMicroseconds(5); /* the FIFO needs 5 us to bring up the next sample */
  x = (int16_t)(raw[0] | (raw[1] << 8));
  y = (int16_t)(raw[2] | (raw[3] << 8));
  z = (int16_t)(raw[4] | (raw[5] << 8));
}
