"""
Template Capture Helper
========================
Use your webcam to capture and crop reference images for template matching.
Saves cropped regions directly to the templates/ directory.

Usage:
    python capture_template.py

Instructions:
    1. Hold up or display a satellite/weather balloon printout in front of the camera
    2. Click and drag to draw a rectangle around the target object
    3. Press 'c' to crop and save the selected region as a template
    4. Press 'r' to reset the selection
    5. Press 'q' to quit

The saved templates will automatically be used by tracker.py.
"""

import os
import sys
import cv2

import config


class TemplateCapturer:
    """Interactive tool for capturing template images from webcam."""

    def __init__(self):
        self.drawing = False
        self.start_x = 0
        self.start_y = 0
        self.end_x = 0
        self.end_y = 0
        self.has_selection = False
        self.frame = None
        self.display_frame = None

    def mouse_callback(self, event, x, y, flags, param):
        """Handle mouse events for rectangle selection."""
        if event == cv2.EVENT_LBUTTONDOWN:
            self.drawing = True
            self.has_selection = False
            self.start_x = x
            self.start_y = y
            self.end_x = x
            self.end_y = y

        elif event == cv2.EVENT_MOUSEMOVE:
            if self.drawing:
                self.end_x = x
                self.end_y = y

        elif event == cv2.EVENT_LBUTTONUP:
            self.drawing = False
            self.end_x = x
            self.end_y = y
            # Only mark as valid selection if the rectangle has meaningful size
            w = abs(self.end_x - self.start_x)
            h = abs(self.end_y - self.start_y)
            if w > 10 and h > 10:
                self.has_selection = True

    def get_roi(self):
        """Get the selected region of interest as (x1, y1, x2, y2)."""
        x1 = min(self.start_x, self.end_x)
        y1 = min(self.start_y, self.end_y)
        x2 = max(self.start_x, self.end_x)
        y2 = max(self.start_y, self.end_y)
        return x1, y1, x2, y2


def main():
    print("=" * 50)
    print("  TEMPLATE CAPTURE HELPER")
    print("=" * 50)

    template_dir = os.path.join(os.path.dirname(__file__), config.TEMPLATE_DIR)
    os.makedirs(template_dir, exist_ok=True)

    # Count existing templates to name new ones
    existing = [f for f in os.listdir(template_dir) if f.lower().endswith((".png", ".jpg", ".jpeg"))]
    template_index = len(existing)

    print(f"[INFO] Templates directory: {template_dir}")
    print(f"[INFO] Existing templates: {len(existing)}")

    # Open camera
    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    if not cap.isOpened():
        print("[ERROR] Could not open camera!")
        sys.exit(1)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)

    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"[OK] Camera: {w}x{h}")

    capturer = TemplateCapturer()
    window_name = "Template Capture — Draw a box, press 'c' to save"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    
    # Read and show the first frame to force window creation before adding callback
    ret, frame = cap.read()
    if ret:
        cv2.imshow(window_name, frame)
        cv2.waitKey(1)
        
    cv2.setMouseCallback(window_name, capturer.mouse_callback)

    print()
    print("Instructions:")
    print("  1. Hold a printout in front of the camera")
    print("  2. Click and drag to select the object")
    print("  3. Press 'c' to crop and save as template")
    print("  4. Press 'r' to reset selection")
    print("  5. Press 'q' to quit")
    print()

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        capturer.frame = frame.copy()
        display = frame.copy()

        # Draw selection rectangle
        if capturer.drawing or capturer.has_selection:
            x1, y1, x2, y2 = capturer.get_roi()
            color = (0, 255, 0) if capturer.has_selection else (0, 255, 255)
            cv2.rectangle(display, (x1, y1), (x2, y2), color, 2)

            # Show dimensions
            rw, rh = x2 - x1, y2 - y1
            dim_text = f"{rw}x{rh}px"
            cv2.putText(display, dim_text, (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

            if capturer.has_selection:
                cv2.putText(display, "Press 'c' to save | 'r' to reset",
                            (x1, y2 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

                # Show preview of cropped region
                roi = capturer.frame[y1:y2, x1:x2]
                if roi.size > 0:
                    # Scale preview to fit in corner
                    preview_h = min(150, rh)
                    scale = preview_h / rh
                    preview_w = int(rw * scale)
                    preview = cv2.resize(roi, (preview_w, preview_h))

                    # Place preview in top-right corner
                    px, py = w - preview_w - 10, 10
                    display[py:py + preview_h, px:px + preview_w] = preview
                    cv2.rectangle(display, (px - 1, py - 1),
                                  (px + preview_w + 1, py + preview_h + 1), (255, 255, 255), 1)
                    cv2.putText(display, "Preview", (px, py - 5),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)

        # HUD
        cv2.putText(display, f"Templates saved: {template_index}", (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)

        cv2.imshow(window_name, display)

        key = cv2.waitKey(1) & 0xFF

        if key in (ord("q"), 27):
            break

        elif key == ord("r"):
            capturer.has_selection = False
            capturer.drawing = False
            print("  Selection reset")

        elif key == ord("c") and capturer.has_selection:
            x1, y1, x2, y2 = capturer.get_roi()
            roi = capturer.frame[y1:y2, x1:x2]

            if roi.size == 0:
                print("  [WARN] Empty selection, try again")
                continue

            # Save template
            fname = f"template_{template_index:03d}.png"
            fpath = os.path.join(template_dir, fname)
            cv2.imwrite(fpath, roi)
            template_index += 1
            capturer.has_selection = False

            print(f"  [SAVED] {fpath} ({roi.shape[1]}x{roi.shape[0]}px)")

    cap.release()
    cv2.destroyAllWindows()
    print(f"\nTotal templates captured: {template_index - len(existing)}")
    print("Done. Run 'python tracker.py' or 'python test_detection.py' to test.")


if __name__ == "__main__":
    main()
