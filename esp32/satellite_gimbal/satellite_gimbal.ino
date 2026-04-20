#include <Arduino.h>
#include <SimpleFOC.h>

// PIN CONFIGURATION
#define PIN_PWM_A     25
#define PIN_PWM_B     26
#define PIN_PWM_C     27
#define PIN_ENABLE    14

// GLOBAL OBJECTS
MagneticSensorI2C sensor = MagneticSensorI2C(AS5600_I2C);
BLDCMotor motor = BLDCMotor(7); 
BLDCDriver3PWM driver = BLDCDriver3PWM(PIN_PWM_A, PIN_PWM_B, PIN_PWM_C, PIN_ENABLE);

float target_angle_rad = 0.0;
unsigned long last_status_ms = 0;

void setup() {
  Serial.begin(115200);
  delay(1000); 

  // --- Hardware Init ---
  Wire.begin();
  Wire.setClock(400000); 
  sensor.init();
  motor.linkSensor(&sensor);

  driver.voltage_power_supply = 12;
  driver.init();
  motor.linkDriver(&driver);

  // --- Control Configuration ---
  motor.controller = MotionControlType::angle;
  motor.PID_velocity.P = 0.03;
  motor.PID_velocity.I = 5.0;
  motor.PID_velocity.D = 0.001;
  motor.P_angle.P = 5.0; 
  motor.PID_velocity.output_ramp = 80; //leave this as 80
  motor.LPF_velocity.Tf = 0.02;

  // Limits
  motor.velocity_limit = 15;
  motor.voltage_limit = 3.5; 

  motor.init();

  // --- FOC Calibration ---
  Serial.println("Starting Calibration (initFOC)...");
  motor.voltage_limit = 5.5; // leave this as 5.5
  motor.initFOC();
  motor.voltage_limit = 3.5; // Back to safe limit
  
  if (motor.motor_status == FOCMotorStatus::motor_ready) {
    Serial.println("Calibration SUCCESS! Motor Ready.");
  } else {
    Serial.println("Calibration FAILED.");
  }
}

void loop() {
  motor.loopFOC();

  // --- 1.5° Deadzone Logic ---
  float current_angle_rad = motor.shaft_angle;
  float error_rad = target_angle_rad - current_angle_rad;
  
  if (abs(error_rad) < (1.5 * PI / 180.0)) {
    motor.move(current_angle_rad); 
  } else {
    motor.move(target_angle_rad);
  }

  serialReceiveUserCommand();

  // --- Python Status HUD Update (500ms) ---
  unsigned long now = millis();
  if (now - last_status_ms >= 500) {
    last_status_ms = now;
    Serial.print(" Uq:");
    Serial.print(motor.voltage.q, 3);
    Serial.print(" Vel:");
    Serial.print(motor.shaft_velocity, 2);

    Serial.println();
    Serial.print("POS:");
    Serial.print(motor.shaft_angle * 180.0 / PI, 2);
    Serial.print(" TGT:");
    Serial.println(target_angle_rad * 180.0 / PI, 2);
  }
}

void serialReceiveUserCommand() {
  static String inputString = "";
  while (Serial.available()) {
    char inChar = (char)Serial.read();
    if (inChar == '\n' || inChar == '\r') {
      if (inputString.length() > 0) {
        if (inputString.startsWith("A")) {
          float angle_deg = inputString.substring(1).toFloat();
          target_angle_rad = angle_deg * PI / 180.0;
          Serial.print("OK:");
          Serial.println(angle_deg, 2);
        } else {
          target_angle_rad = inputString.toFloat();
        }
        inputString = "";
      }
    } else {
      inputString += inChar;
    }
  }
}
