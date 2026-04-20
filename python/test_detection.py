"""
Template Matching Test Utility
===============================
Test the detection pipeline without any hardware connected.
Opens your webcam, runs template matching, and shows results.

Usage:
    python test_detection.py

This is useful for:
  - Verifying your template images work
  - Tuning MATCH_THRESHOLD
  - Seeing detection confidence and scale in real-time
  - Testing before wiring up the ESP32 + motor

Keys:
    q / ESC   — Quit
    +/-       — Adjust threshold
    s         — Save current frame to disk (for debugging)
"""

import os
import sys
import time
import cv2

import config
from utils import TemplateDetector, YOLODetector


def main():
    print("=" * 50)
    print("  TEMPLATE MATCHING TEST UTILITY")
    print("  (No ESP32 / motor required)")
    print("=" * 50)

    # --- Initialize detector based on config ---
    if config.DETECTION_MODE == "yolo":
        print("[INFO] Using YOLO detection (pre-trained, no training needed)")
        detector = YOLODetector(
            model_name=config.YOLO_MODEL,
            confidence=config.YOLO_CONFIDENCE,
            target_classes=config.YOLO_TARGET_CLASSES,
            fallback_any=config.YOLO_FALLBACK_ANY,
        )
        print(f"[OK] YOLO model ready — {detector.template_count()} classes")
    else:
        print("[INFO] Using template matching detection")
        template_path = os.path.join(os.path.dirname(__file__), config.TEMPLATE_DIR)
        if not os.path.isdir(template_path):
            print(f"\n[ERROR] Template directory not found: {template_path}")
            print("Create the directory and add reference images.")
            sys.exit(1)

        detector = TemplateDetector(
            template_dir=config.TEMPLATE_DIR,
            threshold=config.MATCH_THRESHOLD,
            method_name=config.MATCH_METHOD,
            multi_scale=config.MULTI_SCALE_ENABLED,
            scale_min=config.SCALE_MIN,
            scale_max=config.SCALE_MAX,
            scale_steps=config.SCALE_STEPS,
        )

        if detector.template_count() == 0:
            print("\n[ERROR] No template images found!")
            print(f"Add .png/.jpg images to: {template_path}")
            print("Use the capture_template.py tool to create templates from your webcam.")
            sys.exit(1)

        print(f"[OK] Loaded {detector.template_count()} template(s)")

    # --- Open camera ---
    print(f"[INFO] Opening camera {config.CAMERA_INDEX}...")
    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    if not cap.isOpened():
        print("[ERROR] Could not open camera!")
        sys.exit(1)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)

    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cx, cy = w // 2, h // 2
    print(f"[OK] Camera: {w}x{h}")

    threshold = config.MATCH_THRESHOLD
    fps = 0.0
    prev_time = time.monotonic()
    frame_count = 0
    save_count = 0

    print("\n[READY] Point camera at a printout. Press 'q' to quit.\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        now = time.monotonic()
        dt = now - prev_time
        if dt > 0:
            fps = 0.9 * fps + 0.1 * (1.0 / dt)
        prev_time = now
        frame_count += 1

        # --- Detect ---
        detector.threshold = threshold
        match = detector.detect(frame)

        # --- Draw center crosshair ---
        cv2.line(frame, (cx - 25, cy), (cx + 25, cy), (0, 255, 0), 1)
        cv2.line(frame, (cx, cy - 25), (cx, cy + 25), (0, 255, 0), 1)

        # --- Draw detection results ---
        if match:
            x, y, mw, mh = match["x"], match["y"], match["w"], match["h"]
            obj_cx, obj_cy = match["cx"], match["cy"]
            error_x = obj_cx - cx
            error_y = obj_cy - cy

            # Bounding box
            cv2.rectangle(frame, (x, y), (x + mw, y + mh), (0, 255, 255), 2)

            # Center dot
            cv2.circle(frame, (obj_cx, obj_cy), 6, (255, 0, 0), -1)

            # Error arrow
            cv2.arrowedLine(frame, (cx, cy), (obj_cx, obj_cy), (0, 0, 255), 2, tipLength=0.2)

            # Label
            label = f'{match["name"]} conf={match["confidence"]:.0%} scale={match["scale"]:.2f}'
            cv2.putText(frame, label, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)

            # Error info
            err_text = f"Error: X={error_x:+d}px  Y={error_y:+d}px"
            cv2.putText(frame, err_text, (10, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)

            status_color = (0, 255, 0)
            status_text = "DETECTED"
        else:
            status_color = (0, 0, 255)
            status_text = "NO MATCH"

        # --- HUD ---
        hud_lines = [
            f"FPS: {fps:.0f}",
            f"Threshold: {threshold:.2f} (+/- to adjust)",
            f"Templates: {detector.template_count()}",
            f"Status: {status_text}",
        ]
        for i, line in enumerate(hud_lines):
            y_pos = 25 + i * 25
            cv2.putText(frame, line, (11, y_pos + 1), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2)
            cv2.putText(frame, line, (10, y_pos), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)

        # Status indicator (colored dot)
        cv2.circle(frame, (w - 25, 25), 12, status_color, -1)

        cv2.imshow("Template Matching Test", frame)

        # --- Keyboard ---
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            break
        elif key == ord("+") or key == ord("="):
            threshold = min(0.95, threshold + 0.05)
            print(f"  Threshold: {threshold:.2f}")
        elif key == ord("-"):
            threshold = max(0.1, threshold - 0.05)
            print(f"  Threshold: {threshold:.2f}")
        elif key == ord("s"):
            fname = f"test_frame_{save_count:03d}.png"
            cv2.imwrite(fname, frame)
            print(f"  Saved: {fname}")
            save_count += 1

    cap.release()
    cv2.destroyAllWindows()
    print(f"\nProcessed {frame_count} frames. Done.")


if __name__ == "__main__":
    main()
