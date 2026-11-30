/**
 * This following code is uploaded to an Arduino UNO R4 board connected to a laptop through the COM6 port and USB-c cable.
 * The code listens for a serial command from bridge script indicating connection. Sets to the time received from the bridge script 
 * and sends a pest image name and timestamp every 3 seconds.
 */

#include "RTC.h"
const char* pestImages[] = {
  "rodent.jpg",
  "boar.jpg",
  "coyote.jpg",
  "rabbit.jpg",
  "boar2.jpg",
  "farm.jpg"
};
const int N = sizeof(pestImages) / sizeof(pestImages[0]);
const int ALERT_PIN = 13;
int i = 0;

void setup() {
  Serial.begin(115200);
  while (!Serial) {}

  RTC.begin();

  // Wait for laptop to establish bridge for latest time and set time
  while (!Serial.available()) { delay(10); }
  long epoch = Serial.parseInt();          // skips the 'T', reads the number
  while (Serial.available()) Serial.read();
  RTCTime startTime((time_t)epoch);
  RTC.setTime(startTime);

  randomSeed(analogRead(A0));
  pinMode(ALERT_PIN, OUTPUT);
}

void printTimestamp() {
  RTCTime now;
  RTC.getTime(now);
  char buf[21];
  snprintf(buf, sizeof(buf), "%04d-%02d-%02dT%02d:%02d:%02dZ",
    now.getYear(), Month2int(now.getMonth()), now.getDayOfMonth(),
    now.getHour(), now.getMinutes(), now.getSeconds());
  Serial.print(buf);
}

void checkAlert() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    if (cmd.startsWith("ALERT")) {
      digitalWrite(ALERT_PIN, HIGH);
      delay(1000);
      digitalWrite(ALERT_PIN, LOW);
    }
  }
}

void waitAndCheck(unsigned long ms) {
  unsigned long start = millis();
  while (millis() - start < ms) {
    checkAlert();
    delay(10);
  }
}

void loop() {
  Serial.print("SENDING:");
  Serial.print(pestImages[i]);
  i = (i + 1) % N;

  Serial.print("|");
  
  printTimestamp();
  Serial.println();
  
  waitAndCheck(3000);
}