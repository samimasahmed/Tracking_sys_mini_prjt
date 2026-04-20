# Satellite & Weather Balloon Tracker

A computer vision tracking system that detects satellite and weather balloon printouts using template matching, and drives a FOC-controlled BLDC gimbal motor to keep the target centered in frame.

## Architecture

```
┌─────────────┐    Serial (USB)    ┌─────────────┐
│   PC/Laptop │ ──────────────────>│    ESP32     │
│             │   "A<angle>\n"     │             │
│  - Webcam   │ <──────────────────│  - SimpleFOC │
│  - OpenCV   │   "OK:<angle>\n"   │  - BLDC PWM  │
│  - PID      │                    │  - AS5600    │
└─────────────┘                    └──────┬──────┘
                                          │ 3-phase PWM
                                          ▼
                                   ┌─────────────┐
                                   │ BLDC Gimbal  │
                                   │   Motor      │
                                   │ + Camera     │
                                   └─────────────┘
```

### Data Flow

1. Webcam captures a frame
2. Template matching detects satellite/balloon printout in the frame
3. PID controller computes horizontal pixel error (object center vs frame center)
4. Error is converted to an angle correction (degrees)
5. Angle command is sent to ESP32 over Serial USB
6. ESP32 runs SimpleFOC to smoothly rotate the BLDC motor to the target angle
7. Camera (mounted on the motor) physically moves to keep the object centered

## Project Structure

```
satellite-tracker/
├── python/
│   ├── tracker.py              # Main application (run this)
│   ├── config.py               # All tunable parameters
│   ├── test_detection.py       # Test template matching without hardware
│   ├── capture_template.py     # Capture templates from webcam interactively
│   ├── templates/              # Reference images go here
│   │   └── HOW_TO_ADD_TEMPLATES.md
│   └── utils/
│       ├── __init__.py
│       ├── detector.py         # Multi-scale template matching
│       ├── pid_controller.py   # PID controller with anti-windup
│       └── serial_comm.py      # ESP32 serial communication
├── esp32/
│   └── satellite_gimbal/
│       └── satellite_gimbal.ino  # ESP32 FOC firmware
├── requirements.txt
└── README.md
```

## Hardware Required

### Parts List

| Component | Example Parts | Notes |
|-----------|--------------|-------|
| ESP32 dev board | ESP32-WROOM-32, ESP32-DevKitC | Any ESP32 variant |
| BLDC gimbal motor | iPower GM2804, BGC2208, GBM2804 | Low-KV gimbal motor (7 pole pairs typical) |
| Motor driver | SimpleFOC Shield, DRV8302, L6234 | Must support 3-phase BLDC |
| Angle sensor | AS5600 (I2C) | Magnetic encoder, mount magnet on motor shaft |
| Webcam | Any USB webcam | Mount on the motor/gimbal |
| Power supply | 12V 2A DC adapter | Adjust to your motor specs |
| USB cable | USB-A to Micro-USB | PC to ESP32 |
| Printouts | Paper printouts of satellites/balloons | For detection targets |

### Wiring Diagram

```
ESP32 Pin    →   Component
─────────────────────────────
GPIO 25      →   Motor Driver Phase A (PWM)
GPIO 26      →   Motor Driver Phase B (PWM)
GPIO 27      →   Motor Driver Phase C (PWM)
GPIO 14      →   Motor Driver Enable
GPIO 21      →   AS5600 SDA (I2C)
GPIO 22      →   AS5600 SCL (I2C)
3.3V         →   AS5600 VCC
GND          →   AS5600 GND, Driver GND
```

> **Important:** Adjust pin numbers in `satellite_gimbal.ino` if your wiring differs.

## Setup Instructions

### 1. ESP32 Firmware

**Prerequisites:** Arduino IDE or PlatformIO with ESP32 board support.

1. Install the **SimpleFOC** library (>= 2.3.0):
   - Arduino IDE: `Sketch → Include Library → Manage Libraries → search "SimpleFOC"`
   - PlatformIO: `lib_deps = askuric/Simple FOC@^2.3`

2. Open `esp32/satellite_gimbal/satellite_gimbal.ino`

3. **Edit pin definitions** at the top to match your wiring:
   ```cpp
   #define PIN_PWM_A     25
   #define PIN_PWM_B     26
   #define PIN_PWM_C     27
   #define PIN_ENABLE    14
   ```

4. **Set your motor pole pairs:**
   ```cpp
   #define MOTOR_POLE_PAIRS   7   // Check your motor datasheet
   ```

5. Select your ESP32 board and upload.

6. Open Serial Monitor at 115200 baud — you should see:
   ```
   === Satellite Tracker Gimbal ===
   Initializing...
   [OK] Magnetic sensor initialized
   [OK] Motor driver initialized
   [OK] FOC initialized
   [OK] Ready — waiting for angle commands
   ```

7. Test by typing `A30` in the Serial Monitor — the motor should rotate 30 degrees.

### 2. Python Tracker

**Prerequisites:** Python 3.8+ with pip.

1. Install dependencies:
   ```bash
   cd satellite-tracker
   pip install -r requirements.txt
   ```

2. Add template images:
   - Print images of satellites/weather balloons
   - Photograph or crop them
   - Place `.png` / `.jpg` files in `python/templates/`
   - See `python/templates/HOW_TO_ADD_TEMPLATES.md` for details

3. Edit `python/config.py`:
   - Set `SERIAL_PORT` to your ESP32 port:
     - Windows: `"COM3"` (check Device Manager)
     - Linux: `"/dev/ttyUSB0"` or `"/dev/ttyACM0"`
     - macOS: `"/dev/cu.usbserial-XXXX"`
   - Set `SERIAL_ENABLED = False` to test without ESP32

4. **Capture templates** (interactive webcam tool):
   ```bash
   cd satellite-tracker/python
   python capture_template.py
   ```
   - Hold a printout in front of the camera
   - Click and drag to select the object
   - Press `c` to crop and save as a template
   - Press `q` to quit

5. **Test detection** (no ESP32 needed):
   ```bash
   python test_detection.py
   ```
   - Verifies your templates work before connecting hardware
   - Shows bounding boxes, confidence, and pixel error in real-time

6. **Run the full tracker:**
   ```bash
   python tracker.py
   ```

## Usage

### Keyboard Controls

| Key | Action |
|-----|--------|
| `q` / `ESC` | Quit |
| `r` | Reset PID controller |
| `c` | Re-center motor (send 0 degrees) |
| `d` | Toggle debug overlay |
| `+` / `=` | Increase match threshold |
| `-` | Decrease match threshold |

### On-Screen Display

The live video window shows:
- **Green crosshair** — frame center
- **Yellow box** — detected object with label and confidence
- **Red arrow** — tracking error (from center to object)
- **HUD** — FPS, motor angle, serial status, threshold

### Testing Without Hardware

Set `SERIAL_ENABLED = False` in `config.py` to run the vision and PID system without an ESP32 connected. The computed angles will display in the HUD but no serial commands are sent.

## Tuning Guide

### Template Matching

| Parameter | Effect | Default |
|-----------|--------|---------|
| `MATCH_THRESHOLD` | Lower = more detections (more false positives). Higher = stricter matching. | 0.55 |
| `SCALE_MIN` / `SCALE_MAX` | Range of scales to search. Wider range = handles more distances but slower. | 0.3 / 1.5 |
| `SCALE_STEPS` | More steps = finer scale search but slower. | 15 |

### PID Controller

| Parameter | Effect | Start With |
|-----------|--------|------------|
| `PID_KP` | Responsiveness. Too high = oscillation. | 0.4 |
| `PID_KI` | Eliminates steady-state error. Too high = overshoot. | 0.02 |
| `PID_KD` | Dampens oscillation. Too high = sluggish. | 0.1 |
| `PID_DEADZONE` | Pixels around center where no correction is applied. Prevents jitter. | 15 |

**Tuning procedure:**
1. Start with `KI = 0`, `KD = 0`
2. Increase `KP` until the motor tracks the object but oscillates slightly
3. Increase `KD` to dampen the oscillation
4. Add small `KI` to eliminate any remaining steady-state offset
5. Adjust `DEADZONE` if the motor jitters when the target is near center

### Motor (ESP32 side)

Edit values in `satellite_gimbal.ino`:
- `VOLTAGE_LIMIT`: Lower = smoother but weaker. Higher = stronger but may vibrate.
- `ANGLE_P`: Position control aggressiveness.
- `VEL_P` / `VEL_I`: Velocity loop tuning.

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "No templates loaded" | Add images to `python/templates/` |
| "Could not open camera" | Check `CAMERA_INDEX` in config (try 0, 1, 2) |
| "Could not open serial port" | Check `SERIAL_PORT`, ensure ESP32 is connected, close Serial Monitor |
| Motor doesn't move | Verify wiring, check `MOTOR_POLE_PAIRS`, try `VOLTAGE_LIMIT = 3.0` first |
| Too many false detections | Increase `MATCH_THRESHOLD` (try 0.65-0.75) |
| Detection is slow | Reduce `SCALE_STEPS` or narrow the scale range |
| Motor oscillates | Reduce `PID_KP`, increase `PID_KD` or `PID_DEADZONE` |
| Motor jitters at rest | Increase `PID_DEADZONE` or `SMOOTHING_FACTOR` |

## Serial Protocol Reference

**PC to ESP32:**
```
A<angle_degrees>\n     e.g. "A12.50\n" → rotate to +12.5 degrees
                            "A-7.30\n" → rotate to -7.3 degrees
                            "A0.00\n"  → return to center
```

**ESP32 to PC:**
```
OK:<angle>\n           Acknowledgement after receiving a command
POS:<current> TGT:<target>\n   Periodic status (every 200ms)
ERR:UNKNOWN_CMD:<cmd>\n        Invalid command format
```

## License

This project is provided as-is for educational and hobbyist use.
