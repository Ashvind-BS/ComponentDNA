#include <Arduino.h>
#include <math.h>

#define RES_PIN     34
#define CHARGE_PIN  25
#define CAP_PIN     35
#define DIODE_PIN   32
#define BUTTON      33

#define GREEN       14
#define YELLOW      26
#define RED         27

// Reference values. Match the physical test fixture before relying on results.
const float R_REF = 10000.0f;
const float R_CAP = 10000.0f;
const float VS = 3.3f;

// Nominal demonstration parts currently assumed by this firmware.
const float NOMINAL_R = 15000.0f;
const float NOMINAL_C = 10.0f;
const float RES_TOLERANCE_PERCENT = 5.0f;
const float CAP_TOLERANCE_PERCENT = 20.0f;

void allOff() {
  digitalWrite(GREEN, LOW);
  digitalWrite(YELLOW, LOW);
  digitalWrite(RED, LOW);
}

void showLED(int status) {
  allOff();
  if (status == 0) digitalWrite(GREEN, HIGH);
  else if (status == 1) digitalWrite(YELLOW, HIGH);
  else digitalWrite(RED, HIGH);
}

float readVoltage(int pin) {
  uint32_t sum = 0;
  for (int i = 0; i < 20; i++) {
    sum += analogReadMilliVolts(pin);
    delay(2);
  }
  return (sum / 20.0f) / 1000.0f;
}

float measureResistance() {
  float voltage = readVoltage(RES_PIN);
  if (voltage <= 0.15f || voltage >= VS - 0.05f) return -1.0f;
  return R_REF * voltage / (VS - voltage);
}

float measureCapacitance() {
  // Discharge before starting a new RC timing measurement.
  digitalWrite(CHARGE_PIN, LOW);
  unsigned long start = millis();
  while (analogReadMilliVolts(CAP_PIN) > 30) {
    if (millis() - start > 10000UL) return -1.0f;
    delay(5);
  }

  // Charge to about 63.2% of 3.3 V (one time constant).
  unsigned long chargeStart = micros();
  digitalWrite(CHARGE_PIN, HIGH);
  while (analogReadMilliVolts(CAP_PIN) < 2086) {
    if (micros() - chargeStart > 10000000UL) {
      digitalWrite(CHARGE_PIN, LOW);
      return -1.0f;
    }
  }

  unsigned long elapsed = micros() - chargeStart;
  digitalWrite(CHARGE_PIN, LOW);
  if (elapsed < 100UL) return -1.0f;
  return (float)elapsed / R_CAP; // microseconds / ohms = microfarads
}

int classify(float measured, float nominal, float passLimit, float warningLimit) {
  if (measured < 0.0f || nominal <= 0.0f) return 2;
  float error = fabsf(measured - nominal) / nominal * 100.0f;
  if (error <= passLimit) return 0;
  if (error <= warningLimit) return 1;
  return 2;
}

const char* statusName(int status) {
  if (status == 0) return "PASS";
  if (status == 1) return "WARNING";
  return "FAIL";
}

// One complete JSON line is the agreed serial protocol for the web page and reader.
// The prefix makes it easy to distinguish data packets from human-readable logs.
void printResults(float resistance, float capacitance, float diode,
                  int rStatus, int cStatus, int dStatus, int overall) {
  Serial.printf(
    "CDNA:{\"type\":\"COMPONENT_TEST\","
    "\"resistance_ohm\":%.2f,\"nominal_resistance_ohm\":%.2f,"
    "\"resistance_tolerance_percent\":%.1f,\"resistance_status\":\"%s\","
    "\"capacitance_uF\":%.3f,\"nominal_capacitance_uF\":%.2f,"
    "\"capacitance_tolerance_percent\":%.1f,\"capacitance_status\":\"%s\","
    "\"diode_forward_voltage_V\":%.3f,\"diode_status\":\"%s\","
    "\"overall_status\":\"%s\"}\n",
    resistance, NOMINAL_R, RES_TOLERANCE_PERCENT, statusName(rStatus),
    capacitance, NOMINAL_C, CAP_TOLERANCE_PERCENT, statusName(cStatus),
    diode, statusName(dStatus), statusName(overall)
  );
}

void runTest() {
  allOff();
  Serial.println();
  Serial.println("================================");
  Serial.println("       COMPONENTDNA TEST");
  Serial.println("================================");

  Serial.println("Testing resistance...");
  float resistance = measureResistance();
  int rStatus = classify(resistance, NOMINAL_R, RES_TOLERANCE_PERCENT, RES_TOLERANCE_PERCENT * 1.5f);
  if (resistance < 0) Serial.println("Resistance: Measurement Error");
  else { Serial.print("Resistance: "); Serial.print(resistance, 2); Serial.println(" Ohm"); }
  showLED(rStatus);
  delay(700);

  Serial.println("Testing capacitance...");
  float capacitance = measureCapacitance();
  int cStatus = classify(capacitance, NOMINAL_C, CAP_TOLERANCE_PERCENT, CAP_TOLERANCE_PERCENT * 1.5f);
  if (capacitance < 0) Serial.println("Capacitance: Measurement Error");
  else { Serial.print("Capacitance: "); Serial.print(capacitance, 3); Serial.println(" uF"); }
  showLED(cStatus);
  delay(700);

  Serial.println("Testing diode...");
  float diode = readVoltage(DIODE_PIN);
  int dStatus;
  if (diode >= 0.50f && diode <= 0.85f) dStatus = 0;
  else if (diode >= 0.30f && diode <= 1.00f) dStatus = 1;
  else dStatus = 2;
  Serial.print("Diode Forward Voltage: ");
  Serial.print(diode, 3);
  Serial.println(" V");
  showLED(dStatus);
  delay(700);

  int overall = max(rStatus, max(cStatus, dStatus));
  showLED(overall);
  Serial.print("OVERALL RESULT: ");
  Serial.println(statusName(overall));

  printResults(resistance, capacitance, diode, rStatus, cStatus, dStatus, overall);
  Serial.println("TEST COMPLETE");
  Serial.println();
}

void setup() {
  Serial.begin(115200);
  pinMode(BUTTON, INPUT_PULLUP);
  pinMode(CHARGE_PIN, OUTPUT);
  pinMode(GREEN, OUTPUT);
  pinMode(YELLOW, OUTPUT);
  pinMode(RED, OUTPUT);
  digitalWrite(CHARGE_PIN, LOW);
  allOff();

  analogReadResolution(12);
  analogSetPinAttenuation(RES_PIN, ADC_11db);
  analogSetPinAttenuation(CAP_PIN, ADC_11db);
  analogSetPinAttenuation(DIODE_PIN, ADC_11db);

  Serial.println();
  Serial.println("================================");
  Serial.println("       COMPONENTDNA");
  Serial.println("       SYSTEM STARTED");
  Serial.println("================================");
  Serial.println("Press button to start testing.");
}

void loop() {
  if (digitalRead(BUTTON) == LOW) {
    delay(50);
    if (digitalRead(BUTTON) == LOW) {
      runTest();
      while (digitalRead(BUTTON) == LOW) delay(10);
      delay(100);
    }
  }
}
