// respirAI pulse / SpO2 test (task F12): the MAX30102 on its own, with no Bluetooth and no app.
// Flash this sketch, open the Serial Monitor at 115200 and read what it says. It needs no library.
//
// At start it checks the wiring and names the likely fault: nothing on the I2C bus (power, SDA, SCL), a chip that
// isn't a MAX30102, the INT wire (optional). Then, once a second, one line: the raw IR and red levels, whether a
// finger is on the window, and once the signal is steady the heart rate, SpO2 and a quality from 0 to 100.
//
// Commands (type the letter + Enter):  p  Serial Plotter view (the pulse wave)   r  check the wiring again
//                                      +  /  -  LEDs brighter / dimmer           s  swap red and IR (some modules have them swapped)
//
// It is a test, not a medical device: compare with a pulse oximeter from a pharmacy, or a watch, on the same finger.

#include <Wire.h>

// ---------- wiring (XIAO ESP32-S3), as docs/ADDONS.md and the assembly guide ----------
constexpr int PIN_SDA = 5;   // D4
constexpr int PIN_SCL = 6;   // D5
constexpr int PIN_INT = 4;   // D3, optional

// ---------- MAX30102 ----------
constexpr uint8_t ADDR = 0x57;
constexpr uint8_t REG_INT_STATUS1 = 0x00, REG_INT_ENABLE1 = 0x02, REG_INT_ENABLE2 = 0x03;
constexpr uint8_t REG_FIFO_WR = 0x04, REG_FIFO_OVF = 0x05, REG_FIFO_RD = 0x06, REG_FIFO_DATA = 0x07;
constexpr uint8_t REG_FIFO_CONFIG = 0x08, REG_MODE = 0x09, REG_SPO2_CONFIG = 0x0A;
constexpr uint8_t REG_LED_RED = 0x0C, REG_LED_IR = 0x0D;
constexpr uint8_t REG_TEMP_INT = 0x1F, REG_TEMP_FRAC = 0x20, REG_TEMP_CONFIG = 0x21;
constexpr uint8_t REG_PART_ID = 0xFF;
constexpr uint8_t PART_ID = 0x15;

// 400 samples/s averaged by 4 = 100 samples/s, 411 us pulses = 18-bit, 4096 nA full scale
constexpr int RATE = 100;
constexpr uint32_t FULL_SCALE = 262143;      // 2^18 - 1
constexpr uint32_t SATURATED = 250000;       // a level this high is clipped: LEDs dimmer
constexpr uint32_t FINGER = 50000;           // IR above this = a finger on the window (without one it reads a few thousand)

// ---------- analysis ----------
constexpr int WINDOW = 4 * RATE;             // 4 s of samples per result
constexpr int MIN_GAP = RATE * 60 / 200;     // 200 bpm at most
constexpr int MAX_GAP = RATE * 60 / 35;      // 35 bpm at least
constexpr int SETTLE = 2 * RATE;             // samples ignored after a finger arrives or the LEDs change

// One result (defined up here: Arduino declares the functions that use it above them).
struct Result {
  bool ok = false;
  float bpm = 0, spo2 = 0, ratio = 0;
  int quality = 0, beats = 0;
};

static uint32_t irBuf[WINDOW], redBuf[WINDOW];
static int head = 0, filled = 0, settle = SETTLE;
static uint8_t ledCurrent = 0x1F;            // 0.2 mA per step: 0x1F = 6.2 mA
static bool swapped = false, plotter = false, chipOk = false;
static uint32_t lastReport = 0;
static float plotDcIr = 0, plotDcRed = 0;

static bool writeReg(uint8_t reg, uint8_t v) {
  Wire.beginTransmission(ADDR);
  Wire.write(reg);
  Wire.write(v);
  return Wire.endTransmission() == 0;
}

static bool readRegs(uint8_t reg, uint8_t* out, size_t n) {
  Wire.beginTransmission(ADDR);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((int)ADDR, (int)n) != (int)n) return false;
  for (size_t i = 0; i < n; i++) out[i] = Wire.read();
  return true;
}

static int readReg(uint8_t reg) {
  uint8_t v;
  return readRegs(reg, &v, 1) ? v : -1;
}

static void setLeds(uint8_t current) {
  ledCurrent = current;
  writeReg(REG_LED_RED, current);
  writeReg(REG_LED_IR, current);
  settle = SETTLE;
}

static void clearFifo() {
  writeReg(REG_FIFO_WR, 0);
  writeReg(REG_FIFO_OVF, 0);
  writeReg(REG_FIFO_RD, 0);
}

static void printBusScan() {
  int found = 0;
  Serial.print("  Devices on the I2C bus:");
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) {
      Serial.printf(" 0x%02X", a);
      found++;
    }
  }
  Serial.println(found ? "" : " none");
}

// Checks the wiring and sets the chip up. Returns false, with the fault named, if the MAX30102 can't be used.
static bool checkWiring() {
  Serial.println();
  Serial.println("=== MAX30102: wiring check ===");
  Wire.begin(PIN_SDA, PIN_SCL, 400000);

  Wire.beginTransmission(ADDR);
  if (Wire.endTransmission() != 0) {
    Serial.println("FAULT: nothing answers at 0x57.");
    printBusScan();
    Serial.println("  Check: VIN on the 3V3 Y, GND on the GND Y, SDA on D4, SCL on D5 (not swapped),");
    Serial.println("  and that no solder joint touches its neighbour. Then type r + Enter.");
    return false;
  }
  const int part = readReg(REG_PART_ID);
  if (part != PART_ID) {
    Serial.printf("FAULT: something answers at 0x57, but its part ID is 0x%02X, not 0x15.\n", part & 0xFF);
    Serial.println("  It is not a MAX30102 (a MAX30100 has another register map). This test won't read it.");
    return false;
  }
  Serial.println("OK: the MAX30102 answers on SDA D4 / SCL D5 (part ID 0x15).");

  writeReg(REG_MODE, 0x40);                  // reset
  delay(10);
  for (int i = 0; i < 50 && (readReg(REG_MODE) & 0x40); i++) delay(2);

  // the chip's own thermometer: a sanity check of the I2C reads
  writeReg(REG_TEMP_CONFIG, 0x01);
  delay(40);
  const int ti = readReg(REG_TEMP_INT), tf = readReg(REG_TEMP_FRAC);
  if (ti >= 0 && tf >= 0) Serial.printf("OK: chip temperature %.1f C (room temperature, or a bit more, is right).\n", (int8_t)ti + tf * 0.0625f);

  writeReg(REG_FIFO_CONFIG, 0x5F);           // average 4, roll over when full
  writeReg(REG_SPO2_CONFIG, 0x2F);           // 4096 nA range, 400 samples/s, 411 us (18-bit)
  writeReg(REG_MODE, 0x03);                  // SpO2 mode: red and IR
  setLeds(ledCurrent);

  // INT: open drain, low while a sample waits unread. Optional: the test reads the FIFO by polling.
  pinMode(PIN_INT, INPUT_PULLUP);
  writeReg(REG_INT_ENABLE1, 0x40);           // PPG_RDY
  writeReg(REG_INT_ENABLE2, 0x00);
  readReg(REG_INT_STATUS1);
  clearFifo();
  bool sawLow = false, sawHigh = false;
  for (int i = 0; i < 6; i++) {
    readReg(REG_INT_STATUS1);                // clears it: INT goes high
    delayMicroseconds(300);
    if (digitalRead(PIN_INT) == HIGH) sawHigh = true;
    const uint32_t t = millis();
    while (millis() - t < 30)
      if (digitalRead(PIN_INT) == LOW) { sawLow = true; break; }
  }
  writeReg(REG_INT_ENABLE1, 0x00);
  if (sawLow && sawHigh) Serial.println("OK: INT on D3 works.");
  else if (!sawLow) Serial.println("note: INT on D3 never goes low. Not connected? It is optional: the test works without it.");
  else Serial.println("note: INT on D3 stays low. A short to GND? It is optional, but check that joint.");

  clearFifo();
  head = filled = 0;
  settle = SETTLE;
  Serial.println();
  Serial.println("Put a fingertip on the window, light pressure, and keep still. The first result comes after ~6 s.");
  Serial.println("Commands: p plotter, r check again, + / - LEDs, s swap red and IR.");
  Serial.println();
  return true;
}

// Moves every new sample out of the chip's FIFO into the 4 s window.
static int readFifo() {
  const int wr = readReg(REG_FIFO_WR), rd = readReg(REG_FIFO_RD);
  if (wr < 0 || rd < 0) return -1;
  int n = (wr - rd) & 0x1F;
  int got = 0;
  while (n > 0) {
    const int chunk = n > 16 ? 16 : n;       // 6 bytes per sample, the ESP32 Wire buffer holds 128
    uint8_t b[16 * 6];
    if (!readRegs(REG_FIFO_DATA, b, chunk * 6)) return -1;
    for (int i = 0; i < chunk; i++) {
      const uint8_t* s = b + i * 6;
      uint32_t first = ((uint32_t)s[0] << 16 | (uint32_t)s[1] << 8 | s[2]) & FULL_SCALE;   // LED1 = red
      uint32_t second = ((uint32_t)s[3] << 16 | (uint32_t)s[4] << 8 | s[5]) & FULL_SCALE;  // LED2 = IR
      const uint32_t red = swapped ? second : first, ir = swapped ? first : second;
      if (ir < FINGER) settle = SETTLE;                 // no finger: start over when it comes
      if (settle > 0) {
        settle--;
        if (settle == 0) head = filled = 0;
      }
      irBuf[head] = ir;
      redBuf[head] = red;
      head = (head + 1) % WINDOW;
      if (filled < WINDOW) filled++;
      if (plotter) {
        // the pulse wave, inverted (more blood = less light back) and with the slow drift taken out
        if (plotDcIr == 0) { plotDcIr = ir; plotDcRed = red; }
        plotDcIr += (ir - plotDcIr) * 0.02f;
        plotDcRed += (red - plotDcRed) * 0.02f;
        static int k = 0;
        if (++k % 2 == 0) Serial.printf("ir:%.0f red:%.0f\n", plotDcIr - ir, plotDcRed - red);
      }
    }
    n -= chunk;
    got += chunk;
  }
  return got;
}

// The last 4 s -> heart rate from the gaps between beats, SpO2 from the ratio of red to IR pulsation.
static Result analyse() {
  static float ir[WINDOW], red[WINDOW], acIr[WINDOW], acRed[WINDOW];
  Result r;
  if (filled < WINDOW) return r;
  double dcIr = 0, dcRed = 0;
  for (int i = 0; i < WINDOW; i++) {
    const int j = (head + i) % WINDOW;       // oldest first
    ir[i] = irBuf[j];
    red[i] = redBuf[j];
    dcIr += ir[i];
    dcRed += red[i];
  }
  dcIr /= WINDOW;
  dcRed /= WINDOW;

  // AC: minus a 1 s moving mean (the slow drift), smoothed, inverted so a beat is a peak
  constexpr int HALF = RATE / 2;
  for (int i = 0; i < WINDOW; i++) {
    const int a = max(0, i - HALF), b = min(WINDOW - 1, i + HALF);
    double mi = 0, mr = 0;
    for (int k = a; k <= b; k++) { mi += ir[k]; mr += red[k]; }
    mi /= (b - a + 1);
    mr /= (b - a + 1);
    acIr[i] = mi - ir[i];
    acRed[i] = mr - red[i];
  }
  for (int pass = 0; pass < 2; pass++)       // twice: a gentle low-pass, ~8 Hz; a pulse has nothing above ~5 Hz
    for (int i = WINDOW - 1; i >= 4; i--) {
      acIr[i] = (acIr[i] + acIr[i - 1] + acIr[i - 2] + acIr[i - 3] + acIr[i - 4]) / 5;
      acRed[i] = (acRed[i] + acRed[i - 1] + acRed[i - 2] + acRed[i - 3] + acRed[i - 4]) / 5;
    }

  // beats: local peaks above 40 % of the biggest one, at least MIN_GAP apart
  float top = 0;
  for (int i = HALF; i < WINDOW - 2; i++) top = max(top, acIr[i]);
  if (top <= 0) return r;
  int peaks[WINDOW / MIN_GAP + 2], np = 0;
  for (int i = HALF; i < WINDOW - 2; i++) {
    if (acIr[i] < 0.4f * top || acIr[i] < acIr[i - 1] || acIr[i] < acIr[i + 1] || acIr[i] < acIr[i + 2]) continue;
    if (np > 0 && i - peaks[np - 1] < MIN_GAP) {
      if (acIr[i] > acIr[peaks[np - 1]]) peaks[np - 1] = i;   // the higher of two close peaks
      continue;
    }
    if (np < (int)(sizeof(peaks) / sizeof(peaks[0]))) peaks[np++] = i;
  }
  r.beats = np;
  if (np < 3) return r;

  // gaps: the median sets the rate, their spread sets the quality
  int gaps[sizeof(peaks) / sizeof(peaks[0])], ng = 0;
  for (int i = 1; i < np; i++) gaps[ng++] = peaks[i] - peaks[i - 1];
  for (int i = 1; i < ng; i++)
    for (int k = i; k > 0 && gaps[k] < gaps[k - 1]; k--) { const int t = gaps[k]; gaps[k] = gaps[k - 1]; gaps[k - 1] = t; }
  const float median = ng % 2 ? gaps[ng / 2] : (gaps[ng / 2 - 1] + gaps[ng / 2]) / 2.0f;
  if (median < MIN_GAP || median > MAX_GAP) return r;
  float spread = 0;
  for (int i = 0; i < ng; i++) spread = max(spread, fabsf(gaps[i] - median) / median);
  r.bpm = 60.0f * RATE / median;

  // SpO2: R = (AC/DC red) / (AC/DC IR); Maxim's calibration curve for the MAX30102. The red AC is taken as its
  // regression on the IR wave, so noise that isn't in both (most of it) doesn't raise R; their correlation says how clean it is.
  double si = 0, sr = 0, sx = 0;
  for (int i = HALF; i < WINDOW; i++) { si += acIr[i] * acIr[i]; sr += acRed[i] * acRed[i]; sx += acIr[i] * acRed[i]; }
  if (si <= 0 || sr <= 0 || dcRed <= 0) return r;
  const double rmsIr = sqrt(si / (WINDOW - HALF));
  const float corr = sx / sqrt(si * sr);
  r.ratio = (sx / si) * dcIr / dcRed;
  r.spo2 = -45.060f * r.ratio * r.ratio + 30.354f * r.ratio + 94.845f;
  const bool ratioOk = r.ratio > 0.3f && r.ratio < 1.3f;

  // quality: steady gaps, a pulse big enough to read, a believable ratio
  const float perfusion = 100.0f * rmsIr / dcIr;                // % of the light that pulses; 0.1-2 % on a finger
  int q = 100;
  q -= (int)(spread * 150);                                      // 20 % spread between beats costs 30
  if (perfusion < 0.05f) q -= 50;
  else if (perfusion < 0.1f) q -= 20;
  if (!ratioOk) q -= 50;
  if (corr < 0.9f) q -= (int)((0.9f - corr) * 200);              // red and IR should pulse together
  r.quality = constrain(q, 0, 100);
  r.spo2 = constrain(r.spo2, 0.0f, 100.0f);
  r.ok = ratioOk && r.quality >= 40;
  return r;
}

static void report() {
  const int last = (head + WINDOW - 1) % WINDOW;
  const uint32_t ir = filled ? irBuf[last] : 0, red = filled ? redBuf[last] : 0;
  Serial.printf("IR %6lu  red %6lu  LEDs %.1f mA | ", (unsigned long)ir, (unsigned long)red, ledCurrent * 0.2f);
  if (ir >= SATURATED || red >= SATURATED) {
    Serial.println("too bright, the signal is clipped: type - + Enter for dimmer LEDs");
    return;
  }
  if (ir < FINGER) {
    Serial.println("no finger on the window");
    return;
  }
  if (settle > 0 || filled < WINDOW) {
    const int left = settle > 0 ? settle + WINDOW : WINDOW - filled;
    Serial.printf("finger on, settling (%d s)\n", (left + RATE - 1) / RATE);
    return;
  }
  const Result r = analyse();
  if (r.bpm == 0) {
    Serial.printf("finger on, no steady pulse (%d beats in 4 s). Keep still, lighter pressure.\n", r.beats);
    return;
  }
  Serial.printf("pulse %3.0f bpm  SpO2 %3.0f %%  quality %3d  (R %.2f)%s\n", r.bpm, r.spo2, r.quality, r.ratio,
                r.ok ? "" : "  <- not reliable yet");
  if (r.ratio > 1.3f && !swapped) Serial.println("  R far too high: if it stays so, type s + Enter (red and IR swapped on this module).");
}

void setup() {
  Serial.begin(115200);
  const uint32_t t = millis();
  while (!Serial && millis() - t < 3000) delay(10);
  delay(300);
  Serial.println("respirAI MAX30102 test (pulse and SpO2)");
  chipOk = checkWiring();
}

void loop() {
  while (Serial.available()) {
    const char c = Serial.read();
    if (c == 'p') { plotter = !plotter; plotDcIr = plotDcRed = 0; }
    else if (c == 'r') chipOk = checkWiring();
    else if (c == '+' && chipOk) { setLeds(min(ledCurrent + 8, 0xFF)); Serial.printf("LEDs %.1f mA\n", ledCurrent * 0.2f); }
    else if (c == '-' && chipOk) { setLeds(max(ledCurrent - 8, 4)); Serial.printf("LEDs %.1f mA\n", ledCurrent * 0.2f); }
    else if (c == 's') { swapped = !swapped; head = filled = 0; settle = SETTLE; Serial.printf("red and IR %s\n", swapped ? "swapped" : "as the datasheet"); }
  }
  if (!chipOk) { delay(20); return; }
  if (readFifo() < 0) {
    Serial.println("FAULT: the MAX30102 stopped answering. A loose wire? Type r + Enter to check again.");
    chipOk = false;
    return;
  }
  if (!plotter && millis() - lastReport >= 1000) {
    lastReport = millis();
    report();
  }
  delay(10);
}
