"""
Satellite & Weather Balloon Tracker — Main Application
=======================================================
- Captures video from webcam
- Detects satellite/balloon printouts via template matching
- Runs a PID controller to compute gimbal angle correction
- Sends angle commands to ESP32 over serial
- Displays live video with tracking overlays

Usage:
    python tracker.py

Keys:
    q / ESC   — Quit
    r         — Reset PID controller
    c         — Re-center motor (send 0°)
    d         — Toggle debug overlay
    +/-       — Adjust match threshold live
"""

import sys
import time
import cv2

import config
from utils import PIDController, TemplateDetector, YOLODetector, HandDetector, GimbalSerial


def draw_crosshair(frame, cx, cy, size=20, color=(0, 255, 0), thickness=1):
    """Draw a crosshair at the frame center."""
    cv2.line(frame, (cx - size, cy), (cx + size, cy), color, thickness)
    cv2.line(frame, (cx, cy - size), (cx, cy + size), color, thickness)


def draw_detection(frame, match, frame_cx, frame_cy):
    """Draw bounding box, label, and error arrow for a detection."""
    x, y, w, h = match["x"], match["y"], match["w"], match["h"]
    obj_cx, obj_cy = match["cx"], match["cy"]

    # Bounding box
    if config.DRAW_BOUNDING_BOX:
        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 255), 2)

        # Label
        label = f'{match["name"]} {match["confidence"]:.0%}'
        label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0]
        cv2.rectangle(frame, (x, y - label_size[1] - 8), (x + label_size[0] + 4, y), (0, 255, 255), -1)
        cv2.putText(frame, label, (x + 2, y - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)

    # Error arrow from center to object
    if config.DRAW_ERROR_ARROW:
        cv2.arrowedLine(frame, (frame_cx, frame_cy), (obj_cx, obj_cy), (0, 0, 255), 2, tipLength=0.3)

    # Object center dot
    cv2.circle(frame, (obj_cx, obj_cy), 5, (255, 0, 0), -1)


def draw_hud(frame, fps, pid, gimbal, match, tracking_lost):
    """Draw heads-up display with status info."""
    h, w = frame.shape[:2]
    y_offset = 25
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = 0.5
    color = (200, 200, 200)

    lines = []

    if config.SHOW_FPS:
        lines.append(f"FPS: {fps:.0f}")

    lines.append(f"Motor Angle: {gimbal.get_current_angle():+.1f} deg")
    lines.append(f"Serial: {'CONNECTED' if gimbal.is_connected() else 'OFFLINE'}")
    lines.append(f"Threshold: {config.MATCH_THRESHOLD:.2f}")

    if match:
        lines.append(f"Target: {match['name']} ({match['confidence']:.0%}) scale={match['scale']:.2f}")
        lines.append(f"Error X: {match['cx'] - w // 2:+d} px")
    elif tracking_lost:
        lines.append("TARGET LOST")
    else:
        lines.append("Searching...")

    if config.DEBUG_LOG:
        lines.append(f"PID: {pid.get_state_str()}")

    for i, line in enumerate(lines):
        pos = (10, y_offset + i * 22)
        # Shadow for readability
        cv2.putText(frame, line, (pos[0] + 1, pos[1] + 1), font, scale, (0, 0, 0), 2)
        cv2.putText(frame, line, pos, font, scale, color, 1)


def main():
    print("=" * 60)
    print("  SATELLITE & WEATHER BALLOON TRACKER")
    print("  Template Matching + PID + FOC Gimbal")
    print("=" * 60)

    # --- Initialize detector ---
    if config.DETECTION_MODE == "yolo":
        print("[Main] Using YOLO detection (pre-trained, no training needed)")
        detector = YOLODetector(
            model_name=config.YOLO_MODEL,
            confidence=config.YOLO_CONFIDENCE,
            target_classes=config.YOLO_TARGET_CLASSES,
            fallback_any=config.YOLO_FALLBACK_ANY,
        )
        print(f"[Main] YOLO model ready — {detector.template_count()} classes")
    elif config.DETECTION_MODE == "hand":
        print("[Main] Using MediaPipe Hand detection for professor tracking")
        detector = HandDetector(confidence=0.5)
        print("[Main] Hand tracking engine ready")
    else:
        print("[Main] Using template matching detection")
        detector = TemplateDetector(
            template_dir=config.TEMPLATE_DIR,
            threshold=config.MATCH_THRESHOLD,
            method_name=config.MATCH_METHOD,
            multi_scale=config.MULTI_SCALE_ENABLED,
            scale_min=config.SCALE_MIN,
            scale_max=config.SCALE_MAX,
            scale_steps=config.SCALE_STEPS,
        )
        print(f"[Main] Loaded {detector.template_count()} template(s)")

    # --- Initialize PID controller ---
    pid = PIDController(
        kp=config.PID_KP,
        ki=config.PID_KI,
        kd=config.PID_KD,
        output_min=config.PID_OUTPUT_MIN,
        output_max=config.PID_OUTPUT_MAX,
        deadzone=config.PID_DEADZONE,
        integral_limit=config.PID_INTEGRAL_WINDUP,
    )

    # --- Initialize serial communication ---
    gimbal = GimbalSerial(
        port=config.SERIAL_PORT,
        baud=config.SERIAL_BAUD,
        timeout=config.SERIAL_TIMEOUT,
        command_prefix=config.COMMAND_PREFIX,
        min_interval_ms=config.COMMAND_INTERVAL_MS,
        enabled=config.SERIAL_ENABLED,
    )

    # --- Initialize camera ---
    print(f"[Main] Opening camera {config.CAMERA_INDEX}...")
    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    if not cap.isOpened():
        print("[Main] ERROR: Could not open camera!")
        sys.exit(1)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, config.CAMERA_FPS)

    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"[Main] Camera opened: {actual_w}x{actual_h}")

    frame_cx = actual_w // 2
    frame_cy = actual_h // 2

    # --- Zoom State ---
    current_crop = [0.0, 0.0, float(actual_w), float(actual_h)]
    target_crop = [0.0, 0.0, float(actual_w), float(actual_h)]

    # --- Tracking state ---
    last_detection_time = 0
    tracking_lost = False
    fps = 0.0
    prev_frame_time = time.monotonic()

    print("[Main] Tracking started. Press 'q' to quit.")
    print()

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("[Main] ERROR: Failed to read frame from camera")
                break

            now = time.monotonic()

            # --- FPS calculation ---
            dt = now - prev_frame_time
            if dt > 0:
                fps = 0.9 * fps + 0.1 * (1.0 / dt)  # Smoothed FPS
            prev_frame_time = now

            # --- Detect ---
            match = detector.detect(frame)

            if match is not None:
                last_detection_time = now
                tracking_lost = False

                # Compute horizontal pixel error (positive = object is to the right)
                error_x = match["cx"] - frame_cx

                # PI computes the *velocity* or *change in target* from pixel error
                angle_delta = pid.update(error_x)

                # Accumulate the delta into an absolute commanded angle
                # We fetch current assumed angle and add the correction
                target_angle = gimbal.get_current_angle() + angle_delta
                
                # Apply smoothing
                smoothed_angle = (config.SMOOTHING_FACTOR * target_angle +
                                  (1 - config.SMOOTHING_FACTOR) * gimbal.get_current_angle())

                # Limit absolute motor travel to prevent cord wrap
                smoothed_angle = max(config.PID_OUTPUT_MIN, min(config.PID_OUTPUT_MAX, smoothed_angle))

                # Send to ESP32
                gimbal.send_angle(smoothed_angle)

                if config.DEBUG_LOG:
                    serial_cmd = f"A{smoothed_angle:.2f}"
                    print(f"  [{match['name']}] err={error_x:+4d}px  "
                          f"motor={smoothed_angle:+.2f}°  conf={match['confidence']:.2f}  "
                          f">>> ESP32 command: \"{serial_cmd}\\n\"")

                # Draw detection overlay
                if config.SHOW_VIDEO:
                    draw_detection(frame, match, frame_cx, frame_cy)

            else:
                # No detection this frame
                if now - last_detection_time > config.LOST_TARGET_TIMEOUT_S:
                    if not tracking_lost:
                        tracking_lost = True
                        print("[Main] Target lost!")
                        pid.reset()

                        if config.RETURN_TO_CENTER_ON_LOST:
                            gimbal.go_to_center()

            # --- Read ESP32 feedback ---
            response = gimbal.read_response()
            if response and config.DEBUG_LOG:
                print(f"  [ESP32] {response}")

            # --- Digital Auto-Zoom ---
            if config.SHOW_VIDEO:
                if config.ZOOM_ENABLED:
                    if match is not None:
                        # Fixed 1.5x Zoom around the hand center
                        target_w = actual_w / config.ZOOM_FACTOR
                        target_h = actual_h / config.ZOOM_FACTOR
                        
                        target_x1 = match["cx"] - target_w / 2
                        target_y1 = match["cy"] - target_h / 2
                        target_x2 = target_x1 + target_w
                        target_y2 = target_y1 + target_h
                        
                        # Clamp to actual frame bounds
                        if target_x1 < 0:
                            target_x2 -= target_x1
                            target_x1 = 0
                        if target_y1 < 0:
                            target_y2 -= target_y1
                            target_y1 = 0
                            
                        if target_x2 > actual_w:
                            target_x1 -= (target_x2 - actual_w)
                            target_x2 = actual_w
                            if target_x1 < 0: target_x1 = 0
                                
                        if target_y2 > actual_h:
                            target_y1 -= (target_y2 - actual_h)
                            target_y2 = actual_h
                            if target_y1 < 0: target_y1 = 0
                                
                        target_crop = [target_x1, target_y1, target_x2, target_y2]
                    else:
                        # Full screen if not detected
                        target_crop = [0.0, 0.0, float(actual_w), float(actual_h)]
        
                    # Apply low-pass filter to the crop bounding box (Glide effect)
                    for i in range(4):
                        current_crop[i] = current_crop[i] * (1 - config.ZOOM_SMOOTHING) + target_crop[i] * config.ZOOM_SMOOTHING
                else:
                    current_crop = [0.0, 0.0, float(actual_w), float(actual_h)]
                    
                # Execute Crop & Resize
                x1, y1, x2, y2 = [int(v) for v in current_crop]
                # Fallback safeguard
                if x2 <= x1: x2 = x1 + 1
                if y2 <= y1: y2 = y1 + 1
                
                frame = frame[y1:y2, x1:x2]
                frame = cv2.resize(frame, (actual_w, actual_h))

            # --- Draw overlays ---
            if config.SHOW_VIDEO:
                if config.DRAW_CROSSHAIR:
                    draw_crosshair(frame, frame_cx, frame_cy)

                draw_hud(frame, fps, pid, gimbal, match, tracking_lost)
                
                if config.ZOOM_ENABLED:
                    cv2.putText(frame, "ZOOM ENABLED", (10, actual_h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

                cv2.imshow(config.WINDOW_NAME, frame)

            # --- Handle keyboard input ---
            key = cv2.waitKey(1) & 0xFF

            if key in (ord("q"), 27):  # q or ESC
                break
            elif key == ord("r"):
                pid.reset()
                print("[Main] PID reset")
            elif key == ord("c"):
                gimbal.go_to_center()
                pid.reset()
                print("[Main] Motor re-centered")
            elif key == ord("d"):
                config.DEBUG_LOG = not config.DEBUG_LOG
                print(f"[Main] Debug: {'ON' if config.DEBUG_LOG else 'OFF'}")
            elif key == ord("z"):
                config.ZOOM_ENABLED = not config.ZOOM_ENABLED
                print(f"[Main] Zoom: {'ON' if config.ZOOM_ENABLED else 'OFF'}")
            elif key == ord("+") or key == ord("="):
                config.MATCH_THRESHOLD = min(0.95, config.MATCH_THRESHOLD + 0.05)
                detector.threshold = config.MATCH_THRESHOLD
                print(f"[Main] Threshold: {config.MATCH_THRESHOLD:.2f}")
            elif key == ord("-"):
                config.MATCH_THRESHOLD = max(0.1, config.MATCH_THRESHOLD - 0.05)
                detector.threshold = config.MATCH_THRESHOLD
                print(f"[Main] Threshold: {config.MATCH_THRESHOLD:.2f}")

    except KeyboardInterrupt:
        print("\n[Main] Interrupted by user")

    finally:
        print("[Main] Shutting down...")
        gimbal.close()
        cap.release()
        cv2.destroyAllWindows()
        print("[Main] Done.")


if __name__ == "__main__":
    main()
