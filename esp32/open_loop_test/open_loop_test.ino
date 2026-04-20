#include <Arduino.h>
#include <SimpleFOC.h>

// PIN CONFIGURATION (Matching your setup)
#define PIN_PWM_A     25
#define PIN_PWM_B     26
#define PIN_PWM_C     27
#define PIN_ENABLE    14 

// BLDC motor & driver instance
BLDCMotor motor = BLDCMotor(7);
BLDCDriver3PWM driver = BLDCDriver3PWM(PIN_PWM_A, PIN_PWM_B, PIN_PWM_C, PIN_ENABLE);

float target_velocity = 2.0; // Start with slow rotation (rad/s)

void setup() {
  Serial.begin(115200);
  delay(1000);

  // Initialize driver
  driver.voltage_power_supply = 12;
  driver.init();
  motor.linkDriver(&driver);

  // --- OPEN LOOP CONFIGURATION ---
  motor.controller = MotionControlType::velocity_openloop;
  motor.voltage_limit = 5.0;   // Sufficient voltage for open-loop
  motor.velocity_limit = 10.0;
  
  motor.init();

  Serial.println("Open-Loop Velocity Test Ready!");
  Serial.println("Motor should start rotating at 2 rad/s.");
  Serial.println("Type a number (e.g. 5.0) to change speed. Type 0 to stop.");
}

void loop() {
  // Use target_velocity as set by the user or default
  motor.move(target_velocity);
  
  // Read target velocity from Serial
  if (Serial.available() > 0) {
    target_velocity = Serial.parseFloat();
    Serial.print("New target velocity: ");
    Serial.println(target_velocity);
  }
}
