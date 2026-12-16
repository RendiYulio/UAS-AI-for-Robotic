/*
 * Firmware Arduino Uno Pan-Tilt Controller (UAS AI for Robotics)
 * Hardware: Arduino Uno + 2x MG995 Servo (Pan=Pin 9, Tilt=Pin 10)
 *           + Laser KY-008 (S=Pin 8, -=GND, middle pin NC)
 * Protokol: Line-based ASCII dengan XOR Checksum
 *           $CMD,seq,pan,tilt,laser,checksum  (laser opsional, 0/1)
 *           $ACK,seq,pan,tilt,laser,state,checksum
 */

#include <Servo.h>

// --- KONFIGURASI PIN ARDUINO UNO ---
const int PIN_PAN_SERVO  = 9;
const int PIN_TILT_SERVO = 10;
const int PIN_LASER      = 8;   // KY-008 signal pin (S)

// --- KONFIGURASI LASER KY-008 ---
// HIGH pada pin S = laser ON (modul aktif-high).
const bool LASER_ACTIVE_HIGH = true;

// --- SPESIFIKASI PULSA MG995 (Microseconds) ---
const int MIN_PULSE_US = 544;   // Pulsa 0 derajat standar Servo.h
const int MAX_PULSE_US = 2400;  // Pulsa 180 derajat

// --- SOFT LIMIT SUDUT (Derajat relatif terhadap pusat 0°) ---
const float PAN_MIN_DEG  = -80.0f;
const float PAN_MAX_DEG  =  80.0f;
const float TILT_MIN_DEG = -45.0f;
const float TILT_MAX_DEG =  45.0f;

// --- PENGHALUS GERAKAN (Slew Rate Limit) ---
const float MAX_STEP_DEG = 2.0f; // Langkah sudut per 20ms

// --- WATCHDOG TIMEOUT (ms) ---
const unsigned long WATCHDOG_TIMEOUT_MS = 500;

Servo panServo;
Servo tiltServo;

float targetPan = 0.0f;
float targetTilt = 0.0f;
float currentPan = 0.0f;
float currentTilt = 0.0f;

unsigned long lastCmdTime = 0;
bool isSafeState = false;
bool laserOn = false;

// Nyalakan/matikan laser KY-008 sesuai polaritas modul.
void setLaser(bool on) {
  bool active = LASER_ACTIVE_HIGH ? on : !on;
  digitalWrite(PIN_LASER, active ? HIGH : LOW);
}

// Konversi sudut (-90..+90 deg) ke pulsa mikrodetik (US)
int angleToPulse(float angleDeg) {
  float physDeg = constrain(angleDeg + 90.0f, 0.0f, 180.0f);
  return map((long)(physDeg * 10.0f), 0, 1800, MIN_PULSE_US, MAX_PULSE_US);
}

// Hitung XOR Checksum
uint8_t calculateChecksum(const char* str) {
  uint8_t chk = 0;
  for (int i = 0; str[i] != '\0' && str[i] != '*'; i++) {
    chk ^= (uint8_t)str[i];
  }
  return chk;
}

void sendACK(uint32_t seq, float pan, float tilt, int laser, int state) {
  char reply[64];
  char panStr[10];
  char tiltStr[10];
  // AVR-libc printf has no %f support: format floats with dtostrf instead.
  dtostrf(pan, 5, 1, panStr);
  dtostrf(tilt, 5, 1, tiltStr);
  snprintf(reply, sizeof(reply), "$ACK,%lu,%s,%s,%d,%d",
           seq, panStr, tiltStr, laser, state);
  uint8_t chk = calculateChecksum(reply);
  Serial.print(reply);
  Serial.print(",");
  if (chk < 16) Serial.print("0");
  Serial.println(chk, HEX);
}

void parseCommand(char* buf) {
  // Format: $CMD,<seq>,<pan_deg>,<tilt_deg>[,<laser>],<checksum>
  if (strncmp(buf, "$CMD,", 5) != 0) return;

  char* token = strtok(buf, ","); // $CMD
  if (!token) return;

  token = strtok(NULL, ","); // seq
  if (!token) return;
  uint32_t seq = strtoul(token, NULL, 10);

  token = strtok(NULL, ","); // pan
  if (!token) return;
  float pan = (float)atof(token);

  token = strtok(NULL, ","); // tilt
  if (!token) return;
  float tilt = (float)atof(token);

  // Field berikutnya bisa <laser> lalu <checksum>, atau langsung <checksum>.
  token = strtok(NULL, ",");
  if (!token) return;
  char* after = strtok(NULL, ",");
  int laser = -1; // -1 = tidak ada field laser, pertahankan state sebelumnya
  if (after != NULL) {
    laser = atoi(token);
  }

  // Batasi sudut sesuai soft limit
  pan = constrain(pan, PAN_MIN_DEG, PAN_MAX_DEG);
  tilt = constrain(tilt, TILT_MIN_DEG, TILT_MAX_DEG);

  targetPan = pan;
  targetTilt = tilt;

  if (laser >= 0) {
    laserOn = (laser != 0);
    setLaser(laserOn);
  }

  lastCmdTime = millis();
  isSafeState = false;

  // Kirim balasan ACK (sertakan status laser)
  sendACK(seq, currentPan, currentTilt, laserOn ? 1 : 0, 0);
}

void setup() {
  Serial.begin(115200);

  // Laser KY-008: pastikan OFF saat boot (safety)
  pinMode(PIN_LASER, OUTPUT);
  laserOn = false;
  setLaser(false);

  // Attach Servo ke Pin Arduino
  panServo.attach(PIN_PAN_SERVO, MIN_PULSE_US, MAX_PULSE_US);
  tiltServo.attach(PIN_TILT_SERVO, MIN_PULSE_US, MAX_PULSE_US);

  // Posisi awal di titik tengah (0 derajat)
  currentPan = 0.0f;
  currentTilt = 0.0f;
  targetPan = 0.0f;
  targetTilt = 0.0f;

  panServo.writeMicroseconds(angleToPulse(0.0f));
  tiltServo.writeMicroseconds(angleToPulse(0.0f));

  lastCmdTime = millis();
}

static char serialBuf[96];
static int bufIdx = 0;

void loop() {
  // 1. Membaca Serial Data dari Laptop / Jetson
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (bufIdx > 0) {
        serialBuf[bufIdx] = '\0';
        parseCommand(serialBuf);
        bufIdx = 0;
      }
    } else {
      if (bufIdx < sizeof(serialBuf) - 1) {
        serialBuf[bufIdx++] = c;
      }
    }
  }

  // 2. Watchdog Check (>500ms tanpa perintah -> SAFE)
  if (millis() - lastCmdTime > WATCHDOG_TIMEOUT_MS) {
    if (!isSafeState) {
      isSafeState = true;
      // SAFE: servo berhenti di posisi terakhir + laser dimatikan
      laserOn = false;
      setLaser(false);
    }
  }

  // 3. Update Gerakan Servo Berkelanjutan (Slew Rate Limit tiap 20ms)
  static unsigned long lastUpdate = 0;
  if (millis() - lastUpdate >= 20) {
    lastUpdate = millis();

    // Gerakkan Pan menuju Target
    if (abs(targetPan - currentPan) > 0.1f) {
      if (targetPan > currentPan) {
        currentPan += MAX_STEP_DEG;
        if (currentPan > targetPan) currentPan = targetPan;
      } else {
        currentPan -= MAX_STEP_DEG;
        if (currentPan < targetPan) currentPan = targetPan;
      }
      panServo.writeMicroseconds(angleToPulse(currentPan));
    }

    // Gerakkan Tilt menuju Target
    if (abs(targetTilt - currentTilt) > 0.1f) {
      if (targetTilt > currentTilt) {
        currentTilt += MAX_STEP_DEG;
        if (currentTilt > targetTilt) currentTilt = targetTilt;
      } else {
        currentTilt -= MAX_STEP_DEG;
        if (currentTilt < targetTilt) currentTilt = targetTilt;
      }
      tiltServo.writeMicroseconds(angleToPulse(currentTilt));
    }
  }
}
